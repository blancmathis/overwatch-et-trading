"""Films d'exemple au schéma 2, pour regarder la page sans attendre analyse/cerveau.py.

Vraies bougies, vrai moteur (analyse.film), vraies preuves et vrais avis datés (etude.avis, si
etude/sorties/avis.joblib est là ; sinon rien n'est affiché comme prouvé). Seul le cerveau est
provisoire : il suit les règles écrites dans le contrat T-014, avec des phrases plus courtes.
Rien ici ne sert à décider.

Usage : .venv/bin/python -m interface.exemple [DOSSIER [FILMS]]
FILMS : les vrais films (site/films.json.gz), pour contrôler la page avec eux.
Écrit films.json.gz, analyse.html, analyse-cas.html et analyse-futur.html (pour controle.cjs).
"""

import copy
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import analyse

RACINE = Path(__file__).parents[1]
DEBUT = "2023-12-01"  # trois ans de lecture
FINIES = ("atteinte", "annulee", "expiree")
POIDS = {
    "tendance": 3, "structure": 3, "niveau": 2, "ligne": 2, "figure": 2, "unites": 2,
    "elan": 1, "volume": 1, "bougie": 1, "relatif": 1,
}  # fmt: skip
ENTREE, SORTIE, VOLATILITE, ECART = 0.25, 0.0, 0.40, 0.20
ETAPES = {
    "tendance": ("Où va la tendance longue ?", ("tendance",)),
    "structure": ("Les creux et les sommets montent ou descendent ?", ("structure",)),
    "niveaux": ("Où le cours a-t-il déjà calé ?", ("niveau", "ligne")),
    "figures": ("Le cours dessine-t-il une forme connue ?", ("figure",)),
    "bougies": ("Que disent les dernières journées ?", ("bougie",)),
    "elan": ("Le mouvement accélère ou s'essouffle ?", ("elan", "volatilite")),
    "volume": ("Y a-t-il du monde derrière ce mouvement ?", ("volume",)),
    "unites": ("La semaine et le Bitcoin disent-ils pareil ?", ("unites", "relatif")),
}


def fr(prix: float) -> str:
    return f"{prix:,.0f}".replace(",", " ")


def statut(o: dict, jour: str) -> str | None:
    return next((e["statut"] for e in reversed(o["etapes"]) if e["date"] <= jour), None)


def lire(observations: list[dict], jour: str) -> dict:
    """Score de lecture : règle fixée dans T-014, sur les indices confirmés et actifs."""
    familles, poids = {}, {}
    for famille, p in POIDS.items():
        siennes = [
            o for o in observations
            if o["famille"] == famille and o["sens"] and statut(o, jour) == "confirmee"
        ]  # fmt: skip
        total = sum(o["force"] for o in siennes)
        if total:
            s = sum(o["sens"] * o["force"] for o in siennes) / total * min(1, total)
            familles[famille], poids[famille] = round(s, 4), p
    score = sum(poids[f] * s for f, s in familles.items()) / sum(POIDS.values())
    avis = "hausse" if score >= ENTREE else "baisse" if score <= -ENTREE else "partage"
    net = "nettement " if abs(score) >= 0.45 else ""
    phrase = {
        "hausse": f"Le graphique penche {net}vers la hausse.",
        "baisse": f"Le graphique penche {net}vers la baisse.",
        "partage": "Le graphique est partagé." if familles else "Le graphique ne dit rien de net.",
    }[avis]
    return {
        "score": round(score, 4),
        "avis": avis,
        "phrase": phrase,
        "familles": familles,
        "poids": poids,
    }


