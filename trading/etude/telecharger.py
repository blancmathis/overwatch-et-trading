"""Choisit les paires et construit les bougies depuis les archives publiques Binance.

Usage : uv run python -m etude.telecharger [--refaire-univers]
Écrit etude/univers.json (gardé dans Git) et etude/donnees/*.parquet (hors Git).
"""

import hashlib
import io
import json
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from xml.etree import ElementTree

import httpx
import numpy as np
import pandas as pd

from etude import reglages as r

LISTE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
ARCHIVE = "https://data.binance.vision"
RACINE = "data/spot/monthly/klines/"
UNIVERS = r.DOSSIER / "univers.json"
XML = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
COLONNES = ["date", "open", "high", "low", "close", "volume", "fin", "volume_usdt"]

# Exclusions écrites avant de voir les classements.
STABLES = {
    "USDC", "BUSD", "TUSD", "PAX", "USDP", "USDS", "USDSB", "FDUSD", "DAI", "SUSD", "UST", "USTC",
    "USD1", "XUSD", "BFUSD", "USDE", "USDD", "PYUSD", "RLUSD", "GUSD", "FRAX", "LUSD", "USDJ", "U",
}  # fmt: skip
ETATS = {"EUR", "GBP", "AUD", "TRY", "BRL", "RUB", "UAH", "NGN", "ZAR", "BIDR", "IDRT", "BKRW"}
COPIES = {"PAXG", "XAUT", "WBTC", "WBETH", "BETH", "BNSOL", "EURI", "AEUR", "BTCB", "TBTC"}
LEVIER = ("UP", "DOWN", "BULL", "BEAR")


def exclue(symbole: str, symboles: set[str]) -> bool:
    base = symbole.removesuffix("USDT")
    if base in STABLES | ETATS | COPIES or base in LEVIER:
        return True
    return any(base.endswith(s) and f"{base.removesuffix(s)}USDT" in symboles for s in LEVIER)


def _pages(client: httpx.Client, prefixe: str, separateur: str = ""):
    """Parcourt toutes les pages d'une liste de l'archive."""
    marque = ""
    while True:
        reponse = client.get(
            LISTE, params={"prefix": prefixe, "delimiter": separateur, "marker": marque}
        )
        reponse.raise_for_status()
        page = ElementTree.fromstring(reponse.content)
        yield page
        if page.findtext("s:IsTruncated", namespaces=XML) != "true":
            return
        cles = [e.text for e in page.iterfind("s:Contents/s:Key", XML)]
        marque = page.findtext("s:NextMarker", namespaces=XML) or cles[-1]


def symboles_usdt(client: httpx.Client) -> list[str]:
    noms = {
        e.text.removeprefix(RACINE).strip("/")
        for page in _pages(client, RACINE, "/")
        for e in page.iterfind("s:CommonPrefixes/s:Prefix", XML)
    }
    return sorted(n for n in noms if n.endswith("USDT"))


def fichiers(client: httpx.Client, symbole: str, unite: str) -> dict[str, str]:
    """Mois disponibles et empreinte MD5 de chaque archive."""
    trouves = {}
    for page in _pages(client, f"{RACINE}{symbole}/{unite}/"):
        for e in page.iterfind("s:Contents", XML):
            cle = e.findtext("s:Key", namespaces=XML)
            if cle.endswith(".zip"):
                mois = cle.removesuffix(".zip")[-7:]
                if mois <= r.FIN_DONNEES:
                    trouves[mois] = e.findtext("s:ETag", namespaces=XML).strip('"')
    return trouves


def archive(client: httpx.Client, symbole: str, unite: str, mois: str, md5: str) -> pd.DataFrame:
    nom = quote(symbole)
    url = f"{ARCHIVE}/{RACINE}{nom}/{unite}/{nom}-{unite}-{mois}.zip"
    for essai in range(4):
        try:
            reponse = client.get(url)
            reponse.raise_for_status()
            if "-" not in md5 and hashlib.md5(reponse.content).hexdigest() != md5:
                raise ValueError(f"empreinte fausse : {url}")
            break
        except (httpx.HTTPError, ValueError):
            if essai == 3:
                raise
    with zipfile.ZipFile(io.BytesIO(reponse.content)) as z:
        texte = z.read(z.namelist()[0])
    df = pd.read_csv(io.BytesIO(texte), header=None, usecols=range(8), names=COLONNES, dtype=str)
    df = df[df["date"].str.isdigit()].astype(float)  # certains fichiers ont un en-tête
    # Depuis 2025, les dates de l'archive sont en microsecondes.
    ms = np.where(df["date"] > 1e14, df["date"] / 1000, df["date"])
    df["date"] = pd.to_datetime(ms.astype("int64"), unit="ms")
    return df.drop(columns="fin")


