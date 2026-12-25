"""Couche de lecture du carnet : la seule partie à compléter pour une autre source.

Le site et l'Excel ne connaissent que des `Cas`. Une source est une fonction qui en rend une liste.
Pour la simulation Freqtrade : lire la base, passer ses trades fermés dans
`backtests.table_trades` (mêmes colonnes que les CSV), puis rendre un `Cas` par version.
"""

from dataclasses import dataclass

import pandas as pd
from backtests import PAIRES, PERIODES, RESULTATS, VARIANTES
from extraire_cours import COURS

NOMS_PERIODES = {"finale": "Finale", "etude": "Étude"}


@dataclass(frozen=True)
class Cas:
    """Une version du bot sur une période. `trades` a les colonnes de `table_trades`."""

    version: str
    periode: str
    nom_periode: str
    trades: pd.DataFrame
    ouvertures: pd.DataFrame  # une colonne par paire, un jour par ligne, toute la période
    clotures: pd.DataFrame


def lire_cours(debut: str, fin: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ouvertures et clôtures quotidiennes. Refuse une période incomplète."""
    cours = pd.read_csv(COURS, index_col="date", parse_dates=True)[debut:fin]
    if not cours.index.equals(pd.date_range(debut, fin)) or cours.isna().any().any():
        raise ValueError(f"Cours incomplets du {debut} au {fin} dans {COURS}.")
    return tuple(
        cours[[f"{p} {prix}" for p in PAIRES]].set_axis(list(PAIRES), axis=1)
        for prix in ("open", "close")
    )


def lire_csv() -> list[Cas]:
    """Les huit cas de resultats/ : période finale d'abord, puis étude, de A à D."""
    cas = []
    for periode, nom_periode in NOMS_PERIODES.items():
        ouvertures, clotures = lire_cours(*PERIODES[periode])
        for nom in VARIANTES.values():
            trades = pd.read_csv(
                RESULTATS / f"trades_{nom[0]}_{periode}.csv",
                parse_dates=["date_entree", "date_sortie"],
            )
            cas.append(Cas(nom[0], periode, nom_periode, trades, ouvertures, clotures))
    return cas
