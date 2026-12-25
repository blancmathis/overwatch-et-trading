"""Le cerveau : une seule règle, rien du futur, des phrases qui disent ce qui est mesuré."""

import json
import random
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import analyse
from analyse import cerveau, regles
from analyse.base import REGISTRE, Donnees, Obs
from analyse.regles import POIDS, TOTAL

DONNEES = Path(__file__).parent / "donnees_analyse"
AVIS = Path(__file__).parents[1] / "etude/sorties/avis.joblib"


def lire(nom):
    return pd.read_csv(DONNEES / f"{nom}_1d.csv.gz", parse_dates=["date"])


BTC, ETH = lire("BTC"), lire("ETH")


class FauxAvis:
    """Preuves et prévisions fabriquées, datées, qui ne lisent que les bougies reçues."""

    arretes = ["2020-01-01", "2024-01-01", "2026-01-01"]

    def preuves(self, arrete, unite):
        return {"preuves": {"support|tous": {"verdict": "utile", "arrete": arrete}}}

    def jours(self, paire, bougies, btc, debut, fin):
        jours = {}
        for date, c in zip(bougies["date"], bougies["close"], strict=True):
            sens = {"proba_hausse": c % 1, "normale": 0.5, "intervalle": [0.4, 0.6]}
            force = {"pct": c % 7, "intervalle_pct": [1.0, 9.0], "annee_pct": 5.0}
            jours[date.strftime("%Y-%m-%d")] = {
                "prevision": sens | {"bat_la_normale": False},
                "mouvement": {"niveau": "calme", "ecart_type": force},
            }
        return {j: f for j, f in jours.items() if debut <= j <= fin}


def film(df, paire="ETH/USDT", debut="2025-06-01", avis=None, **options):
    btc = BTC[BTC["date"] <= df["date"].iloc[-1]]
    brut = analyse.film(df, paire, "1d", debut, reference=btc if paire[0] == "E" else None)
    return cerveau.completer(brut, avis, df, btc, **options)


@pytest.fixture(scope="module")
def eth():
    return film(ETH, debut="2023-12-25", avis=FauxAvis(), depart="2022-08-12")


def obs(type_, force, vu=0, fin=10**9, etapes=None):
    return Obs(type_, vu, vu, force, "", fin, etapes or [(vu, "confirmee")])


def test_score_a_la_main():
    d = Donnees(ETH.iloc[:30].reset_index(drop=True))
    lecture = regles.lire(
        d,
        [
            obs("support", 0.5),
            obs("resistance", 0.3),
            obs("structure_haussiere", 0.9, vu=5),
            obs("structure_baissiere", 0.6, vu=5, fin=20),
            obs("volatilite_extreme", 0.9),  # sens 0
            obs("expansion_haussiere", 0.9),  # volatilité : poids 0
            obs("double_creux", 0.9, etapes=[(0, "en_formation")]),  # jamais confirmée
        ],
    )
    j = lecture.jours
    assert j["niveau"].tolist() == pytest.approx([0.2] * 30)  # (0,5 - 0,3) / 0,8 x min(1 ; 0,8)
    assert j["structure"][[4, 5, 19, 20]].tolist() == pytest.approx([0, 0.3 / 1.5, 0.2, 0.9])
    assert j["score"][25] == pytest.approx((2 * 0.2 + 3 * 0.9) / 18, abs=1e-6)
    assert (j["figure"] == 0).all()
    assert TOTAL == 18
    for t in range(30):
        assert sum(p for p, _ in lecture.pesees[t]) == pytest.approx(j["score"][t], abs=1e-6)


def test_volatilite_et_taille():
    hausse = pd.Series(100 * np.exp(np.cumsum([0.0, *[0.05, -0.05] * 40])))
    vol = regles.volatilite(hausse)
    assert vol.iloc[-1] == pytest.approx(0.05 * 365**0.5)
    assert vol[:20].isna().all()
    m = regles.mesurer(ETH)
    assert m["part_voulue"].between(0, 1).all()
    choc = m["volatilite"] > 0.4
    assert (m["part_voulue"] * m["volatilite"])[choc].tolist() == pytest.approx([0.4] * choc.sum())


