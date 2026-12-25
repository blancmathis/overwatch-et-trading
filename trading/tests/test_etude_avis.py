"""Le vrai moteur devant l'étude, la force du mouvement et le rejeu du passé, sans futur."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_etude import DATES

import analyse
from etude import avis, confluence, force, panneau, preuve
from etude import reglages as r

DONNEES = Path(__file__).parent / "donnees_analyse"
COUPE = pd.Timestamp("2021-05-15")


def agite(paires=4, graine=0, memoire=0.97):
    """Agitation qui dure (memoire > 0) ou tirée au sort chaque jour : prévisible ou non."""
    alea = np.random.default_rng(graine)
    n = len(DATES)
    choc = alea.normal(0, 0.8 * (1 - memoire**2) ** 0.5, n)
    niveau = np.zeros(n)
    for t in range(1, n):
        niveau[t] = memoire * niveau[t - 1] + choc[t]
    bougies = {}
    for i in range(paires):
        rendement = alea.normal(0, 0.03, n) * np.exp(niveau)
        cloture = 100 * np.exp(np.cumsum(rendement))
        df = pd.DataFrame({"date": DATES, "open": np.append(100, cloture[:-1]), "close": cloture})
        meche = np.exp(np.abs(alea.normal(0, 0.01, (2, n))) * np.exp(niveau))
        df["high"] = df[["open", "close"]].max(axis=1) * meche[0]
        df["low"] = df[["open", "close"]].min(axis=1) / meche[1]
        df["volume"] = 1e4 * np.exp(alea.normal(0, 0.3, n))
        df["volume_usdt"] = df["volume"] * df["close"]
        bougies["BTCUSDT" if i == 0 else f"P{i}USDT"] = df
    return bougies


def etudier(bougies):
    """La chaîne entière avec le vrai moteur, comme etude.tout."""
    p = panneau.construire(bougies, dict.fromkeys(bougies, "2018-01-01"), analyse)
    x, familles = confluence.entrees(p)
    y = p.lignes[confluence.CIBLE].to_numpy()
    f = force.entrees(p.lignes)
    sens = confluence.glissant(x, familles, p.lignes, y, processus=1)
    mouvement = force.glissant(f, p.lignes, force.extras(p.lignes, f, x), processus=1)
    return p, x, familles, y, f, sens, mouvement


@pytest.fixture(scope="module")
def vraie():
    return agite()


@pytest.fixture(scope="module")
def etude(vraie):
    return etudier(vraie)


@pytest.fixture(scope="module")
def lecteur(etude):
    p, x, familles, y, f, sens, mouvement = etude
    preuves = preuve.dater([p], ["2021-01-01", "2024-01-01", "2026-12-01"], 200, processus=1)
    return avis.Avis(avis.apprendre(x, familles, p.lignes, y, sens, f, mouvement, preuves))


def lire(nom):
    return pd.read_csv(DONNEES / f"{nom}.csv.gz", parse_dates=["date"])


def test_vrai_moteur_sans_futur_avec_le_btc():
    eth, btc = (
        lire(n).assign(date=lambda d: d["date"].dt.tz_localize(None)) for n in ("ETH_1d", "BTC_1d")
    )
    panneau.verifier_sans_futur(analyse, eth, [150, 700, 701, 1500, len(eth) - 1], btc)
    familles = set(panneau.lire_evenements(analyse, eth, btc)["famille"])
    assert "relatif" in familles and "figure" in familles


def test_seuls_les_evenements_confirmes_comptent(vraie):
    p = panneau.construire(vraie, dict.fromkeys(vraie, "2018-01-01"), analyse)
    assert set(p.evenements["statut"]) == {"confirmee"}
    assert "relatif" in set(p.evenements["famille"])


def test_le_futur_ne_change_aucune_prevision_du_vrai_moteur(vraie, etude):
    """Prix d'après la coupe remplacés : sens, force et rang d'avant restent les mêmes."""
    autre = agite(graine=9, memoire=0.5)
    truque = {
        s: pd.concat(
            [df[df["date"] <= COUPE], autre[s][autre[s]["date"] > COUPE]], ignore_index=True
        )
        for s, df in vraie.items()
    }
    for a, b in zip(etude[-2:], etudier(truque)[-2:], strict=True):
        a, b = a[a["date"] <= COUPE], b[b["date"] <= COUPE]
        assert len(a) == len(b) > 1500
        colonnes = [
            c
            for c in a.select_dtypes("number")
            if c not in ("reel", "trajet") and not c.endswith(":reel")
        ]
        np.testing.assert_allclose(a[colonnes], b[colonnes], rtol=1e-7, atol=1e-9)


def test_cible_de_la_force():
    dates = pd.date_range("2020-01-01", periods=60)
    alea = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(alea.normal(0, 0.03, 60)))
    seg = pd.DataFrame({"date": dates, "close": c, "high": c * 1.01, "low": c * 0.98})
    vivante = force._serie(seg, dates[-1])
    t, suite = 30, slice(31, 41)
    attendu = np.sqrt((np.diff(np.log(c))[30:40] ** 2).sum())
    assert np.exp(vivante["cible_ecart_type"][t]) == pytest.approx(attendu)
    etendue = np.log((c[suite] * 1.01).max() / (c[suite] * 0.98).min())
    assert np.exp(vivante["cible_etendue"][t]) == pytest.approx(etendue)
    assert vivante["cible_ecart_type"].iloc[-10:].isna().all()
    morte = force._serie(seg, dates[-1] + pd.Timedelta(days=99))
    assert morte["cible_ecart_type"].iloc[-6:-5].notna().all()
    assert morte["cible_ecart_type"].iloc[-5:].isna().all()


def test_force_prevue_quand_l_agitation_dure(etude):
    bilan = force.evaluer(etude[-1], tirages=500)
    assert bilan["bat_les_references"], bilan["gain_ic"]
    assert 0.75 < bilan["couverture"] < 0.85
    rangs = [bilan["par_rang"][n]["fois_l_habitude"] for n in force.NOMS_RANG]
    assert rangs == sorted(rangs) and rangs[2] > 1.3 * rangs[0]


def test_force_imprevisible_ou_melangee_ne_gagne_rien(etude):
    bougies = agite(graine=5, memoire=0.0)
    p = panneau.construire(bougies, dict.fromkeys(bougies, "2018-01-01"), analyse)
    f = force.entrees(p.lignes)
    sans = force.evaluer(force.glissant(f, p.lignes, processus=1), tirages=500)
    assert sans["gain_ic"]["habitude"][0] <= 0
    vrai = force.evaluer(etude[-1], tirages=200)["gain"]["habitude"]
    faux = force.placebo(etude[4], etude[0].lignes, 3, processus=1)
    assert faux["gain_contre_habitude"].max() < vrai / 5


def test_preuves_datees_finissent_sur_l_etude_principale(etude):
    assert preuve.periodes_au("2026-12-01") == preuve.PERIODES
    p = etude[0]
    datees = preuve.dater([p], ["2026-12-01"], 200, processus=1).drop(columns="arrete")
    pd.testing.assert_frame_equal(datees, preuve.juger(preuve.mesurer(p, tirages=200)))


def test_preuves_datees_sans_futur(vraie, etude):
    """Retirer les bougies d'après l'arrêté ne change pas les preuves de cette date."""
    coupees = {s: df[df["date"] < "2023-01-01"] for s, df in vraie.items()}
    p = panneau.construire(coupees, dict.fromkeys(coupees, "2018-01-01"), analyse)
    a, b = (preuve.dater([q], ["2023-01-01"], 200, processus=1) for q in (etude[0], p))
    pd.testing.assert_frame_equal(a, b)


def test_avis_egal_aux_previsions_glissantes(vraie, etude, lecteur):
    fiches = lecteur.jours("P1/USDT", vraie["P1USDT"], vraie["BTCUSDT"])
    sens, mouvement = (d[d["paire"] == "P1USDT"].set_index("date") for d in etude[-2:])
    assert len(fiches) == len(sens)
    for jour in ("2020-01-01", "2022-05-15", "2026-11-30"):
        fiche = fiches[jour]
        assert fiche["prevision"]["proba_hausse"] == pytest.approx(sens.loc[jour, "regression"])
        assert fiche["prevision"]["normale"] == pytest.approx(sens.loc[jour, "normale"])
        m = fiche["mouvement"]
        source = m["ecart_type"]["source"]
        attendu = 100 * np.exp(mouvement.loc[jour, f"ecart_type:{source}"])
        assert m["ecart_type"]["pct"] == pytest.approx(attendu)
        assert m["rang"] == pytest.approx(mouvement.loc[jour, f"{source}:rang"])
        bas, haut = m["ecart_type"]["intervalle_pct"]
        assert bas < m["ecart_type"]["pct"] < haut


def test_avis_d_un_jour_egal_au_rejeu(vraie, lecteur):
    """Une fiche demandée ce jour-là égale celle du rejeu complet : rien ne vient d'après."""
    args = vraie["P2USDT"], vraie["BTCUSDT"]
    fiches = lecteur.jours("P2/USDT", *args)
    for jour in ("2020-02-29", "2021-01-01", "2023-08-17", "2026-10-01"):
        seule = lecteur.jour("P2/USDT", jour, *args)
        a, b = (pd.json_normalize(f).iloc[0].to_dict() for f in (seule, fiches[jour]))
        assert a.keys() == b.keys()
        for cle, v in a.items():
            assert b[cle] == (pytest.approx(v) if isinstance(v, float | list) else v), cle