def raisonner(
    vives: list[dict], jour: str, lecture: dict, preuves: dict | None, raison: str
) -> list[dict]:
    etapes = []
    for cle, (question, familles) in ETAPES.items():
        siennes = [o for o in vives if o["famille"] in familles]
        net = sum(lecture["familles"].get(f, 0) * POIDS.get(f, 0) for f in familles) / 18
        reponse = "Rien de marquant en ce moment."
        if siennes:
            fort = max(siennes, key=lambda o: (statut(o, jour) == "confirmee", o["force"]))
            reste = len(siennes) - 1
            reponse = fort["nom"] + (
                f", et {reste} autre{'s' * (reste > 1)} signe{'s' * (reste > 1)}." if reste else "."
            )
        etapes.append(
            {"etape": cle, "question": question, "reponse": reponse, "sens": int(np.sign(round(net, 3))),
             "poids": round(abs(net), 3), "observations": [o["id"] for o in siennes]}
        )  # fmt: skip
    prouves = [
        o["id"] for o in vives
        if (preuves or {}).get(f"{o['type']}|tous", {}).get("verdict") == "utile"
    ]  # fmt: skip
    etapes += [
        {"etape": "preuves", "question": "Ces indices ont-ils déjà fait leurs preuves ?", "sens": 0, "poids": 0,
         "reponse": f"{len(prouves) or 'Aucun'} sur {len(vives)}.", "observations": prouves},
        {"etape": "confluence", "question": "Les indices vont-ils dans le même sens ?", "poids": round(abs(lecture["score"]), 3),
         "sens": {"hausse": 1, "baisse": -1}.get(lecture["avis"], 0), "reponse": lecture["phrase"], "observations": []},
        {"etape": "decision", "question": "Alors, que faire ?", "sens": 0, "poids": 0, "reponse": raison, "observations": []},
    ]  # fmt: skip
    return etapes


class Bot:
    """La mise tenue par un bot d'un jour à l'autre."""

    def __init__(self):
        self.part = 0.0

    def decider(self, investir: bool, voulue: float) -> tuple[str, float]:
        avant = self.part
        if not investir:
            self.part = 0.0
            return ("vendre" if avant else "attendre"), 0.0
        if not avant or abs(voulue - avant) >= ECART:
            self.part = round(voulue, 4)
        action = "acheter" if self.part > avant else "alleger" if self.part < avant else "garder"
        return action, self.part


def completer(film: dict, bougies: pd.DataFrame, fiches: dict, preuves_datees: list[dict]) -> dict:
    """Le même film au schéma 2. fiches : etude.avis, jour par jour ; vide si l'étude manque."""
    c = bougies["close"]
    moyenne = c.rolling(200).mean()
    volatilite = np.sqrt((np.log(c).diff() ** 2).ewm(alpha=0.06, adjust=False).mean() * 365)
    dates = pd.to_datetime(bougies["date"]).dt.strftime("%Y-%m-%d")
    par_jour = {d: k for k, d in enumerate(dates)}
    par_id = {o["id"]: o for o in film["observations"]}
    bots = {cle: Bot() for cle in "AEF"}
    for jour in film["jours"]:
        d, k = jour["date"], par_jour[jour["date"]]
        prix, m, part = float(c[k]), float(moyenne[k]), min(1.0, VOLATILITE / float(volatilite[k]))
        vives = [par_id[a] for a in jour["actives"]]
        lecture = lire(vives, d)
        score, au_dessus = lecture["score"], prix > m
        cote = "au-dessus" if au_dessus else "sous"
        suit = score > SORTIE if bots["F"].part else score >= ENTREE
        regles = {
            "A": (au_dessus, 1.0, f"Le cours est {cote} de sa moyenne de 200 jours.".replace("sous de", "sous")),
            "E": (au_dessus, part, f"Le cours est {cote} de sa moyenne de 200 jours.".replace("sous de", "sous")
                  + (f" Il mise {part:.0%} de sa part, selon l'agitation du marché.".replace("%", " %") if au_dessus else "")),
            "F": (suit, part, lecture["phrase"] + ("" if suit else " Il attend une lecture plus nette." if score > 0 else "")),
        }  # fmt: skip
        contraire = f"Le cours finit une journée {'sous' if au_dessus else 'au-dessus de'} {fr(m)}, sa moyenne de 200 jours."
        change = {
            "A": [contraire], "E": [contraire],
            "F": ["Sa lecture retombe à 0 ou moins."] if suit else ["Sa lecture monte à +0,25 ou plus."],
        }  # fmt: skip
        decisions = {}
        for cle, (investir, voulue, raison) in regles.items():
            action, tenue = bots[cle].decider(investir, voulue)
            decisions[cle] = {
                "action": action,
                "part_investie": tenue,
                "raison": raison,
                "change_avis_si": change[cle],
            }
        fiche = fiches.get(d) or {}
        ecart = (fiche.get("mouvement") or {}).get("ecart_type")
        connues = [p for p in preuves_datees if p["arrete"] <= d]
        # Prix du scénario : les niveaux des indices actifs les plus proches, sinon les bords de 20 jours.
        niveaux = sorted(
            {round(o[x]) for o in vives for x in ("declencheur", "invalidation") if o[x] and abs(o[x] / prix - 1) < 0.15}
        )  # fmt: skip
        vingt = bougies.iloc[max(0, k - 19) : k + 1]
        haut = next(
            (x for x in niveaux if x > 1.01 * prix), max(float(vingt["high"].max()), 1.01 * prix)
        )
        bas = next(
            (x for x in reversed(niveaux) if x < 0.99 * prix),
            min(float(vingt["low"].min()), 0.99 * prix),
        )
        jour |= {
            "lecture": lecture,
            "raisonnement": raisonner(vives, d, lecture, connues[-1]["preuves"] if connues else None, decisions["F"]["raison"]),
            "pour": [o["id"] for o in vives if o["sens"] > 0],
            "contre": [o["id"] for o in vives if o["sens"] < 0],
            "prevision": fiche and {
                "horizon_jours": 10, "confiance": "faible",
                **{x: fiche["prevision"][x] for x in ("proba_hausse", "normale", "intervalle", "bat_la_normale")},
            } or None,
            "mouvement": ecart and {
                "horizon_jours": 10, "niveau": fiche["mouvement"]["niveau"],
                **{x: ecart[x] for x in ("pct", "intervalle_pct", "annee_pct")},
            } or None,
            "scenarios": [
                {"sens": 1, "si": f"clôture au-dessus de {fr(haut)}", "alors": "la hausse peut continuer", "niveau": haut, "objectif": None},
                {"sens": -1, "si": f"clôture sous {fr(bas)}", "alors": "la baisse peut continuer", "niveau": bas, "objectif": None},
            ],
            "decisions": decisions,
            "decision": decisions["F"],
        }  # fmt: skip
    del film["preuves"]
    return {**film, "schema": 2, "exemple": True, "preuves_datees": preuves_datees}


