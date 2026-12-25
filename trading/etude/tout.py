"""Rejoue toute l'étude : données, preuves, confluence, force, avis, placebos, images.

Usage : uv run python -m etude.tout [--detecteur MODULE] [--telecharger]
MODULE doit offrir evenements(df) et contexte(df), comme le moteur de analyse/.
"""

import argparse
import json
import threading
import time

import numpy as np
import pandas as pd
import psutil

from etude import avis, confluence, force, images, panneau, preuve, telecharger
from etude import reglages as r

MOTEUR = "analyse"
COUPE = "2024-05-15"  # date du contrôle de bout en bout sans futur
SANS = {"sans BTC ni ETH": ("BTCUSDT", "ETHUSDT"), "sans les imposées": r.IMPOSEES}


def ecrire_json(chemin, contenu) -> None:
    def simple(o):
        return o.tolist() if isinstance(o, np.ndarray | np.generic) else str(o)

    texte = json.dumps(contenu, indent=1, ensure_ascii=False, default=simple, allow_nan=False)
    chemin.write_text(texte + "\n")


class Memoire(threading.Thread):
    """Relève chaque seconde la mémoire du programme et de ses enfants."""

    def __init__(self):
        super().__init__(daemon=True)
        self.maximum = 0

    def run(self):
        moi = psutil.Process()
        while True:
            total = 0
            for p in (moi, *moi.children(recursive=True)):
                try:
                    total += p.memory_info().rss
                except psutil.Error:
                    pass
            self.maximum = max(self.maximum, total)
            time.sleep(1)


def controler_detecteur(nom: str, bougies: dict, unite: str) -> None:
    """Coupe trois vraies séries à plusieurs dates : le passé ne doit pas changer."""
    module = panneau.charger_detecteur(nom)
    alea = np.random.default_rng(r.GRAINE)
    for paire in ("BTCUSDT", "LUNAUSDT", "DOGEUSDT"):
        seg = panneau.segments(bougies[paire])[0]
        seg = seg.iloc[-3000:].reset_index(drop=True)
        coupes = alea.integers(100, len(seg), 12)
        panneau.verifier_sans_futur(module, seg, sorted(coupes), bougies["BTCUSDT"])


def controler_previsions(bougies, entrees, detecteur, previsions, previsions_force) -> int:
    """Refait tout sans les bougies d'après la coupe : les prévisions d'avant sont les mêmes."""
    coupe = pd.Timestamp(COUPE)
    courtes = {s: df[df["date"] <= coupe] for s, df in bougies.items()}
    p = panneau.construire({s: d for s, d in courtes.items() if len(d)}, entrees, detecteur)
    x, familles = confluence.entrees(p)
    y = p.lignes[confluence.CIBLE].to_numpy()
    f = force.entrees(p.lignes)
    refaites = (
        confluence.glissant(x, familles, p.lignes, y),
        force.glissant(f, p.lignes, force.extras(p.lignes, f, x)),
    )
    compares = 0
    for vraie, refaite in zip((previsions, previsions_force), refaites, strict=True):
        a = vraie[vraie["date"] <= coupe].sort_values(["paire", "date"])
        b = refaite.sort_values(["paire", "date"])
        if not a[["paire", "date"]].to_numpy().tolist() == b[["paire", "date"]].to_numpy().tolist():
            raise AssertionError("les lignes prévues dépendent du futur")
        # Le résultat réel et le trajet appartiennent au futur : ils ne se comparent pas.
        prevues = [
            c
            for c in b.select_dtypes("number")
            if c not in ("ligne", "reel", "trajet") and not c.endswith(":reel")
        ]
        np.testing.assert_allclose(
            b[prevues].to_numpy(float), a[prevues].to_numpy(float), rtol=1e-7, atol=1e-9
        )
        compares += len(a) * len(prevues)
    return compares


