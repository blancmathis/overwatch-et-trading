"""Génère le carnet du bot : une page web autonome et un fichier Excel.

Usage : .venv/bin/python scripts/carnet.py [--hors-ligne] [--bases DOSSIER] [--sortie DOSSIER]
Lit resultats/, cours/, les bases des trois simulations (lecture seule) et les cours publics de
Binance. Écrit site/index.html et site/trades-bot.xlsx, et site/analyse.html à partir de
site/films.json.gz s'il existe. Ne relance aucun test et ne touche à aucun bot.
"""

import argparse
import base64
import gzip
import io
import json
import sys
from pathlib import Path

import carnet_direct
import carnet_excel
import carnet_textes as textes
import pandas as pd
from backtests import (
    CAPITAL,
    COUT,
    PERIODES,
    RACINE,
    perte_maximale,
    valeur_quotidienne,
    valeur_reference,
)
from carnet_lecture import Cas, lire_csv

sys.path.append(str(RACINE))
import interface

SORTIE = RACINE / "site"
MODELE = Path(__file__).with_name("carnet_page.html")
COLONNES_FREQTRADE = {
    "paire": "pair",
    "date_entree": "open_date",
    "date_sortie": "close_date",
    "prix_entree": "open_rate",
    "prix_sortie": "close_rate",
    "quantite": "amount",
}


def preparer(cas: Cas) -> dict:
    """Tout ce que le site et l'Excel affichent pour un cas."""
    valeur = valeur_quotidienne(cas.trades.rename(columns=COLONNES_FREQTRADE), cas.clotures)
    reference = valeur_reference(cas.ouvertures, cas.clotures)
    gain = round(float(cas.trades["gain_net_usdt"].sum()), 2)
    if abs(valeur.iloc[-1] - CAPITAL - gain) > 1:
        raise ValueError(f"{cas.version} {cas.periode} : la courbe ne finit pas sur le total.")
    trades = textes.lignes_trades(cas.trades, cas.clotures, COUT)
    return {
        "version": cas.version,
        "periode": cas.periode,
        "nom_periode": cas.nom_periode,
        "gain": gain,
        "frais": round(sum(t["frais"] for t in trades), 2),
        "baisse": perte_maximale(valeur),
        "reference_gain": float(reference.iloc[-1] - CAPITAL),
        "reference_baisse": perte_maximale(reference),
        "valeurs": valeur.round().astype(int).tolist(),
        "reference": reference.round().astype(int).tolist(),
        "trades": trades,
    }


def lire_films(chemin: Path) -> list[dict]:
    """Les films du bot. Aucun si le fichier manque ou s'il est abîmé : le carnet sort quand même."""
    if not chemin.exists():
        return []
    try:
        with gzip.open(chemin, "rt", encoding="utf-8") as fichier:
            return json.load(fichier)
    except (OSError, EOFError, ValueError) as erreur:
        print(f"Films illisibles, ancienne page gardée : {erreur}", file=sys.stderr)
        return []


def page_analyse(films: list[dict]) -> bytes | None:
    """« Dans la tête du bot », ou None s'il n'y a pas de film utilisable."""
    if not films:
        return None
    try:
        return interface.page(films).encode()
    except (KeyError, TypeError, ValueError) as erreur:
        print(f"Films inattendus, ancienne page gardée : {erreur!r}", file=sys.stderr)
        return None


def page(cas: list[dict], direct: dict, excel: bytes, analyse: bool = False) -> str:
    """Le modèle HTML avec ses données et le fichier Excel dedans."""
    donnees = {
        "capital": CAPITAL,
        "analyse": analyse,
        "direct": direct,
        "periodes": [
            {"cle": cle, "nom": nom, "debut": PERIODES[cle][0], "fin": PERIODES[cle][1]}
            for cle, nom in {c["periode"]: c["nom_periode"] for c in cas}.items()
        ],
        "versions": [
            {"cle": v, "nom": textes.VERSIONS[v][0], "texte": textes.VERSIONS[v][1]}
            for v in dict.fromkeys(c["version"] for c in cas)
        ],
        "lexique": textes.LEXIQUE,
        "cas": cas,
    }
    contenu = json.dumps(
        donnees,
        ensure_ascii=False,
        separators=(",", ":"),
        default=lambda d: d.strftime("%Y-%m-%d") if isinstance(d, pd.Timestamp) else d.item(),
    )
    return (
        MODELE.read_text(encoding="utf-8")
        .replace("__EXCEL__", base64.b64encode(excel).decode())
        .replace("__DONNEES__", contenu.replace("</", "<\\/").replace("'", "’"))
    )


def generer(sortie: Path, direct: dict, films: list[dict] | None = None) -> list[dict]:
    """Prépare tout en mémoire, puis remplace les fichiers. Une erreur laisse les anciens."""
    cas = [preparer(c) for c in lire_csv()]
    memoire = io.BytesIO()
    carnet_excel.ecrire(memoire, cas, direct)
    analyse = page_analyse(films or [])
    # L'onglet « Dans sa tête » n'apparaît que si sa page existe.
    onglet = analyse is not None or (sortie / "analyse.html").exists()
    html = page(cas, direct, memoire.getvalue(), onglet).encode()
    if analyse is not None:
        carnet_direct.ecrire_atomique(sortie / "analyse.html", analyse)
    carnet_direct.ecrire_atomique(sortie / "trades-bot.xlsx", memoire.getvalue())
    carnet_direct.ecrire_atomique(sortie / "index.html", html)
    return cas


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--bases", type=Path, default=carnet_direct.DONNEES)
    options.add_argument("--sortie", type=Path, default=SORTIE)
    options.add_argument("--hors-ligne", action="store_true", help="garde les derniers cours lus")
    o = options.parse_args()
    o.sortie.mkdir(parents=True, exist_ok=True)
    films = lire_films(o.sortie / "films.json.gz")
    direct = carnet_direct.lire(o.sortie, o.bases, not o.hors_ligne, films)
    for c in generer(o.sortie, direct, films):
        print(f"{c['version']} {c['periode']:7} {c['gain']:+10.2f} USDT  {len(c['trades'])} trades")
    for b in direct["bots"]:
        valeur = "" if b["valeur"] is None else f"{b['valeur']} USDT. "
        print(f"En direct, {b['cle']} {b['nom']} : {valeur}{b['pourquoi']}")
    print(f"Écrit dans {o.sortie} : {', '.join(sorted(f.name for f in o.sortie.glob('[ait]*.*')))}")


if __name__ == "__main__":
    main()