def _bougies(crypto: str, unite: str) -> pd.DataFrame | None:
    """Les données de l'étude si elles sont là, sinon celles des tests."""
    large = RACINE / f"etude/donnees/{crypto}USDT-{unite}.parquet"
    if large.exists():
        return pd.read_parquet(large)
    court = RACINE / f"tests/donnees_analyse/{crypto}_{unite}.csv.gz"
    return pd.read_csv(court) if court.exists() else None


def films(debut: str = DEBUT) -> list[dict]:
    """BTC et ETH en jour, du début demandé à la dernière bougie connue."""
    from etude import avis

    etude = avis.charger() if avis.FICHIER.exists() else None
    btc = _bougies("BTC", "1d")
    resultat = []
    for crypto in ("BTC", "ETH"):
        paire, df = f"{crypto}/USDT", _bougies(crypto, "1d")
        film = analyse.film(
            df, paire, "1d", debut, btc if crypto != "BTC" else None, _bougies(crypto, "4h")
        )
        fiches = etude.jours(paire, df, btc, debut) if etude else {}
        datees = [etude.preuves(a) for a in etude.arretes] if etude else []
        datees = [{"arrete": p["arrete"], "preuves": p["preuves"]} for p in datees]
        resultat.append(completer(film, df, fiches, datees))
    # json : les nombres de numpy deviennent des nombres simples, comme dans un vrai fichier.
    return json.loads(json.dumps(resultat, default=lambda x: x.item()))


