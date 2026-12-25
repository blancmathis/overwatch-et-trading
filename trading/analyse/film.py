"""Les trois sorties du moteur : film, evenements, contexte."""

from datetime import UTC, datetime
from math import isfinite

import numpy as np
import pandas as pd

from . import bougies, elan, figures, lignes, niveaux, structure, tendance, unites  # noqa: F401
from . import volatilite_volume as vv
from .base import DETECTEURS, REGISTRE, SANS_FIN, Donnees, Obs

REGIMES = {1: "haussier", 0: "stagnant", -1: "baissier"}


def observer(d: Donnees) -> list[Obs]:
    """Toutes les observations, dans l'ordre où elles sont vues."""
    trouvees = [o for f in DETECTEURS for o in f(d)]
    trouvees.sort(key=lambda o: (o.vu, o.type, o.debut))
    uniques, vues = [], set()
    for o in trouvees:
        cle = (o.type, o.debut, o.vu)
        if cle not in vues:
            vues.add(cle)
            uniques.append(o)
    return uniques


def contexte_de(d: Donnees) -> pd.DataFrame:
    rang = structure.rang_atr(d)
    volatilite = np.select(
        [rang <= 0.25, rang < 0.75, rang < 0.95, rang >= 0.95],
        ["faible", "normale", "forte", "extrême"],
        "",
    ).astype(object)
    volatilite[np.isnan(rang)] = None
    # Type fixé : sinon pandas le devine d'après les valeurs, et None devient NaN.
    textes = {
        "regime": [REGIMES[int(x)] for x in structure.regime(d)],
        "structure": [structure.NOMS_STRUCTURE[int(x)] for x in structure.etat_structure(d)],
        "volatilite": volatilite,
        "phase": structure.phases(d),
    }
    return pd.DataFrame(
        {"date": d.date} | {k: pd.Series(list(v), dtype=object) for k, v in textes.items()}
    )


def contexte(df: pd.DataFrame) -> pd.DataFrame:
    """Régime, structure, volatilité et phase, une ligne par bougie."""
    return contexte_de(Donnees(df))


def evenements(df: pd.DataFrame, reference=None, inferieure=None) -> pd.DataFrame:
    """Une ligne par observation le jour où elle est connue, et une le jour où elle est confirmée.

    `statut` vaut en_formation ou confirmee : ne garder que confirmee pour mesurer un signal.
    `date` est l'ouverture de la bougie (comme Freqtrade) ; l'information existe à sa clôture.
    `reference` : bougies du BTC, pour la force relative. `inferieure` : bougies plus courtes.
    """
    d = Donnees(df, reference, inferieure)
    regimes = structure.regime(d)
    lignes_ = [
        (t, o.type, REGISTRE[o.type].famille, o.sens, o.force, statut)
        for o in observer(d)
        for t, statut in o.etapes
        if statut in ("en_formation", "confirmee")
    ]
    table = pd.DataFrame(lignes_, columns=["t", "type", "famille", "sens", "force", "statut"])
    table = table.sort_values(["t", "type"], kind="stable", ignore_index=True)
    t = table.pop("t").to_numpy(dtype=int)
    table.insert(0, "date", d.date[t])
    table["regime"] = [REGIMES[int(x)] for x in regimes[t]]
    return table


def courbes(d: Donnees) -> dict[str, np.ndarray]:
    haut, _, bas = vv.bollinger(d)
    arret, sens = tendance.supertrend(d)
    tenkan, kijun, nuage_a, nuage_b = tendance.ichimoku(d)
    ligne, signal, histogramme = elan.macd(d)
    k, lente = elan.stochastique(d)
    fin, _, reste, _ = tendance.regression(d)
    resultat = {
        "moyenne_20": d.sma(20),
        "moyenne_50": d.sma(50),
        "moyenne_200": d.sma(200),
        "bollinger_haut": haut,
        "bollinger_bas": bas,
        "supertrend": arret,
        "supertrend_sens": np.where(np.isnan(arret), np.nan, sens),
        "ichimoku_rapide": tenkan,
        "ichimoku_lente": kijun,
        "ichimoku_nuage_a": nuage_a,
        "ichimoku_nuage_b": nuage_b,
        "regression_haut": fin + 2 * reste,
        "regression_bas": fin - 2 * reste,
        "prix_plus_echange": niveaux.prix_plus_echange(d),
        "volume_moyen": d.volume_moyen,
        "atr": d.atr,
        "atr_rang": structure.rang_atr(d),
        "adx": d.adx,
        "rsi": d.rsi,
        "macd": ligne,
        "macd_signal": signal,
        "macd_histogramme": histogramme,
        "stochastique_k": k,
        "stochastique_d": lente,
        "obv": vv.obv(d),
    }
    ratio = unites.ratio_reference(d)
    if ratio is not None:
        resultat["ratio_btc"] = ratio
    return resultat


