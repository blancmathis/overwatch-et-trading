"""Accord des unités de temps et force relative. Bougies clôturées seulement."""

import numpy as np
import pandas as pd
import talib

from .base import Donnees, bascules, borne, detecteur, duree_bougie, espacees, evenement

JOUR, SEMAINE = pd.Timedelta("1D"), pd.Timedelta("7D")
NOMS_UNITES = {SEMAINE: "semaine", JOUR: "jour", pd.Timedelta("4h"): "4 h"}


def direction(cloture: np.ndarray) -> np.ndarray:
    """1 si le cours est au-dessus d'une moyenne 20 qui monte, -1 pour l'inverse, sinon 0."""
    if len(cloture) < 4:
        return np.zeros(len(cloture), dtype=int)
    moyenne = talib.EMA(cloture, timeperiod=20)
    pente = np.full(len(cloture), np.nan)
    pente[3:] = moyenne[3:] - moyenne[:-3]
    return np.select(
        [(cloture > moyenne) & (pente > 0), (cloture < moyenne) & (pente < 0)], [1, -1], 0
    )


def _ns(dates: pd.DatetimeIndex) -> np.ndarray:
    return dates.as_unit("ns").asi8


def grouper(dates: pd.DatetimeIndex, cloture: np.ndarray, periode: pd.Timedelta):
    """Clôture de chaque période et instant où cette période est finie (semaine : du lundi)."""
    # Le 1970-01-05 est un lundi : quatre jours après l'origine.
    origine = 4 * JOUR.value if periode == SEMAINE else 0
    numero = (_ns(dates) - origine) // periode.value
    dernier = np.flatnonzero(np.diff(numero, append=numero[-1] + 1))
    return cloture[dernier], (numero[dernier] + 1) * periode.value + origine


def reporter(valeurs: np.ndarray, fins: np.ndarray, d: Donnees) -> np.ndarray:
    """Pour chaque bougie de base, la valeur de la dernière période déjà finie à sa clôture."""
    cloture = _ns(d.date) + d.pas.value
    k = np.searchsorted(fins, cloture, side="right") - 1
    return np.where(k >= 0, valeurs[np.maximum(k, 0)], 0)


def directions(d: Donnees) -> dict[str, np.ndarray]:
    """Direction de chaque unité, de la plus longue à la plus courte, vue de la base."""

    def calcul():
        resultat = {}
        if d.n < 2:
            return resultat
        for periode in (SEMAINE, JOUR):
            if periode > d.pas:
                cloture, fins = grouper(d.date, d.c, periode)
                resultat[NOMS_UNITES[periode]] = reporter(direction(cloture), fins, d)
        resultat[NOMS_UNITES.get(d.pas, "base")] = direction(d.c)
        if d.inferieure is not None and len(d.inferieure) > 2:
            dates = pd.DatetimeIndex(pd.to_datetime(d.inferieure["date"], utc=True))
            pas = duree_bougie(dates)
            valeurs = direction(d.inferieure["close"].to_numpy(dtype=float))
            resultat[NOMS_UNITES.get(pas, "courte")] = reporter(valeurs, _ns(dates) + pas.value, d)
        return resultat

    return d.memo("directions", calcul)