def test_avis_accepte_freqtrade_et_dit_ses_limites(vraie, lecteur):
    btc = vraie["BTCUSDT"].drop(columns="volume_usdt")
    btc["date"] = btc["date"].dt.tz_localize("UTC")
    fiche = lecteur.jour("BTC/USDT", "2026-11-30", btc, btc)
    assert set(fiche) == {"date", "paire", "regime", "modele", "prevision", "mouvement"}
    assert isinstance(fiche["prevision"]["bat_la_normale"], bool)
    assert not fiche["modele"]["perime"]
    # Avant le premier modèle : aucune fiche, aucune preuve.
    assert lecteur.jour("BTC/USDT", "2019-06-01", btc, btc) is None
    assert lecteur.preuves("2019-12-31") is None
    assert lecteur.preuves("2023-06-01")["arrete"] == "2021-01-01"


def test_rien_n_est_juge_avant_un_an_de_previsions():
    assert avis._periode_jugee("2020-10-01") is None
    debut, fin = avis._periode_jugee("2021-04-01")
    assert debut == "2020-01-01" and fin == "2021-03-21"
    # À la fin des données : les deux contrôles du protocole, résultats connus seulement.
    assert avis._periode_jugee("2026-12-01") == ("2022-08-12", "2026-11-20")
    assert r.CONTROLE[0] == "2022-08-12"