def etudier_preuves(panneaux: dict, avec_placebo: bool = True) -> tuple[pd.DataFrame, dict]:
    tests = pd.concat([preuve.mesurer(p) for p in panneaux.values()], ignore_index=True)
    verdicts = preuve.juger(tests)
    resume = {
        "tests_corriges": int(
            (
                (tests["periode"] == "apprentissage")
                & (tests["n"] >= r.N_MIN[0])
                & (tests["mois"] >= r.MOIS_MIN[0])
            ).sum()
        ),
        "verdicts": {
            u: g["verdict"].value_counts().to_dict() for u, g in verdicts.groupby("unite")
        },
        "candidats": int(verdicts["candidat"].sum()),
        "sensibilite": {},
        "placebo": {},
    }
    for nom, retirees in SANS.items():
        autre = preuve.juger(
            pd.concat([preuve.mesurer(p, sans=retirees) for p in panneaux.values()])
        )
        confirmes = autre[autre["verdict"].isin(["utile", "trompeur"])]
        resume["sensibilite"][nom] = {
            "candidats": int(autre["candidat"].sum()),
            "prouves": [f"{v.unite}|{v.type}|{v.regime}" for v in confirmes.itertuples()],
        }
    if avec_placebo:
        for u, p in panneaux.items():
            faux = preuve.placebo(p)
            resume["placebo"][u] = {
                "repetitions": len(faux),
                "part_p_sous_5pct": faux["part_p_sous_5pct"].mean(),
                "candidats_moyens": faux["candidats"].mean(),
                "confirmes_moyens": faux["confirmes"].mean(),
                "part_avec_un_confirme": (faux["confirmes"] > 0).mean(),
            }
    tests.to_csv(r.SORTIES / "tests.csv", index=False)
    verdicts.to_csv(r.SORTIES / "verdicts.csv", index=False)
    return verdicts, resume


def etudier_confluence(p: panneau.Panneau, x, familles, y) -> tuple[dict, dict, pd.DataFrame]:
    previsions = confluence.glissant(x, familles, p.lignes, y)
    previsions.to_parquet(r.SORTIES / "previsions.parquet")
    modeles = {"regression": r.PLACEBO_REGRESSION, "arbres": r.PLACEBO_ARBRES}
    placebos = {m: confluence.placebo(x, familles, p.lignes, y, m, n) for m, n in modeles.items()}
    sans_btc_eth = previsions[~previsions["paire"].isin(SANS["sans BTC ni ETH"])]
    annees = range(int(r.PREMIER_TEST[:4]), previsions["date"].dt.year.max() + 1)
    resume = {}
    for m in modeles:
        bilan = confluence.evaluer(previsions, m)
        faux = placebos[m]["gain_contre_normale"]
        resume[m] = {
            "controle": bilan,
            "sans_btc_eth": confluence.evaluer(sans_btc_eth, m),
            "par_annee": {
                a: {k: v for k, v in annee.items() if "calibration" not in k}
                for a in annees
                for annee in [confluence.evaluer(previsions, m, (f"{a}-01-01", f"{a}-12-31"))]
            },
            "placebo": {
                "repetitions": len(faux),
                "gain_moyen": faux.mean(),
                "gain_max": faux.max(),
                "auc_moyenne": placebos[m]["auc"].mean(),
                "part_au_moins_aussi_bonne": (1 + (faux >= bilan["gain_contre_normale"]).sum())
                / (1 + len(faux)),
            },
        }
    return resume, placebos, previsions


def etudier_force(p: panneau.Panneau, f: pd.DataFrame, x) -> tuple[dict, pd.DataFrame]:
    previsions = force.glissant(f, p.lignes, force.extras(p.lignes, f, x))
    previsions.to_parquet(r.SORTIES / "previsions_force.parquet")
    deux = previsions["paire"].isin(SANS["sans BTC ni ETH"])
    annees = range(int(r.PREMIER_TEST[:4]), previsions["date"].dt.year.max() + 1)
    resume = {}
    for cible in force.CIBLES:
        resume[cible] = {
            "controle": force.evaluer(previsions, cible),
            "ewma": force.evaluer(previsions, cible, "ewma", references=("habitude",)),
            "btc_et_eth": force.evaluer(previsions[deux], cible),
            "sans_btc_eth": force.evaluer(previsions[~deux], cible),
            "elargi_contre_har": force.evaluer(previsions, cible, "elargi", references=("har",)),
            "par_annee": {
                a: force.evaluer(previsions, cible, periode=(f"{a}-01-01", f"{a}-12-31"))
                for a in annees
            },
        }
    faux = force.placebo(f, p.lignes)["gain_contre_habitude"]
    vrai = resume[r.CIBLE_FORCE]["controle"]["gain"]["habitude"]
    resume["placebo"] = {
        "repetitions": len(faux),
        "gain_moyen": faux.mean(),
        "gain_max": faux.max(),
        "part_au_moins_aussi_bonne": (1 + (faux >= vrai).sum()) / (1 + len(faux)),
    }
    return resume, previsions