def _nombre(x) -> float | None:
    """Six chiffres utiles : assez pour un prix, et le fichier reste léger."""
    if x is None or not isfinite(x):
        return None
    return float(f"{float(x):.8g}")


def _observation(d: Donnees, o: Obs) -> dict:
    fiche = REGISTRE[o.type]
    dernier = o.etapes[-1][1]
    return {
        "id": f"{o.type}:{d.jour(o.debut)}:{d.jour(o.vu)}",
        "type": o.type,
        "famille": fiche.famille,
        "nom": o.nom,
        "sens": fiche.sens,
        "force": round(o.force, 3),
        "debut": d.jour(o.debut),
        "vu_le": d.jour(o.vu),
        "fin": None if o.fin >= SANS_FIN else d.jour(o.fin),
        "issue": dernier if o.fin < d.n else "active",
        "etapes": [{"date": d.jour(t), "statut": s} for t, s in o.etapes],
        "declencheur": _nombre(o.declencheur),
        "invalidation": _nombre(o.invalidation),
        "objectif": _nombre(o.objectif),
        "dessin": [
            {
                "forme": x.forme,
                "role": x.role,
                "depuis": d.jour(x.depuis),
                "points": [[d.jour(int(i)), _nombre(y)] for i, y in x.points],
                "texte": x.texte,
            }
            for x in o.dessins
        ],
        "constat": o.constat,
    }


def film(df: pd.DataFrame, paire: str, unite: str, debut, reference=None, inferieure=None) -> dict:
    """Le fichier « film » de analyse/SCHEMA.md, sans raisonnement, prévision ni décision.

    Les bougies commencent assez tôt pour porter tous les traits ; `jours` commence à `debut`.
    """
    d = Donnees(df, reference, inferieure)
    debut = pd.Timestamp(debut)
    debut = debut.tz_localize("UTC") if debut.tzinfo is None else debut.tz_convert("UTC")
    a = int(d.date.searchsorted(debut))
    # Active de `vu` à la veille de sa fin ; le jour de la fin, l'issue est déjà connue.
    observations = [o for o in observer(d) if o.fin > a]
    actives: list[list[tuple[float, str]]] = [[] for _ in range(d.n)]
    premiere = a
    sorties = []
    for o in observations:
        fiche = _observation(d, o)
        sorties.append(fiche)
        premiere = min([premiere, o.debut, *(int(i) for x in o.dessins for i, _ in x.points)])
        for t in range(max(o.vu, a), min(o.fin, d.n)):
            actives[t].append((-o.force, fiche["id"]))
    cadre = contexte_de(d)
    jours = [
        {
            "date": d.jour(t),
            "contexte": {
                k: getattr(ligne, k) for k in ("regime", "structure", "volatilite", "phase")
            },
            "actives": [cle for _, cle in sorted(actives[t])],
            "raisonnement": None,
            "pour": None,
            "contre": None,
            "prevision": None,
            "scenarios": None,
            "decision": None,
        }
        for t, ligne in enumerate(cadre.itertuples())
        if t >= a
    ]
    valeurs = zip(d.o, d.h, d.l, d.c, d.v, strict=True)
    return {
        "schema": 1,
        "paire": paire,
        "unite": unite,
        "genere_le": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bougies": [
            [d.jour(t), *(_nombre(x) for x in ligne)]
            for t, ligne in enumerate(valeurs)
            if t >= premiere
        ],
        "courbes": {
            nom: [_nombre(x) for x in serie[premiere:]] for nom, serie in courbes(d).items()
        },
        "observations": sorties,
        "jours": jours,
        "preuves": {},
    }
