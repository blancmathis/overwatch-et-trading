"""Les règles des bots : score de lecture, taille, décision. Une seule version, partout.

Les stratégies de Freqtrade et les films appellent ces fonctions. Les chiffres sont fixés par
resultats_nuit/REGLES.md, écrit avant tout test sur le passé : ne pas les régler après lecture.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .base import REGISTRE, Donnees, Obs
from .film import observer

POIDS = {
    "tendance": 3,
    "structure": 3,
    "niveau": 2,
    "ligne": 2,
    "figure": 2,
    "unites": 2,
    "elan": 1,
    "volume": 1,
    "bougie": 1,
    "relatif": 1,
}
TOTAL = sum(POIDS.values())
ENTREE, SORTIE = 0.25, 0.0  # score de lecture
LAMBDA, JOURS_AN = 0.94, 365
VOLATILITE_VISEE = 0.40  # par an
ECART_MIN = 0.20  # entre la part voulue et la part tenue
STOP = 0.20
COUT = 0.0035  # par ordre
INVESTI = 0.99  # le reste de la poche paie les frais
BOTS = ("A", "E", "F")


@dataclass
class Lecture:
    """jours : une ligne par bougie. pesees[t] : (contribution au score, observation)."""

    jours: pd.DataFrame
    pesees: list[list[tuple[float, Obs]]]


def volatilite(cloture: pd.Series) -> pd.Series:
    """Volatilité annuelle : moyenne mobile exponentielle des carrés des rendements log."""
    carres = np.log(cloture.astype(float)).diff() ** 2
    return (JOURS_AN * carres.ewm(alpha=1 - LAMBDA, min_periods=20).mean()) ** 0.5


def lire(d: Donnees, observations: list[Obs] | None = None) -> Lecture:
    """Score et taille à chaque clôture. Rien ne dépend d'une bougie postérieure."""
    familles = list(POIDS)
    nette, masse = np.zeros((d.n, len(familles))), np.zeros((d.n, len(familles)))
    actives: list[list[tuple[int, Obs]]] = [[] for _ in range(d.n)]
    for o in observer(d) if observations is None else observations:
        famille, confirmee = REGISTRE[o.type].famille, o.etape("confirmee")
        if not o.sens or famille not in POIDS or confirmee is None:
            continue
        j, fin = familles.index(famille), min(o.fin, d.n)
        nette[confirmee:fin, j] += o.sens * o.force
        masse[confirmee:fin, j] += o.force
        for t in range(confirmee, fin):
            actives[t].append((j, o))
    # (somme sens x force) / (somme force) x min(1, somme force)
    s = nette / np.maximum(masse, 1)
    poids = np.array([POIDS[f] for f in familles])
    pesees = [
        sorted(
            ((poids[j] * o.sens * o.force / max(masse[t, j], 1) / TOTAL, o) for j, o in actives[t]),
            key=lambda x: (-abs(x[0]), x[1].type, x[1].debut),
        )
        for t in range(d.n)
    ]
    cloture = pd.Series(d.c)
    vol = volatilite(cloture)
    jours = pd.DataFrame(
        {
            "date": d.date,
            "close": d.c,
            "moyenne_200": d.sma(200),
            "volatilite": vol,
            "part_voulue": (VOLATILITE_VISEE / vol).clip(upper=1).fillna(0.0),
            # Arrondi : un zéro exact ne doit pas devenir 1e-18.
            "score": np.round(s @ poids / TOTAL, 6),
        }
        | {f: s[:, j] for j, f in enumerate(familles)}
    )
    return Lecture(jours, pesees)


def mesurer(df: pd.DataFrame, reference: pd.DataFrame | None = None) -> pd.DataFrame:
    """Le tableau que lisent les stratégies, une ligne par bougie de df."""
    return lire(Donnees(df, reference)).jours


def avis(score: float) -> str:
    return "hausse" if score >= ENTREE else "baisse" if score <= -ENTREE else "partage"


def signaux(bot: str, m):
    """(entrée, sortie), pour une ligne ou pour tout le tableau."""
    if bot == "F":
        return m["score"] >= ENTREE, m["score"] <= SORTIE
    return m["close"] > m["moyenne_200"], m["close"] < m["moyenne_200"]


