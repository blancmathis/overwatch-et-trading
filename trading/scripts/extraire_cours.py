"""Extrait les cours publics téléchargés par Freqtrade vers cours/btc_eth_1j.csv.

Usage : .venv/bin/python scripts/extraire_cours.py
À relancer seulement si une période change. Voir README pour download-data.
"""

import pandas as pd
from backtests import PAIRES, PERIODES, RACINE

COURS = RACINE / "cours" / "btc_eth_1j.csv"


def main() -> None:
    from freqtrade.data.history import load_pair_history

    debut = min(d for d, _ in PERIODES.values())
    fin = max(f for _, f in PERIODES.values())
    colonnes = {}
    for paire in PAIRES:
        bougies = load_pair_history(paire, "1d", RACINE / "user_data" / "data" / "binance")
        bougies = bougies.set_index("date")[debut:fin]
        for prix in ("open", "close"):
            colonnes[f"{paire} {prix}"] = bougies[prix]
    cours = pd.DataFrame(colonnes)
    COURS.parent.mkdir(exist_ok=True)
    cours.to_csv(COURS, date_format="%Y-%m-%d")
    print(f"{COURS} : {len(cours)} jours, du {cours.index[0].date()} au {cours.index[-1].date()}")


if __name__ == "__main__":
    main()
