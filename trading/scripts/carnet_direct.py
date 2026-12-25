"""Les simulations en direct : lit la base de chaque bot et les cours publics, sans rien modifier.

Les bases sont ouvertes en lecture seule. Les cours viennent de Binance, sans clé. Sans réseau, les
derniers cours gardés servent, avec leur date. La bougie du jour, non clôturée, ne donne que le
dernier prix : elle n'entre jamais dans la moyenne ni dans les signaux.
Un trade se compte depuis ses ordres : la table des trades ne garde que la mise et le prix du
moment, pas la somme des achats. Un test compare les gains à ceux que Freqtrade calcule.
"""

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import carnet_textes as textes
import pandas as pd
import requests
import talib
from backtests import CAPITAL, COUT, PAIRES, RACINE

sys.path.append(str(RACINE))
import etat_reel
from etat_reel import VENTES_MOTEUR

import analyse
from analyse.base import REGISTRE

DONNEES = RACINE / "data"
AGENTS = {
    "A": "local.bot-trading.simulation",
    "E": "local.bot-trading.simulation-E",
    "F": "local.bot-trading.simulation-F",
}
URL = "https://data-api.binance.vision/api/v3/klines"
MOYENNE = 200
JOURS_BOUGIES, JOURS_FIGURES, JOURS_GRAPHIQUE = 7, 30, 180


def ecrire_atomique(chemin: Path, contenu: bytes) -> None:
    """Remplace le fichier d'un coup : un lecteur voit l'ancien ou le nouveau, jamais un morceau."""
    provisoire = chemin.with_name(f".{chemin.name}.{os.getpid()}.tmp")
    try:
        provisoire.write_bytes(contenu)
        provisoire.replace(chemin)
    finally:
        provisoire.unlink(missing_ok=True)


def lire_base(chemin: Path) -> dict | None:
    """Départ, trades et ordres d'un bot. None si la base n'existe pas encore."""
    if not chemin.exists():
        return None
    # Bot arrêté proprement : plus de journal -wal. « immutable » évite alors d'en recréer un.
    journal = chemin.with_name(chemin.name + "-wal").exists()
    options = "mode=ro" if journal else "mode=ro&immutable=1"
    with closing(sqlite3.connect(f"{chemin.resolve().as_uri()}?{options}", uri=True)) as base:
        base.execute("PRAGMA query_only = 1")
        base.execute("BEGIN")  # une seule photo de la base pour toutes les lectures
        trades = pd.read_sql_query(
            "SELECT id, pair, is_open, open_date, close_date, open_rate, close_rate, amount, "
            "fee_open, fee_close, stop_loss, enter_tag, exit_reason FROM trades ORDER BY id",
            base,
        )
        ordres = pd.read_sql_query(
            "SELECT ft_trade_id AS trade, ft_order_side = 'buy' AS achat, ft_is_open AS en_cours, "
            "COALESCE(order_filled_date, order_date) AS date, "
            "COALESCE(average, price, stop_price, ft_price) AS prix, "
            "COALESCE(filled, 0) - COALESCE(ft_fee_base, 0) AS quantite, ft_order_tag AS raison "
            "FROM orders ORDER BY id",
            base,
        )
        depart = base.execute(
            "SELECT datetime_value FROM KeyValueStore WHERE key = 'bot_start_time'"
        ).fetchone()
    for table, colonne in ((trades, "open_date"), (trades, "close_date"), (ordres, "date")):
        table[colonne] = pd.to_datetime(table[colonne], format="ISO8601")
    return {
        "depart": depart and depart[0].replace(" ", "T") + "Z",
        "trades": trades,
        "ordres": ordres,
    }


