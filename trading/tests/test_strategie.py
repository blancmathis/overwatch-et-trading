import json
from pathlib import Path

import backtests
import detection as det
import pandas as pd
import pytest
from tendance_figures import BougiesC, FiguresD, RegimeB, TendanceA

SIGNAUX = (
    det.BOUGIES_HAUSSIERES
    + det.BOUGIES_BAISSIERES
    + det.FIGURES_HAUSSIERES
    + det.FIGURES_BAISSIERES
)


def signaux(classe, **valeurs):
    """Applique les règles d'entrée et de sortie à une seule bougie fabriquée."""
    ligne = dict.fromkeys(SIGNAUX, 0) | {
        "close": 110.0,
        "moyenne_200": 100.0,
        "volume": 1.0,
        "regime": det.HAUSSIER,
        "doji": 0,
    }
    strategie = classe({"stake_currency": "USDT"})
    df = pd.DataFrame([ligne | valeurs])
    df = strategie.populate_exit_trend(strategie.populate_entry_trend(df, {}), {})
    return df.reindex(columns=["enter_long", "enter_tag", "exit_long", "exit_tag"]).iloc[0]


def test_a_suit_la_moyenne():
    assert signaux(TendanceA).enter_tag == "Tendance : cours au-dessus de la moyenne 200 j"
    bas = signaux(TendanceA, close=90.0)
    assert pd.isna(bas.enter_long) and bas.exit_tag == "Tendance : cours sous la moyenne 200 j"


@pytest.mark.parametrize("classe", [RegimeB, BougiesC, FiguresD])
def test_regime_baissier_sort_et_n_entre_pas(classe):
    s = signaux(classe, regime=det.BAISSIER, marteau=1, double_creux=1, cassure_haute=1)
    assert pd.isna(s.enter_long) and s.exit_long == 1 and "régime baissier" in s.exit_tag


def test_regime_stagnant_seule_la_cassure_entre():
    tout = {"regime": det.STAGNANT, "marteau": 1, "double_creux": 1}
    for classe in (RegimeB, BougiesC, FiguresD):
        assert pd.isna(signaux(classe, **tout).enter_long)
    s = signaux(FiguresD, regime=det.STAGNANT, cassure_haute=1)
    assert s.enter_tag == (
        "Tendance : cours au-dessus de la moyenne 200 j + régime stagnant"
        " + cassure de range par le haut"
    )


def test_c_demande_une_bougie_et_refuse_le_doji():
    assert pd.isna(signaux(BougiesC).enter_long)
    assert signaux(BougiesC, marteau=1).enter_long == 1
    assert pd.isna(signaux(BougiesC, marteau=1, doji=1).enter_long)
    assert signaux(BougiesC, etoile_soir=1).exit_tag == "alerte étoile du soir"


def test_d_ajoute_les_figures():
    assert pd.isna(signaux(BougiesC, double_creux=1).enter_long)
    assert signaux(FiguresD, double_creux=1).enter_long == 1
    assert signaux(FiguresD, double_sommet=1).exit_tag == "alerte double sommet"


def test_config_en_simulation_sans_cle():
    config = json.loads(Path("user_data/config.json").read_text())
    assert config["dry_run"] is True and config["trading_mode"] == "spot"
    assert not {"key", "secret", "password"} & set(config["exchange"])
    assert config["fee"] == backtests.COUT and config["dry_run_wallet"] == backtests.CAPITAL


def test_valeur_quotidienne_et_perte_maximale():
    jours = pd.date_range("2024-01-01", periods=4, tz="UTC")
    clotures = pd.DataFrame({"BTC/USDT": [100.0, 50.0, 120.0, 130.0]}, index=jours)
    trades = pd.DataFrame(
        [("BTC/USDT", 10.0, 100.0, 120.0, jours[0], jours[3])],
        columns=["pair", "amount", "open_rate", "close_rate", "open_date", "close_date"],
    )
    valeur = backtests.valeur_quotidienne(trades, clotures)
    assert valeur.tolist() == pytest.approx([1996.5, 1496.5, 2196.5, 2192.3])
    assert backtests.perte_maximale(valeur) == pytest.approx(1 - 1496.5 / 2000)