def decider(bot: str, m, part_tenue: float) -> tuple[str, float]:
    """L'action et la part visée après elle. part_tenue : 0 si le bot n'a rien."""
    entree, sortie = signaux(bot, m)
    voulue = 1.0 if bot == "A" else float(m["part_voulue"])
    if not part_tenue:
        return ("acheter", voulue) if entree and voulue else ("attendre", 0.0)
    if sortie:
        return "vendre", 0.0
    if bot == "A" or abs(voulue - part_tenue) < ECART_MIN or not voulue:
        return "garder", part_tenue
    return ("acheter" if voulue > part_tenue else "alleger"), voulue


def part(valeur: float, poche: float) -> float:
    """Part de la poche investie : la position rapportée à 99 % de la poche."""
    return min(valeur / (INVESTI * poche), 1.0) if valeur else 0.0


def ordre(cible: float, valeur: float, poche: float) -> float:
    """Montant à acheter (positif) ou à vendre (négatif) pour tenir la part visée."""
    return cible * INVESTI * poche - valeur


def pct(x: float) -> str:
    return f"{100 * x:.0f} %"


def signe(x: float) -> str:
    return "0,00" if abs(x) < 0.005 else f"{x:+.2f}".replace(".", ",")


def motif(bot: str, action: str, m, part_tenue: float = 0.0) -> str:
    """La raison courte d'un ordre. Freqtrade la note, le film la reprend."""
    if bot == "F":
        seuil = f"seuil {signe(ENTREE)}" if action != "vendre" else "seuil 0"
        cause = f"Lecture : score {signe(m['score'])} ({seuil})"
    else:
        cote = "sous" if action == "vendre" else "au-dessus de"
        cause = f"Tendance : cours {cote} la moyenne 200 j"
    if bot == "A" or action == "vendre":
        return cause
    taille = f"volatilité {pct(m['volatilite'])} par an, part {pct(m['part_voulue'])}"
    if not part_tenue:
        return f"{cause} ; {taille}"
    mot = "Renfort" if action == "acheter" else "Allègement"
    return f"{mot} : {taille} au lieu de {pct(part_tenue)}"


def monter_stop(stop: float | None, prix_moyen: float) -> float:
    """Le stop après un achat, comme Freqtrade : 20 % sous le prix d'achat moyen, sans descendre."""
    return max(stop or 0.0, prix_moyen * (1 - STOP))


def rejouer(bot: str, jours: pd.DataFrame, df: pd.DataFrame, depart) -> list[dict]:
    """Une poche qui part en liquide à la clôture de `depart`. Une fiche par jour ensuite.

    Mêmes ordres que Freqtrade : décision à la clôture, ordre à l'ouverture suivante, puis stop
    (monter_stop), touché quand le plus bas de la bougie l'atteint.
    """
    o, h, b, c = (df[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))
    dates = pd.DatetimeIndex(jours["date"])
    liquide, quantite, stop, attente = 1.0, 0.0, None, None
    moyen = 0.0  # prix d'achat moyen : une vente partielle ne le change pas
    fiches = []
    lignes = jours.to_dict("records")
    for t in range(int(dates.searchsorted(depart)), len(lignes)):
        vendu_au_stop = None
        if attente is not None:
            valeur = quantite * o[t]
            montant = ordre(attente, valeur, liquide + valeur)
            if montant > 0:
                cout = moyen * quantite + montant
                moyen = cout / (quantite + montant / o[t]) if quantite else o[t]
                stop = monter_stop(stop, moyen)
            quantite = quantite + montant / o[t] if attente else 0.0
            liquide -= montant + COUT * abs(montant)
            if not attente:
                stop, moyen = None, 0.0
            attente = None
        if quantite and b[t] <= stop:
            vendu_au_stop = o[t] if stop > h[t] else stop
            liquide += quantite * vendu_au_stop * (1 - COUT)
            quantite, stop, moyen = 0.0, None, 0.0
        valeur = quantite * c[t]
        tenue = (1.0 if quantite else 0.0) if bot == "A" else part(valeur, liquide + valeur)
        action, cible = decider(bot, lignes[t], tenue)
        if action not in ("garder", "attendre"):
            attente = cible
        fiches.append(
            {
                "date": dates[t],
                "action": action,
                "part": cible,
                "part_tenue": tenue,
                "stop": stop,
                "vendu_au_stop": vendu_au_stop,
                "poche": liquide + valeur,
            }
        )
    return fiches