def choisir(classements: dict[int, list[str]], cotees: dict[str, str]) -> dict:
    """Applique la règle du protocole : K premières de chaque année, au moins 30 paires."""
    k, entrees = 0, {}
    while len(entrees) < r.PAIRES_MIN:
        k += 1
        entrees = {}
        for annee in sorted(classements):
            for symbole in classements[annee][:k]:
                entrees.setdefault(symbole, annee)
    paires = {s: {"entree": f"{a}-01-01", "imposee": False} for s, a in entrees.items()}
    for symbole in r.IMPOSEES:
        if symbole not in paires:
            annee = int(cotees[symbole][:4]) + 1
            paires[symbole] = {"entree": f"{annee}-01-01", "imposee": True}
    return {"k": k, "paires": dict(sorted(paires.items()))}


def univers(client: httpx.Client) -> dict:
    symboles = symboles_usdt(client)
    ensemble = set(symboles)
    retenus = [s for s in symboles if not exclue(s, ensemble)]
    with ThreadPoolExecutor(24) as pool:
        listes = dict(
            zip(retenus, pool.map(lambda s: fichiers(client, s, "1d"), retenus), strict=True)
        )
        travaux = [
            (s, annee, f"{annee - 1}-12", listes[s][f"{annee - 1}-12"])
            for s in retenus
            for annee in r.ANNEES
            if f"{annee - 1}-12" in listes[s]
        ]
        volumes = pool.map(
            lambda t: archive(client, t[0], "1d", t[2], t[3])["volume_usdt"].sum(), travaux
        )
        lignes = [(annee, s, v) for (s, annee, _, _), v in zip(travaux, volumes, strict=True)]
    tableau = pd.DataFrame(lignes, columns=["annee", "symbole", "volume"])
    tableau = tableau.sort_values(["annee", "volume", "symbole"], ascending=[True, False, True])
    classements = {int(a): g["symbole"].tolist() for a, g in tableau.groupby("annee")}
    resultat = choisir(classements, {s: min(m) for s, m in listes.items() if m})
    return {
        "regle": "PROTOCOLE.md, partie 2 : volume en USDT de décembre, sans regarder les gains",
        "choisi_le": str(pd.Timestamp.now(tz="UTC").date()),
        "fin_donnees": r.FIN_DONNEES,
        "candidates_par_annee": {str(a): len(c) for a, c in classements.items()},
        **resultat,
        "classements": {str(a): c[: resultat["k"] + 5] for a, c in classements.items()},
    }


def controler(df: pd.DataFrame, unite: str) -> dict:
    """Doublons, trous et bougies impossibles. Un trou est compté, jamais bouché."""
    pas = pd.Timedelta(hours=24 // r.UNITES[unite])
    ecarts = df["date"].diff().dropna()
    trous = ecarts[ecarts > pas]
    impossibles = (
        (df["high"] < df[["open", "close"]].max(axis=1))
        | (df["low"] > df[["open", "close"]].min(axis=1))
        | (df["low"] <= 0)
    )
    return {
        "bougies": len(df),
        "debut": str(df["date"].iloc[0]),
        "fin": str(df["date"].iloc[-1]),
        "trous": len(trous),
        "bougies_manquantes": int((trous / pas - 1).sum()),
        "coupures": int((ecarts > pd.Timedelta(days=r.TROU_MAX_JOURS)).sum()),
        "impossibles": int(impossibles.sum()),
    }


def construire(client: httpx.Client, symbole: str, unite: str) -> dict:
    mois = fichiers(client, symbole, unite)
    with ThreadPoolExecutor(8) as pool:
        morceaux = list(
            pool.map(lambda m: archive(client, symbole, unite, m, mois[m]), sorted(mois))
        )
    df = pd.concat(morceaux, ignore_index=True)
    doublons = int(df["date"].duplicated().sum())
    df = df.drop_duplicates("date").sort_values("date", ignore_index=True)
    df.to_parquet(r.DONNEES / f"{symbole}-{unite}.parquet")
    return {"doublons": doublons, **controler(df, unite)}


def principal(refaire: bool = False) -> None:
    r.DONNEES.mkdir(exist_ok=True)
    limites = httpx.Limits(max_connections=48)
    with httpx.Client(timeout=60, limits=limites, follow_redirects=True) as client:
        if refaire or not UNIVERS.exists():
            UNIVERS.write_text(json.dumps(univers(client), indent=1, ensure_ascii=False) + "\n")
        paires = json.loads(UNIVERS.read_text())["paires"]
        travaux = [(s, u) for s in paires for u in r.UNITES]
        with ThreadPoolExecutor(6) as pool:
            etats = pool.map(lambda t: construire(client, *t), travaux)
            controle = {f"{s}-{u}": e for (s, u), e in zip(travaux, etats, strict=True)}
    (r.DONNEES / "controle.json").write_text(json.dumps(controle, indent=1))
    print(pd.DataFrame(controle).T.to_string())


if __name__ == "__main__":
    principal("--refaire-univers" in sys.argv)