def telecharger_cours(maintenant: datetime) -> dict:
    """Bougies d'un jour clôturées et dernier prix de chaque paire. Refuse des bougies à trous."""
    cours = {"date": maintenant.isoformat(), "paires": {}}
    hier = pd.Timestamp(maintenant.date() - timedelta(days=1))
    for paire in PAIRES:
        reponse = requests.get(
            URL,
            params={"symbol": paire.replace("/", ""), "interval": "1d", "limit": 1000},
            timeout=20,
        )
        reponse.raise_for_status()
        brutes = reponse.json()
        cloturees = [b for b in brutes if b[6] < maintenant.timestamp() * 1000]
        jours = pd.to_datetime([b[0] for b in cloturees], unit="ms")
        if len(jours) < MOYENNE or not jours.equals(pd.date_range(end=hier, periods=len(jours))):
            raise ValueError(f"{paire} : bougies incomplètes.")
        cours["paires"][paire] = {
            "prix": float(brutes[-1][4]),
            "debut": str(jours[0].date()),
            "bougies": [[float(v) for v in b[1:5]] for b in cloturees],
        }
    return cours


def lire_cours(cache: Path, maintenant: datetime, reseau: bool = True) -> tuple[dict | None, bool]:
    """Les cours, et s'ils sont frais. Sans réseau : les derniers gardés, ou None."""
    if reseau:
        try:
            cours = telecharger_cours(maintenant)
        except (requests.RequestException, ValueError) as erreur:
            print(f"Cours non mis à jour : {type(erreur).__name__}", file=sys.stderr)
        else:
            ecrire_atomique(cache, json.dumps(cours).encode())
            return cours, True
    return (json.loads(cache.read_text()) if cache.exists() else None), False