@pytest.mark.parametrize(
    "bot, score, close, voulue, tenue, attendu",
    [
        ("F", 0.25, 1, 0.6, 0, ("acheter", 0.6)),
        ("F", 0.249, 1, 0.6, 0, ("attendre", 0)),
        ("F", 0.01, 1, 0.6, 0.5, ("garder", 0.5)),
        ("F", 0.0, 1, 0.6, 0.5, ("vendre", 0)),
        ("F", 0.1, 1, 0.75, 0.5, ("acheter", 0.75)),
        ("F", 0.1, 1, 0.3, 0.5, ("alleger", 0.3)),
        ("E", 0.9, 1, 0.6, 0, ("attendre", 0)),
        ("E", -0.9, 3, 0.6, 0, ("acheter", 0.6)),
        ("E", 0.9, 1, 0.6, 0.6, ("vendre", 0)),
        ("E", 0.9, float("nan"), 0.6, 0, ("attendre", 0)),
        ("A", -0.9, 3, 0.1, 0, ("acheter", 1)),
        ("A", -0.9, 3, 0.1, 1, ("garder", 1)),
    ],
)
def test_decider(bot, score, close, voulue, tenue, attendu):
    m = {"score": score, "close": close, "moyenne_200": 2.0, "part_voulue": voulue}
    assert regles.decider(bot, m, tenue) == attendu


def test_rejouer_vend_au_stop_puis_rachete():
    jours = pd.date_range("2024-01-01", periods=6, tz="UTC")
    df = pd.DataFrame(
        {
            "open": [100.0, 100, 90, 70, 70, 70],
            "high": [100.0, 101, 90, 72, 72, 72],
            "low": [100.0, 95, 75, 70, 70, 70],
            "close": [100.0, 100, 76, 71, 71, 71],
        }
    )
    m = pd.DataFrame({"date": jours, "score": 0.5, "part_voulue": 1.0})
    r = regles.rejouer("F", m, df, jours[0])
    assert [f["action"] for f in r] == [
        "acheter",
        "garder",
        "acheter",
        "garder",
        "garder",
        "garder",
    ]
    assert r[1]["stop"] == 80 and r[2]["vendu_au_stop"] == 80 and r[3]["stop"] == 56
    apres = 1 - 0.99 * 1.0035 + 0.0099 * 80 * (1 - 0.0035)
    assert r[2]["poche"] == pytest.approx(apres)


def test_coupure_a_t(eth):
    """Le film complet lu jusqu'à t est le film que l'on aurait fait à t."""
    hasard = random.Random(14)
    dates = [j["date"] for j in eth["jours"]]
    for t in sorted({0, 1, *hasard.sample(range(len(dates)), 12)}):
        n = int(ETH["date"].searchsorted(pd.Timestamp(dates[t], tz="UTC"))) + 1
        court = film(ETH.iloc[:n], debut="2023-12-25", avis=FauxAvis(), depart="2022-08-12")
        assert court["jours"] == eth["jours"][: t + 1], dates[t]
        connues = [p for p in eth["preuves_datees"] if p["arrete"] <= dates[t]]
        assert court["preuves_datees"] == connues
        entieres = {o["id"]: o for o in eth["observations"]}
        for o in court["observations"]:
            entiere = entieres[o["id"]]
            for cle in ("force", "constat", "declencheur", "invalidation", "objectif", "nom"):
                assert o[cle] == entiere[cle], (o["id"], cle)
            assert [e for e in entiere["etapes"] if e["date"] <= dates[t]] == o["etapes"]


