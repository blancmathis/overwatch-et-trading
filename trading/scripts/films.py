"""Écrit site/films.json.gz : les films BTC et ETH en jour, complétés par le cerveau.

Usage : .venv/bin/python scripts/films.py [--hors-ligne]
Liste de films au schéma 2 de analyse/SCHEMA.md, sur les 3 dernières années. Les bougies viennent
de l'API publique de Binance, sans clé. Sans réseau, les dernières gardées servent, avec leur date.
"""

import gzip
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import requests
from backtests import PAIRES, PERIODES, RACINE
from carnet_direct import DONNEES, URL, ecrire_atomique, lire_bases
from etat_reel import jours_reels

import analyse
from analyse import cerveau

SITE = RACINE / "site"
PREMIERE_BOUGIE = pd.Timestamp("2017-08-17", tz="UTC")
PAGE = 1000  # bougies par appel
COLONNES = ["date", "open", "high", "low", "close", "volume"]
ANNEES = 3
# Le rejeu des trois bots part en liquide ce jour-là, comme dans resultats_nuit/ : une date fixe,
# sinon les décisions passées changeraient chaque matin. Les vrais départs sont dans les bases.
DEPART = PERIODES["finale"][0]


def telecharger(paire: str, maintenant: datetime) -> list[list]:
    """Toutes les bougies jour clôturées. Refuse un historique incomplet."""
    lignes, depuis = [], int(PREMIERE_BOUGIE.timestamp() * 1000)
    while True:
        reponse = requests.get(
            URL,
            params={
                "symbol": paire.replace("/", ""),
                "interval": "1d",
                "limit": PAGE,
                "startTime": depuis,
            },
            timeout=20,
        )
        reponse.raise_for_status()
        page = reponse.json()
        lignes += [b for b in page if b[6] < maintenant.timestamp() * 1000]
        if len(page) < PAGE:
            break
        depuis = page[-1][0] + 1
    jours = pd.to_datetime([b[0] for b in lignes], unit="ms", utc=True)
    hier = pd.Timestamp(maintenant).normalize() - pd.Timedelta(days=1)
    if not jours.equals(pd.date_range(PREMIERE_BOUGIE, hier, unit=jours.unit)):
        raise ValueError(f"{paire} : bougies incomplètes.")
    return [
        [j.strftime("%Y-%m-%d"), *map(float, b[1:6])] for j, b in zip(jours, lignes, strict=True)
    ]


def lire_bougies(cache: Path, maintenant: datetime, reseau: bool) -> dict:
    """{"date", "frais", "paires"}. Sans réseau : les dernières gardées, frais vaut False."""
    if reseau:
        try:
            paires = {p: telecharger(p, maintenant) for p in PAIRES}
        except (requests.RequestException, ValueError) as erreur:
            print(f"Bougies non mises à jour : {type(erreur).__name__}", file=sys.stderr)
        else:
            contenu = {"date": maintenant.isoformat(), "paires": paires}
            ecrire_atomique(cache, gzip.compress(json.dumps(contenu).encode(), mtime=0))
            return contenu | {"frais": True}
    if not cache.exists():
        sys.exit("Pas de réseau et aucune bougie gardée : film impossible.")
    return json.loads(gzip.decompress(cache.read_bytes())) | {"frais": False}


def lire_avis():
    from etude import avis

    try:
        return avis.charger()
    except FileNotFoundError as erreur:
        print(f"Films sans prévision ni preuves. {erreur}", file=sys.stderr)
        return None


def construire(bougies: dict, avis, bases: dict | None = None) -> list[dict]:
    """`bases` : par bot, lire_base ou une exception. Sans elles, tout le film est un rejeu."""
    lues = {b: x for b, x in (bases or {}).items() if isinstance(x, dict) and x["depart"]}
    tables = {
        p: pd.DataFrame(lignes, columns=COLONNES).assign(
            date=lambda x: pd.to_datetime(x["date"], utc=True)
        )
        for p, lignes in bougies["paires"].items()
    }
    btc, films = tables["BTC/USDT"], []
    clotures = {
        p: df.set_index(df["date"].dt.tz_localize(None))["close"] for p, df in tables.items()
    }
    fin_modele = avis.trimestres[-1]["fin"] if avis else None
    for paire, df in tables.items():
        dernier = df["date"].iloc[-1]
        film = analyse.film(
            df,
            paire,
            "1d",
            dernier - pd.DateOffset(years=ANNEES) + pd.Timedelta(days=1),
            reference=None if paire == "BTC/USDT" else btc,
        )
        reels = {b: jours_reels(b, base, paire, clotures) for b, base in lues.items()}
        cerveau.completer(film, avis, df, btc, DEPART, reels)
        film["donnees"] = {
            "telechargees_le": bougies["date"],
            "fraiches": bougies["frais"],
            "derniere_bougie": dernier.strftime("%Y-%m-%d"),
            "rejeu_depuis": DEPART,
            "departs_reels": {b: base["depart"] for b, base in lues.items()},
            "bases_illisibles": [b for b, x in (bases or {}).items() if isinstance(x, Exception)],
            # À partir de ce jour, le modèle continue sans rien apprendre de neuf.
            "modele_jusqu_au": fin_modele,
            "prevision_perimee": bool(avis) and dernier >= pd.Timestamp(fin_modele, tz="UTC"),
        }
        films.append(film)
    return films


def main(site: Path = SITE, reseau: bool = True, bases: Path = DONNEES) -> Path:
    site.mkdir(exist_ok=True)
    maintenant = datetime.now(UTC).replace(microsecond=0)
    bougies = lire_bougies(site / "films-bougies.json.gz", maintenant, reseau)
    films = construire(bougies, lire_avis(), lire_bases(bases))
    texte = json.dumps(films, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    sortie = site / "films.json.gz"
    ecrire_atomique(sortie, gzip.compress(texte.encode(), mtime=0))
    d = films[0]["donnees"]
    etat = "à jour" if d["fraiches"] else f"hors ligne, bougies du {d['telechargees_le']}"
    print(f"{sortie} : {len(films)} films jusqu'au {d['derniere_bougie']} ({etat})")
    return sortie


if __name__ == "__main__":
    if set(sys.argv[1:]) - {"--hors-ligne"}:
        sys.exit(__doc__)
    main(reseau="--hors-ligne" not in sys.argv)