def bot_en_marche(agent: str) -> bool | None:
    """Demande à macOS si le bot tourne. None si la question n'a pas de sens sur cette machine."""
    try:
        reponse = subprocess.run(
            ["launchctl", "print", f"gui/{os.getuid()}/{agent}"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    return reponse.returncode == 0 and "\n\tstate = running\n" in reponse.stdout


def tableau_bougies(paire: dict) -> pd.DataFrame:
    jours = pd.date_range(paire["debut"], periods=len(paire["bougies"]))
    return pd.DataFrame(paire["bougies"], jours, ["open", "high", "low", "close"])


def analyser(paire: str, cours: dict, film: dict | None = None) -> dict:
    """La moyenne que suivent A et E, puis ce que le moteur analyse/ a vu dans le film.

    Le film est la seule source des bougies et des figures : la page « Dans sa tête » lit le même.
    """
    df = tableau_bougies(cours)
    moyennes = talib.SMA(df["close"], timeperiod=MOYENNE)
    cloture, moyenne = float(df["close"].iloc[-1]), float(moyennes.iloc[-1])
    contexte = analyse.contexte(df.rename_axis("date").reset_index().assign(volume=0.0))
    return {
        "crypto": paire.split("/")[0],
        "date": df.index[-1],
        "cloture": cloture,
        "moyenne": moyenne,
        "ecart": cloture / moyenne - 1,
        "prix": cours["prix"],
        "courbe": textes.COURBES[contexte["regime"].iloc[-1]],
        "analyse_du": film["date"] if film else None,
        "bougies": film["bougies"] if film else [],
        "figures": film["figures"] if film else [],
        "graphique": {
            "debut": df.index[-JOURS_GRAPHIQUE:][0],
            "clotures": df["close"].tail(JOURS_GRAPHIQUE).tolist(),
            "moyennes": [None if pd.isna(m) else m for m in moyennes.tail(JOURS_GRAPHIQUE)],
        },
    }


def _trade(t, ordres: list, prix: float | None, clotures: pd.Series, maintenant: datetime) -> dict:
    """Une ligne du site et de l'Excel. Gain latent : celui d'une vente totale au dernier cours."""
    achats = [o for o in ordres if o.achat]
    ventes = [o for o in ordres if not o.achat]
    crypto = t.pair.split("/")[0]
    mise = sum(o.montant for o in achats)
    entree = mise / sum(o.quantite for o in achats)
    debut = achats[0].date.normalize()
    if t.is_open:
        reste = max(0.0, sum(o.quantite if o.achat else -o.quantite for o in ordres))
        valeur = None if prix is None else reste * prix * (1 - t.fee_close)
        fin, duree = None, (maintenant.date() - debut.date()).days
    else:
        valeur, fin = 0.0, ventes[-1].date.normalize()
        # Un ordre part quelques secondes après minuit : compter les jours du calendrier.
        duree = (fin - debut).days
    gain = None if valeur is None else sum(o.flux for o in ordres) + valeur
    paye = -sum(o.flux for o in achats)
    frais = sum(o.frais for o in ordres)
    ligne = {
        "numero": int(t.id),
        "crypto": crypto,
        "date_entree": debut,
        "prix_entree": entree,
        "mise": round(mise, 2),
        "raison_entree": textes.raison(achats[0].raison or t.enter_tag or "Raison non notée"),
        "gain": None if gain is None else round(gain, 2),
        "gain_pct": None if gain is None else round(gain / paye, 4),
        "duree": duree,
        "ordres": [
            {
                "date": o.date.normalize(),
                "action": "Achat" if o.achat else "Vente",
                "montant": round(o.montant, 2),
                "prix": o.prix,
                "raison": textes.raison(VENTES_MOTEUR.get(o.raison, o.raison or "")),
            }
            for o in ordres
        ],
        "nb_ordres": textes.compter_ordres(len(achats), len(ventes)),
    }
    if t.is_open:
        return ligne | {
            "prix": prix,
            "arret": t.stop_loss,
            "tenu": valeur,
            "frais": round(frais + reste * (prix or 0) * t.fee_close, 2),
            "phrase": textes.position_ouverte(crypto, entree, prix, len(achats), len(ventes)),
        }
    sortie = sum(o.montant for o in ventes) / sum(o.quantite for o in ventes)
    raison = VENTES_MOTEUR.get(t.exit_reason, t.exit_reason or "Raison non notée")
    resume = SimpleNamespace(
        paire=t.pair, date_entree=debut, date_sortie=fin, prix_entree=entree, prix_sortie=sortie,
        gain_net_usdt=gain, duree_jours=duree, raison_sortie=raison,
    )  # fmt: skip
    return ligne | {
        "date_sortie": fin,
        "prix_sortie": sortie,
        "raison_sortie": textes.raison(raison),
        "frais": round(frais, 2),
        "phrase": textes.ce_qui_s_est_passe(resume, clotures)
        if len(ordres) == 2
        else textes.trade_a_plusieurs_ordres(resume, len(achats), len(ventes)),
    }


def _moment(iso: str) -> pd.Timestamp:
    return pd.Timestamp(iso).tz_convert(None)


def _courbe(
    depart: str | None, faits: list[tuple], clotures: dict, cours: dict | None, valeur: float | None
) -> list[list]:
    """[moment, valeur] : le départ, la fin de chaque journée, puis maintenant.

    `faits` : (paire, frais de vente, ordre). Même calcul que la valeur affichée : le prix d'une
    vente totale, frais compris.
    """
    if not (depart and clotures and valeur is not None):
        return []
    debut, maintenant = _moment(depart), _moment(cours["date"])
    points = [[debut, CAPITAL]]
    derniere = min(c.index[-1] for c in clotures.values())
    for jour in pd.date_range(debut.normalize(), derniere):
        minuit = jour + pd.Timedelta(days=1)
        total = CAPITAL
        for paire, frais, o in faits:
            if o.date < minuit:
                reste = o.quantite if o.achat else -o.quantite
                total += o.flux + reste * clotures[paire].get(jour, o.prix) * (1 - frais)
        points.append([minuit, round(total, 2)])
    if maintenant > points[-1][0]:
        points.append([maintenant, valeur])
    else:
        points[-1][1] = valeur
    return [[p.isoformat() + "Z", v] for p, v in points]


def _garder(depart: str | None, clotures: dict, cours: dict | None) -> list[list]:
    """Acheter moitié BTC, moitié ETH au départ, puis garder. Mêmes frais, même calcul."""
    if not (depart and clotures):
        return []
    # Le prix du départ : la clôture la plus proche. Un départ à 23 h 48 prend celle du soir même.
    veille = _moment(depart).round("D") - pd.Timedelta(days=1)
    if any(veille not in c.index for c in clotures.values()):
        return []
    faits = []
    for paire, serie in clotures.items():
        mise = CAPITAL / len(clotures)
        quantite = mise / (serie[veille] * (1 + COUT))
        ordre = SimpleNamespace(
            achat=1, date=_moment(depart), prix=serie[veille], quantite=quantite, flux=-mise
        )
        faits.append((paire, COUT, ordre))
    valeur = CAPITAL + sum(
        o.flux + o.quantite * cours["paires"][p]["prix"] * (1 - f) for p, f, o in faits
    )
    return _courbe(depart, faits, clotures, cours, round(valeur, 2))


def preparer_bot(
    cle: str,
    base: dict | None,
    cours: dict | None,
    marche: bool | None,
    maintenant: datetime,
    marches: list[dict],
    films: dict | None = None,
) -> dict:
    """Un bot : ce qu'il vaut, ce qu'il tient, ses trades et sa décision du jour."""
    nom, regle = textes.BOTS[cle]
    clotures = {p: tableau_bougies(c)["close"] for p, c in cours["paires"].items()} if cours else {}
    lance = bool(base and base["depart"])
    trades, faits = [], []
    for t in base["trades"].itertuples() if base else ():
        siens = etat_reel.ordres_du_trade(t, base["ordres"])
        if not any(o.achat for o in siens):
            continue  # achat envoyé mais pas exécuté : il n'y a encore rien à montrer
        prix = cours["paires"][t.pair]["prix"] if cours else None
        faits += [(t.pair, t.fee_close, o) for o in siens]
        trades.append(
            (t, _trade(t, siens, prix, clotures.get(t.pair, textes.SANS_COURS), maintenant))
        )
    fermes = [ligne for t, ligne in trades if not t.is_open]
    positions = [ligne for t, ligne in trades if t.is_open]
    realise = round(sum(t["gain"] for t in fermes), 2)
    connu = all(p["gain"] is not None for p in positions)
    latent = round(sum(p["gain"] for p in positions), 2) if connu else None
    valeur = round(CAPITAL + realise + latent, 2) if connu else None
    decisions = []
    for m in marches:
        if not lance:
            break
        reel = etat_reel.a_la_cloture(cle, base, f"{m['crypto']}/USDT", m["date"], clotures)
        jour = (films or {}).get(m["crypto"])
        decisions.append(
            textes.decision(cle, m, reel["part_tenue"], jour, bool(reel["ordres_apres"]))
        )
    garder = _garder(base["depart"], clotures, cours) if lance else []
    return {
        "cle": cle,
        "nom": nom,
        "regle": regle,
        "lance": lance,
        "marche": marche if lance else None,
        "depart": base["depart"] if lance else None,
        "realise": realise if lance else None,
        "latent": latent if lance else None,
        "valeur": valeur if lance else None,
        "gain_pct": round(valeur / CAPITAL - 1, 4) if lance and connu else None,
        "garder_pct": round(garder[-1][1] / CAPITAL - 1, 4) if garder else None,
        "courbe": _courbe(base["depart"], faits, clotures, cours, valeur) if lance else [],
        "garder": garder,
        "positions": positions,
        "trades": fermes,
        "decisions": decisions,
        "pourquoi": textes.pourquoi(cle, lance, len(fermes), len(positions), marches, films or {}),
    }


def preparer(
    bases: dict[str, dict | None],
    cours: dict | None,
    frais: bool,
    en_marche: dict[str, bool | None],
    maintenant: datetime,
    films: dict | None = None,
) -> dict:
    """Tout ce que le site et l'Excel affichent des simulations en direct.

    `bases` : par bot, le résultat de lire_base, ou une exception si la base est illisible.
    `films` : par crypto, le dernier jour analysé (voir derniers_jours).
    """
    lus = films or {}
    marches = [
        analyser(paire, c, lus.get(paire.split("/")[0]))
        for paire, c in (cours["paires"] if cours else {}).items()
    ]
    bots = []
    for cle in textes.BOTS:
        base = bases.get(cle)
        illisible = isinstance(base, Exception)
        bot = preparer_bot(
            cle, None if illisible else base, cours, en_marche.get(cle), maintenant, marches, films
        )
        if illisible:
            bot |= {"pourquoi": "Sa base n'a pas pu être lue. Nouvel essai à la mise à jour."}
        bots.append(bot | {"illisible": illisible})
    connus = [b["valeur"] for b in bots if b["valeur"] is not None]
    for b in bots:
        b["rang"] = None if b["valeur"] is None else 1 + sum(v > b["valeur"] for v in connus)
    premier = min((b for b in bots if b["garder"]), key=lambda b: b["depart"], default=None)
    return {
        "maj": maintenant.isoformat(),
        "capital": CAPITAL,
        "date_cours": cours and cours["date"],
        "cours_frais": frais,
        "alertes": textes.alertes_analyse(lus, marches),
        "bots": [{k: v for k, v in b.items() if k != "garder"} for b in bots],
        "garder": premier["garder"] if premier else [],
        "classement": textes.classement(bots),
        "marches": marches,
        "jours_bougies": JOURS_BOUGIES,
        "jours_figures": JOURS_FIGURES,
    }


def _signaux(film: dict, famille: str, jours: int) -> list[dict]:
    """Les formes confirmées pendant les derniers jours du film, la plus récente d'abord."""
    fin = pd.Timestamp(film["jours"][-1]["date"])
    vus = []
    for o in film.get("observations") or []:
        etapes = {e["statut"]: e["date"] for e in o["etapes"]}
        date = pd.Timestamp(etapes.get("confirmee"))
        if o["famille"] != famille or pd.isna(date) or (fin - date).days >= jours:
            continue
        suite = next((mot for cle, mot in textes.SUITES.items() if cle in etapes), "")
        vus.append(
            {
                "date": date,
                "nom": o["nom"].removesuffix(" (hausse)").removesuffix(" (baisse)"),
                "sens": {1: "hausse", -1: "baisse"}.get(o["sens"], "neutre"),
                "texte": REGISTRE[o["type"]].explication + suite,
            }
        )
    return sorted(vus, key=lambda s: s["date"], reverse=True)


def derniers_jours(films: list[dict]) -> dict[str, dict]:
    """Par crypto, ce que le carnet lit dans le film au dernier jour analysé."""
    return {
        film["paire"].split("/")[0]: {
            "date": film["jours"][-1]["date"],
            "score": (film["jours"][-1].get("lecture") or {}).get("score"),
            "part_voulue": film["jours"][-1].get("part_voulue"),
            "bougies": _signaux(film, "bougie", JOURS_BOUGIES),
            "figures": _signaux(film, "figure", JOURS_FIGURES),
            "donnees": film.get("donnees") or {},
        }
        for film in films
        if film.get("jours")
    }


def lire_bases(dossier: Path = DONNEES) -> dict[str, dict | Exception | None]:
    """Par bot : lire_base, ou l'erreur si sa base est illisible."""
    lues = {}
    for cle in textes.BOTS:
        try:
            lues[cle] = lire_base(dossier / f"simulation_{cle}.db")
        except (sqlite3.Error, pd.errors.DatabaseError) as erreur:
            # Un bot qui démarre n'a pas fini d'écrire ses tables : les deux autres restent lisibles.
            print(f"Base du bot {cle} illisible : {erreur}", file=sys.stderr)
            lues[cle] = erreur
    return lues


def lire(
    sortie: Path, bases: Path = DONNEES, reseau: bool = True, films: list[dict] | None = None
) -> dict:
    """Lit tout maintenant. Les cours gardés vont dans `sortie`, jamais à côté des bases."""
    maintenant = datetime.now(UTC).replace(microsecond=0)
    cours, frais = lire_cours(sortie / "cours-direct.json", maintenant, reseau)
    lues = lire_bases(bases)
    en_marche = {cle: bot_en_marche(agent) for cle, agent in AGENTS.items()}
    return preparer(lues, cours, frais, en_marche, maintenant, derniers_jours(films or []))
