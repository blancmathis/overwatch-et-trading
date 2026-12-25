"""L'étude retrouve un effet connu, ne trouve rien dans le bruit, et ne lit jamais le futur."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from etude import confluence, detecteur_provisoire, hasard, panneau, preuve
from etude import reglages as r

DATES = pd.date_range("2017-09-01", "2026-11-30")


def marche(paires=10, effet=0.0, types=1, graine=0, commun=0.03):
    """Paires liées entre elles. Un signal pousse les 10 jours suivants de `effet` par jour."""
    alea = np.random.default_rng(graine)
    n = len(DATES)
    marche_entier = alea.normal(0, commun, n)
    bougies = {}
    for i in range(paires):
        rendement = 0.8 * marche_entier + alea.normal(0, 0.02, n)
        signaux = {f"signal_{k}": alea.random(n) < 0.02 for k in range(types)}
        for age in range(1, 11):
            rendement[age:] += effet * signaux["signal_0"][:-age]
        cloture = 100 * np.exp(np.cumsum(rendement))
        ouverture = np.append(100, cloture[:-1])
        df = pd.DataFrame({"date": DATES, "open": ouverture, "close": cloture, **signaux})
        df["high"] = df[["open", "close"]].max(axis=1) * 1.005
        df["low"] = df[["open", "close"]].min(axis=1) * 0.995
        df["volume_usdt"] = 1e6 * np.exp(alea.normal(0, 0.3, n))
        df["volume"] = df["volume_usdt"] / df["close"]
        bougies["BTCUSDT" if i == 0 else f"P{i}USDT"] = df
    return bougies


def lire_signaux(df):
    morceaux = [
        pd.DataFrame({"date": df["date"][df[c]], "type": c})
        for c in df.columns
        if c.startswith("signal_")
    ]
    fixe = {"famille": "figure", "sens": 1, "force": 1.0, "statut": "confirmee", "regime": None}
    return pd.concat(morceaux).assign(**fixe)


FABRIQUE = SimpleNamespace(evenements=lire_signaux, contexte=detecteur_provisoire.contexte)


def assembler(bougies, detecteur=FABRIQUE):
    return panneau.construire(bougies, dict.fromkeys(bougies, "2018-01-01"), detecteur)


def verdicts(p):
    tests = preuve.mesurer(p, tirages=500)
    return preuve.juger(tests).set_index(["type", "regime"]), tests


def confluence_de(bougies, avec=("regression",)):
    p = assembler(bougies)
    x, familles = confluence.entrees(p)
    y = p.lignes[confluence.CIBLE].to_numpy()
    return x, familles, p.lignes, y, confluence.glissant(x, familles, p.lignes, y, avec, 1)


@pytest.fixture(scope="module")
def avec_effet():
    return marche(effet=0.008)


@pytest.fixture(scope="module")
def effet_net():
    """Effet plus fort et marché plus calme : la confluence doit le voir sans discussion."""
    return marche(effet=0.015, commun=0.015)


def test_effet_connu_retrouve(avec_effet):
    v, _ = verdicts(assembler(avec_effet))
    tous = v.loc[("signal_0", "tous")]
    assert tous.verdict == "utile"
    # 10 jours x 0,8 % contre un bruit de 10 %, moins l'effet déjà compris dans la normale.
    assert 0.15 < tous.ecart_controle < 0.35
    assert tous.ic_bas_controle > 0.10


def test_effet_contraire_est_trompeur():
    v, _ = verdicts(assembler(marche(effet=-0.008)))
    assert v.loc[("signal_0", "tous"), "verdict"] == "trompeur"


def test_sans_effet_rien_n_est_prouve():
    v, tests = verdicts(assembler(marche(types=12, graine=3)))
    assert set(v["verdict"]) <= {"neutre", "trop_peu"}
    app = tests[(tests["periode"] == "apprentissage") & (tests["regime"] == "tous")]
    assert (app["p"] < 0.05).mean() < 0.15


def test_confluence_bat_la_normale_seulement_avec_un_effet(effet_net):
    avec = confluence.evaluer(confluence_de(effet_net)[-1], "regression", tirages=500)
    sans = confluence.evaluer(confluence_de(marche(graine=5))[-1], "regression", tirages=500)
    assert avec["bat_la_normale"] and avec["auc"] > 0.55
    assert not sans["bat_la_normale"]


def test_placebo_fait_disparaitre_le_gain(effet_net):
    x, familles, lignes, y, p = confluence_de(effet_net)
    vrai = confluence.evaluer(p, "regression", tirages=200)["gain_contre_normale"]
    faux = confluence.placebo(x, familles, lignes, y, "regression", 3, processus=1)
    assert faux["gain_contre_normale"].max() < vrai / 5


def test_le_futur_ne_change_aucune_prevision():
    """Contrôle de bout en bout : prix d'après la coupe remplacés, prévisions d'avant égales."""
    coupe = pd.Timestamp("2021-05-15")
    vrai, autre = marche(4, effet=0.008), marche(4, effet=-0.02, graine=9)
    truque = {
        s: pd.concat([df[df["date"] <= coupe], autre[s][autre[s]["date"] > coupe]])
        for s, df in vrai.items()
    }
    truque = {s: df.reset_index(drop=True) for s, df in truque.items()}
    modeles = ("regression", "arbres")
    a, b = (confluence_de(d, modeles)[-1] for d in (vrai, truque))
    a, b = a[a["date"] <= coupe], b[b["date"] <= coupe]
    assert len(a) > 1500
    for colonne in ("normale", "generale", *modeles):
        np.testing.assert_array_equal(a[colonne], b[colonne])


def test_detecteur_provisoire_sans_futur():
    df = marche(paires=1, graine=2)["BTCUSDT"]
    assert len(detecteur_provisoire.evenements(df)) > 50
    panneau.verifier_sans_futur(detecteur_provisoire, df, [200, 777, 778, 1500, 2600])


def test_un_detecteur_qui_triche_est_refuse():
    def tricheur(df):
        return lire_signaux(df.assign(signal_0=df["close"].shift(-1) > df["close"]))

    df = marche(paires=1)["BTCUSDT"]
    faux = SimpleNamespace(evenements=tricheur, contexte=FABRIQUE.contexte)
    with pytest.raises(AssertionError, match="futur"):
        # La dernière bougie n'a pas de lendemain : le signal change quand on coupe.
        panneau.verifier_sans_futur(faux, df, range(300, 320))


def test_resultats_achat_le_lendemain_et_serie_morte():
    dates = pd.date_range("2020-01-01", periods=30)
    seg = pd.DataFrame({"date": dates, "open": np.arange(30) + 100.0})
    seg["close"] = seg["open"] + 0.5
    vivante = panneau.resultats(seg, 1, dates[-1])
    morte = panneau.resultats(seg, 1, dates[-1] + pd.Timedelta(days=99))
    assert vivante["rendement_5"].iloc[0] == pytest.approx(105.5 / 101 - 1)
    assert vivante["rendement_5"].iloc[-5:].isna().all()
    # Série morte : dernière clôture gardée. Dernière bougie : aucun achat possible.
    assert morte["rendement_5"].iloc[27] == pytest.approx(129.5 / 128 - 1)
    assert np.isnan(morte["rendement_5"].iloc[-1])


def test_un_trou_coupe_la_serie():
    df = pd.DataFrame({"date": pd.date_range("2022-01-01", periods=40)}).drop(range(10, 20))
    assert [len(s) for s in panneau.segments(df)] == [10, 20]


def test_intervalle_par_blocs_plus_large_quand_les_jours_se_suivent():
    alea = np.random.default_rng(1)
    jours = np.arange(2000)
    lisse = np.convolve(alea.normal(size=2019), np.ones(20) / 20, "valid")
    w = hasard.poids(2000, 1000)
    naif = lisse.std() / 2000**0.5
    assert hasard.moyenne(lisse, jours, w)["erreur"] > 3 * naif
    # Bruit pur : l'erreur par blocs retrouve l'erreur classique.
    bruit = alea.normal(size=2000)
    assert hasard.moyenne(bruit, jours, w)["erreur"] == pytest.approx(2000**-0.5, rel=0.35)


def test_explication_retombe_sur_la_probabilite(avec_effet):
    x, familles, lignes, y, _ = confluence_de(avec_effet)
    modele = confluence.modele_au(x, familles, lignes, y, "2026-10-01", tirages=5)
    for e in confluence.expliquer(modele, x.iloc[-20:], lignes.iloc[-20:]):
        assert e["normale"] + sum(e["contributions"].values()) == pytest.approx(e["proba_hausse"])
        assert e["intervalle"][0] <= e["proba_hausse"] <= e["intervalle"][1]


def test_format_des_preuves(avec_effet):
    v, _ = verdicts(assembler(avec_effet))
    bloc = preuve.au_format(v.reset_index())
    assert set(bloc["signal_0|tous"]) == {
        "horizon_jours", "n", "hausse_pct", "normale_pct", "ecart", "ic", "verdict",
    }  # fmt: skip
    assert r.HORIZON == bloc["signal_0|haussier"]["horizon_jours"]