def cas_limites(base: dict) -> list[dict]:
    """Un film vide, un film chargé (40 observations actives), un film plein de null."""
    vide = {
        **base,
        "paire": "VIDE/USDT",
        "courbes": {},
        "observations": [],
        "jours": [],
        "preuves_datees": [],
    }
    vide["bougies"] = base["bougies"][-90:]

    charge = copy.deepcopy({**base, "paire": "CHARGE/USDT"})
    dernier = charge["jours"][-1]
    ids, pris, copies = set(dernier["actives"]), [], []
    for o in reversed(charge["observations"]):
        if len(ids) >= 40:
            break
        if o["id"] in ids or not o["dessin"] or pris.count(o["type"]) >= 3:
            continue
        pris.append(o["type"])
        # Une copie, vue le dernier jour : les jours d'avant ne changent pas.
        vue = {
            "vu_le": dernier["date"],
            "etapes": [{"date": dernier["date"], "statut": "confirmee"}],
        }
        copies.append({**o, "id": o["id"] + ":copie", **vue, "issue": "active", "fin": None})
        ids.add(copies[-1]["id"])
        dernier["actives"].append(copies[-1]["id"])
    charge["observations"] += copies
    vives = [o for o in charge["observations"] if o["id"] in ids]
    dernier["lecture"] = lire(vives, dernier["date"])
    dernier["raisonnement"] = raisonner(
        vives, dernier["date"], dernier["lecture"], None, "Attendre."
    )

    nuls = copy.deepcopy(
        {**base, "paire": "NULL/USDT", "genere_le": None, "preuves_datees": None, "courbes": None}
    )
    nuls["bougies"] = [[*b[:5], None] for b in base["bougies"][-60:]]
    debut = nuls["bougies"][0][0]
    nuls["observations"] = [o for o in nuls["observations"] if o["vu_le"] >= debut]
    for k, o in enumerate(nuls["observations"]):
        for champ in ("force", "fin", "issue", "constat", "sens", "etapes", "dessin", "nom")[
            k % 3 :
        ]:
            o[champ] = None
    nuls["jours"] = nuls["jours"][-60:]
    for k, j in enumerate(nuls["jours"]):
        for champ in [c for c in j if c != "date"][k % 4 :: 2 if k % 2 else 1]:
            j[champ] = None
        for champ in ("lecture", "mouvement", "prevision"):
            if j[champ] and k % 3 == 0:
                j[champ] = dict.fromkeys(j[champ])
        if j["decisions"] and k % 3 == 1:
            j["decisions"] = {"A": None, "E": dict.fromkeys(j["decisions"]["E"])}
    return [vide, charge, nuls]


def tronquer(film: dict, jour: str) -> dict:
    """Le même film, tel qu'il aurait été écrit le soir du jour donné. Sert à chercher du futur caché."""
    court = copy.deepcopy(film)
    n = sum(b[0] <= jour for b in film["bougies"])
    court["bougies"] = court["bougies"][:n]
    court["courbes"] = {k: v[:n] for k, v in (film["courbes"] or {}).items()}
    court["jours"] = [j for j in court["jours"] if j["date"] <= jour]
    court["preuves_datees"] = [p for p in court["preuves_datees"] or [] if p["arrete"] <= jour]
    court["observations"] = [o for o in court["observations"] if o["vu_le"] <= jour]
    for o in court["observations"]:
        o["etapes"] = [e for e in o["etapes"] or [] if e["date"] <= jour]
        o["dessin"] = [d for d in o["dessin"] or [] if (d["depuis"] or o["vu_le"]) <= jour]
        o.update(issue="active", fin=None)
    return court


if __name__ == "__main__":
    from interface import page

    dossier = Path(sys.argv[1] if len(sys.argv) > 1 else "site")
    dossier.mkdir(parents=True, exist_ok=True)
    vrais = json.loads(gzip.decompress(Path(sys.argv[2]).read_bytes())) if sys.argv[2:] else films()
    btc = vrais[0]
    jours = btc["jours"][len(btc["jours"]) % 100 :: 100]  # une coupe tous les cent jours
    jours.append(btc["jours"][-20])  # et un jour récent, où les bots peuvent être réels
    coupes = [btc, *(tronquer(btc, j["date"]) for j in jours)]
    (dossier / "films.json.gz").write_bytes(gzip.compress(json.dumps(vrais).encode(), mtime=0))
    for nom, lot in (
        ("analyse", vrais),
        ("analyse-cas", cas_limites(btc)),
        ("analyse-futur", coupes),
    ):
        (dossier / f"{nom}.html").write_text(page(lot), encoding="utf-8")
        print(dossier / f"{nom}.html")
