"""Fabrique trois carnets d'exemple pour le contrôle dans un navigateur : vrais cours, faux trades.

Usage : .venv/bin/python -m interface.exemple DOSSIER && .venv/bin/python tests/carnet_exemple.py DOSSIER
Écrit DOSSIER/{charge,absent,vide}/index.html : trois bots avec des ordres multiples, A seul sans
trade, puis aucun bot et aucun cours. Ne lit et n'écrit aucune vraie base.
"""

import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "scripts"), str(RACINE / "tests")]
import carnet
import carnet_direct as direct
import pandas as pd
from bases_fabriquees import MAINTENANT, fabriquer

HAUT = "Tendance : cours au-dessus de la moyenne 200 j"
BAS = "Tendance : cours sous la moyenne 200 j"
# Par bot : (crypto, [(jour, achat ou vente, USDT ou None pour tout vendre, raison)]).
TRADES = {
    "A": [
        ("BTC", [("2026-11-02", "buy", 990, HAUT), ("2026-11-20", "sell", None, BAS)]),
        ("ETH", [("2026-12-08", "buy", 985, HAUT)]),
    ],
    "E": [
        ("BTC", [
            ("2026-11-02", "buy", 420, f"{HAUT} ; volatilité 92 % par an, part 43 %"),
            ("2026-11-10", "buy", 240, "Renfort : volatilité 60 % par an, part 66 % au lieu de 44 %"),
            ("2026-11-20", "sell", None, BAS),
        ]),
        ("ETH", [
            ("2026-12-08", "buy", 560, f"{HAUT} ; volatilité 71 % par an, part 56 %"),
            ("2026-12-14", "sell", 210, "Allègement : volatilité 104 % par an, part 38 % au lieu de 59 %"),
            ("2026-12-20", "buy", 230, "Renfort : volatilité 63 % par an, part 63 % au lieu de 39 %"),
        ]),
    ],
    "F": [
        ("ETH", [
            ("2026-11-06", "buy", 510, "Lecture : score +0,31 (seuil +0,25) ; volatilité 78 % par an, part 51 %"),
            ("2026-11-16", "sell", None, "Lecture : score -0,04 (seuil 0)"),
        ]),
        ("BTC", [("2026-12-10", "buy", 800, "Lecture : score +0,27 (seuil +0,25) ; volatilité 50 % par an, part 80 %")]),
    ],
}  # fmt: skip
CAS = {"charge": TRADES, "absent": {"A": []}, "vide": {}}


def lire_cours() -> dict:
    paires = {}
    for crypto in ("BTC", "ETH"):
        jours = pd.read_csv(RACINE / "tests" / "donnees_analyse" / f"{crypto}_1d.csv.gz").tail(999)
        paires[f"{crypto}/USDT"] = {
            "prix": float(jours["close"].iloc[-1]) * 1.012,
            "debut": jours["date"].iloc[0][:10],
            "bougies": jours[["open", "high", "low", "close"]].to_numpy().tolist(),
        }
    return {"date": MAINTENANT.isoformat(), "paires": paires}


def en_ordres(crypto: str, etapes: list[tuple], cours: dict) -> tuple[str, list[tuple]]:
    """Les montants en USDT deviennent des quantités, au cours de clôture du jour."""
    paire = f"{crypto}/USDT"
    clotures = direct.tableau_bougies(cours["paires"][paire])["close"]
    ordres, tenu = [], 0.0
    for jour, cote, montant, raison in etapes:
        prix = float(clotures[jour])
        quantite = tenu if montant is None else montant / prix
        tenu += quantite if cote == "buy" else -quantite
        ordres.append((jour, cote, prix, quantite, raison))
    return paire, ordres


def main(dossier: Path) -> None:
    cours, films = lire_cours(), carnet.lire_films(dossier / "films.json.gz")
    jours = direct.derniers_jours(films)
    for jour in jours.values():
        jour["date"] = "2026-12-24"  # exemple : l'analyse est supposée à jour
    for nom, bots in CAS.items():
        sortie = dossier / nom
        shutil.rmtree(sortie, ignore_errors=True)
        sortie.mkdir(parents=True)
        for cle, trades in bots.items():
            ajustes = [en_ordres(*t, cours) for t in trades]
            fabriquer(sortie / f"simulation_{cle}.db", [], ajustes)
        bases = {cle: direct.lire_base(sortie / f"simulation_{cle}.db") for cle in direct.AGENTS}
        marche = {cle: base is not None for cle, base in bases.items()}
        lus = None if nom == "vide" else cours
        d = direct.preparer(bases, lus, nom == "charge", marche, MAINTENANT, jours)
        carnet.generer(sortie, d, None if nom == "vide" else films)
        print(nom, ":", d["classement"]["phrase"])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