@detecteur(
    "unites",
    (
        "accord_unites_haussier",
        "La semaine et le jour passent à la hausse",
        1,
        "La semaine, le jour et l'unité courte vont dans le même sens : la hausse.",
    ),
    (
        "accord_unites_baissier",
        "La semaine et le jour passent à la baisse",
        -1,
        "La semaine, le jour et l'unité courte vont dans le même sens : la baisse.",
    ),
    (
        "conflit_unites",
        "La semaine et le jour se séparent",
        0,
        "La semaine va dans un sens et l'unité plus courte dans l'autre.",
    ),
)
def accords(d: Donnees):
    sens = directions(d)
    if len(sens) < 2:
        return
    pile = np.vstack(list(sens.values()))
    noms = " et ".join([", ".join(list(sens)[:-1]), list(sens)[-1]])
    for s, type_ in ((1, "accord_unites_haussier"), (-1, "accord_unites_baissier")):
        for t in espacees(bascules((pile == s).all(axis=0)), 10):
            yield evenement(
                d,
                type_,
                t,
                10,
                0.35 + 0.1 * len(sens),
                f"{noms[0].upper()}{noms[1:]} : même sens, la {'hausse' if s == 1 else 'baisse'}.",
            )
    longue, base = pile[0], sens[NOMS_UNITES.get(d.pas, "base")]
    for t in espacees(bascules(longue * base == -1), 15):
        yield evenement(
            d,
            "conflit_unites",
            t,
            6,
            0.35,
            f"La semaine est à la {'hausse' if longue[t] == 1 else 'baisse'}, "
            f"mais {'le jour' if d.pas == JOUR else 'la courte durée'} va dans l'autre sens.",
        )


def ratio_reference(d: Donnees) -> np.ndarray | None:
    """Cours divisé par celui de la référence (BTC), aux mêmes dates."""
    if d.reference is None:
        return None

    def calcul():
        dates = pd.DatetimeIndex(pd.to_datetime(d.reference["date"], utc=True))
        autre = pd.Series(d.reference["close"].to_numpy(dtype=float), index=dates)
        # Une bougie absente reprend la dernière clôture connue, jamais la suivante.
        return d.c / autre.reindex(d.date.union(dates)).ffill().reindex(d.date).to_numpy()

    return d.memo("ratio", calcul)


@detecteur(
    "relatif",
    (
        "force_relative_haussiere",
        "Devient plus fort que le BTC",
        1,
        "Le cours divisé par celui du BTC repasse au-dessus de sa moyenne 50.",
    ),
    (
        "force_relative_baissiere",
        "Devient plus faible que le BTC",
        -1,
        "Le cours divisé par celui du BTC repasse sous sa moyenne 50.",
    ),
    (
        "record_relatif_haussier",
        "Nouvelle avance record sur le BTC",
        1,
        "Le cours divisé par celui du BTC fait un plus haut de 50 bougies.",
    ),
    (
        "record_relatif_baissier",
        "Nouveau retard record sur le BTC",
        -1,
        "Le cours divisé par celui du BTC fait un plus bas de 50 bougies.",
    ),
)
def force_relative(d: Donnees, n: int = 50):
    r = ratio_reference(d)
    if r is None or d.n <= n or np.nanstd(r) < 1e-9:
        return
    moyenne = talib.SMA(r, timeperiod=n)
    ecart = np.zeros(d.n)
    ecart[20:] = 100 * (r[20:] / r[:-20] - 1)
    for s in (1, -1):
        fin = "haussier" if s == 1 else "baissier"
        dessus = s * (r - moyenne) > 0
        tenu = np.zeros(d.n, dtype=bool)
        tenu[2:] = dessus[2:] & dessus[1:-1] & dessus[:-2]
        for t in espacees(bascules(tenu), 15):
            if np.isnan(moyenne[t - 3]):
                continue
            yield evenement(
                d,
                f"force_relative_{fin}e",
                t,
                10,
                0.35 + 0.15 * borne(abs(ecart[t]) / 20),
                f"Sur 20 bougies, l'écart avec le BTC est de {ecart[t]:+.0f} %.",
            )
        extreme = np.zeros(d.n, dtype=bool)
        vues = np.lib.stride_tricks.sliding_window_view(s * r, n)[:-1].max(axis=1)
        extreme[n:] = s * r[n:] > vues
        for t in espacees(np.flatnonzero(extreme), 20):
            yield evenement(
                d,
                f"record_relatif_{fin}",
                t,
                8,
                0.4,
                f"Face au BTC, c'est le {'plus haut' if s == 1 else 'plus bas'} de {n} bougies.",
            )