@pytest.mark.skipif(not AVIS.exists(), reason="étude non rejouée ici")
def test_coupure_a_t_avec_le_vrai_avis():
    from etude import avis

    a = avis.charger()
    entier = film(ETH, debut="2024-06-01", avis=a)
    for t in (3, 400, 800):
        date = entier["jours"][t]["date"]
        court = film(ETH[ETH["date"] <= date], debut="2024-06-01", avis=a)
        for x, y in zip(court["jours"], entier["jours"], strict=False):
            for cle in x:
                if cle in ("prevision", "mouvement"):
                    for k in x[cle]:
                        attendu = y[cle][k]
                        proche = attendu if attendu is None or isinstance(attendu, str) else None
                        assert x[cle][k] == (proche or pytest.approx(attendu, abs=0.0011))
                else:
                    assert x[cle] == y[cle], (x["date"], cle)


def test_un_jour_se_tient(eth):
    connues = {o["id"]: o for o in eth["observations"]}
    assert eth["schema"] == 2 and "preuves" not in eth
    json.dumps(eth, allow_nan=False)
    for j in eth["jours"]:
        lecture, etapes = j["lecture"], j["raisonnement"]
        assert [e["etape"] for e in etapes] == list(cerveau.QUESTIONS)
        assert all(e["reponse"].strip().endswith((".", "!")) for e in etapes)
        assert all(0 <= e["poids"] <= 1 for e in etapes)
        somme = sum(e["sens"] * e["poids"] for e in etapes[:8])
        assert somme == pytest.approx(lecture["score"], abs=0.001)
        assert lecture["avis"] == regles.avis(lecture["score"])
        actives = set(j["actives"])
        for cote, sens in (("pour", 1), ("contre", -1)):
            assert set(j[cote]) <= actives
            assert all(connues[i]["sens"] == sens for i in j[cote])
            for i in j[cote]:
                confirmee = [e["date"] for e in connues[i]["etapes"] if e["statut"] == "confirmee"]
                assert confirmee and confirmee[0] <= j["date"]
        assert {i for e in etapes[:8] for i in e["observations"]} == {*j["pour"], *j["contre"]}
        assert j["decision"] == j["decisions"]["F"]
        for s in j["scenarios"]:
            if s["objectif"]:
                assert s["sens"] * (s["objectif"] - s["niveau"]) > 0


def test_le_jour_du_stop_montre_la_vente(eth):
    j = next(j for j in eth["jours"] if j["date"] == "2025-10-10")
    d = j["decisions"]["F"]
    assert d["action"] == "vendre" and d["part_investie"] == 0
    assert d["raison"].startswith("Stop touché ce jour : tout aurait été vendu à 3 747.")
    assert j["decisions"]["A"]["action"] == "garder"


def test_desaccord():
    m = dict.fromkeys(POIDS, 0.0) | {"close": 1.0, "moyenne_200": 2.0, "score": -0.1}
    m |= {"tendance": -0.8, "bougie": 0.6}
    assert cerveau.desaccord(m) == "La tendance baisse, mais les bougies montent."
    assert cerveau.desaccord(m | {"close": 3.0}).startswith("La tendance récente baisse")
    assert cerveau.desaccord(m | {"bougie": 0.0}) is None


def test_sans_avis_avant_2020():
    f = film(ETH.iloc[:260], debut="2018-01-01")
    dernier = f["jours"][-1]
    assert dernier["prevision"] is None and f["preuves_datees"] == []
    assert dernier["mouvement"]["pct"] > 0 and dernier["mouvement"]["niveau"] is None
    assert "moyenne 200 jours n'existe pas encore" in f["jours"][0]["decisions"]["A"]["raison"]
    preuves = next(e for e in dernier["raisonnement"] if e["etape"] == "preuves")
    assert "à cette date" in preuves["reponse"] or "Aucun indice actif" in preuves["reponse"]


def test_chaque_famille_a_ses_mots():
    familles = {f for groupe in cerveau.ETAPES.values() for f in groupe}
    assert familles == set(POIDS) == set(cerveau.DIRES)
    assert {t.famille for t in REGISTRE.values()} == familles | {"volatilite"}
