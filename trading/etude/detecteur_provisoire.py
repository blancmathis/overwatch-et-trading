"""Détecteur provisoire : user_data/strategies/detection.py derrière l'API du moteur (T-010).

Deux fonctions suffisent à l'étude, avec les colonnes du moteur :
- evenements(df) : date, type, famille, sens, force, statut, regime ;
- contexte(df) : une ligne par bougie, colonne regime.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent.parent / "user_data" / "strategies"))
import detection as det

NOMS = {det.HAUSSIER: "haussier", det.BAISSIER: "baissier", det.STAGNANT: "stagnant"}


def contexte(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"regime": det.regime(df).map(NOMS)}, index=df.index)


def evenements(df: pd.DataFrame) -> pd.DataFrame:
    """Une ligne au premier jour où un signal s'allume. Force fixe : detection.py n'en donne pas."""
    formes = det.bougies(df)
    signaux = pd.concat(
        [det.bougies_confirmees(df, formes), formes[["doji"]], det.figures(df)], axis=1
    )
    regimes = contexte(df)["regime"]
    hausse = det.BOUGIES_HAUSSIERES + det.FIGURES_HAUSSIERES
    morceaux = []
    for nom in signaux:
        allume = (signaux[nom] == 1) & (signaux[nom].shift(fill_value=0) == 0)
        morceaux.append(
            pd.DataFrame(
                {
                    "date": df["date"][allume],
                    "type": nom,
                    "famille": "bougie" if nom in formes else "figure",
                    "sens": 0 if nom == "doji" else 1 if nom in hausse else -1,
                    "force": 1.0,
                    "statut": "confirmee",
                    "regime": regimes[allume],
                }
            )
        )
    return pd.concat(morceaux).sort_values(["date", "type"], ignore_index=True)