def principal(detecteur: str, retelecharger: bool) -> None:
    depart = time.monotonic()
    memoire = Memoire()
    memoire.start()
    durees = {}

    def etape(nom):
        durees[nom] = round(time.monotonic() - depart - sum(durees.values()), 1)
        print(f"{nom} : {durees[nom]} s", flush=True)

    r.SORTIES.mkdir(exist_ok=True)
    if retelecharger or not (r.DONNEES / "controle.json").exists():
        telecharger.principal()
        etape("données")
    panneaux = {}
    for unite in r.UNITES:
        bougies, entrees = panneau.charger_bougies(unite)
        controler_detecteur(detecteur, bougies, unite)
        etape(f"contrôle sans futur {unite}")
        panneaux[unite] = panneau.construire(bougies, entrees, detecteur, unite)
        etape(f"panneau {unite}")
    verdicts, resume_preuves = etudier_preuves(panneaux)
    etape("preuves et placebo")
    jour = panneaux["1d"]
    trimestres = [str(a.date()) for a, _ in confluence.trimestres(jour.lignes)]
    lendemain = jour.lignes["date"].max() + pd.Timedelta(days=1)
    arretes = dict.fromkeys([*trimestres, str(lendemain.date())])  # parfois le même jour
    datees = preuve.dater(list(panneaux.values()), list(arretes))
    etape("preuves datées")
    x, familles = confluence.entrees(jour)
    y = jour.lignes[confluence.CIBLE].to_numpy()
    resume_confluence, placebos, previsions = etudier_confluence(jour, x, familles, y)
    etape("confluence et placebo")
    f = force.entrees(jour.lignes)
    resume_force, previsions_force = etudier_force(jour, f, x)
    etape("force et placebo")
    contenu = avis.apprendre(x, familles, jour.lignes, y, previsions, f, previsions_force, datees)
    avis.enregistrer(contenu)
    etape("avis par trimestre")
    bougies, entrees = panneau.charger_bougies("1d")
    compares = controler_previsions(bougies, entrees, detecteur, previsions, previsions_force)
    etape("contrôle sans futur des prévisions")
    for unite, nom in (("1d", "preuves.json"), ("4h", "preuves_4h.json")):
        ecrire_json(r.DOSSIER / nom, preuve.au_format(verdicts[verdicts["unite"] == unite]))
    bilans = {m: b["controle"] for m, b in resume_confluence.items()}
    images.univers(panneaux["1d"].lignes, entrees)
    for unite in r.UNITES:
        images.preuves(verdicts, unite)
    images.gains(bilans, placebos)
    images.calibration(bilans)
    images.force(resume_force)
    etape("images")
    comptees = {u: int(p.lignes["comptee"].sum()) for u, p in panneaux.items()}
    ecrire_json(
        r.DOSSIER / "resultats.json",
        {
            "detecteur": detecteur,
            "paires": len(entrees),
            "bougies_comptees": comptees,
            "evenements": {u: int(p.evenements["comptee"].sum()) for u, p in panneaux.items()},
            "preuves": resume_preuves,
            "confluence": resume_confluence,
            "force": resume_force,
            "avis": avis.bilan(contenu),
            "controle_sans_futur": {"coupe": COUPE, "valeurs_identiques": compares},
            "durees_s": durees,
            "memoire_max_go": round(memoire.maximum / 1e9, 1),
        },
    )
    print(f"total : {time.monotonic() - depart:.0f} s")


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--detecteur", default=MOTEUR)
    options.add_argument("--telecharger", action="store_true")
    choix = options.parse_args()
    principal(choix.detecteur, choix.telecharger)
