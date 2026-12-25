"""E et F : le film décide comme la stratégie, tous les jours, et la stratégie suit regles.py."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from backtests import CAPITAL, COUT, PERIODES
from freqtrade.enums import RunMode
from lecture_graphique import PrudentE, TraderF
from tendance_figures import TendanceA

from analyse import regles

RACINE = Path(__file__).parents[1]
PAIRES = {"BTC/USDT": "BTC", "ETH/USDT": "ETH"}
BOUGIES = {
    p: pd.read_csv(RACINE / f"tests/donnees_analyse/{n}_1d.csv.gz", parse_dates=["date"])
    for p, n in PAIRES.items()
}
MESURES = {
    p: regles.mesurer(df, None if p == "BTC/USDT" else BOUGIES["BTC/USDT"])
    for p, df in BOUGIES.items()
}


def poche(ordres, df, jours):
    """La valeur d'une poche de 1 000 USDT, refaite avec les seuls ordres de Freqtrade."""
    valeur = pd.Series(CAPITAL / 2, index=jours)
    clotures = df.set_index("date")["close"][jours]
    for o in ordres.itertuples():
        s, montant = (1 if o.action == "acheter" else -1), o.prix * o.quantite
        depuis = jours >= o.date
        valeur[depuis] += s * o.quantite * clotures[depuis] - s * montant - COUT * montant
    return valeur


@pytest.mark.parametrize("paire", PAIRES)
@pytest.mark.parametrize("periode", PERIODES)
@pytest.mark.parametrize("bot", regles.BOTS)
def test_le_film_decide_comme_freqtrade(bot, periode, paire):
    """Chaque jour : même action, au même prix, et la même poche. Les ordres viennent du CSV."""
    debut, fin = (pd.Timestamp(x, tz="UTC") for x in PERIODES[periode])
    ordres = pd.read_csv(RACINE / f"resultats_nuit/ordres_{bot}_{periode}.csv")
    ordres = ordres[ordres["paire"] == paire].assign(
        date=lambda x: pd.to_datetime(x["date"], utc=True)
    )
    df = BOUGIES[paire]
    rejeu = regles.rejouer(bot, MESURES[paire], df, debut)
    # Le dernier jour, Freqtrade vend tout pour finir le test ; le film continue.
    rejeu = [r for r in rejeu if r["date"] < fin]
    ouverture = df.set_index("date")["open"]
    attendus = []
    for hier, r in zip([None, *rejeu], rejeu, strict=False):
        if hier and hier["action"] not in ("garder", "attendre"):
            attendus.append((r["date"], hier["action"], ouverture[r["date"]]))
        if r["vendu_au_stop"]:
            attendus.append((r["date"], "vendre", r["vendu_au_stop"]))
    obtenus = ordres[ordres["date"] < fin]
    assert [(d, a) for d, a, _ in attendus] == list(
        zip(obtenus["date"], obtenus["action"], strict=True)
    )
    assert [p for *_, p in attendus] == pytest.approx(obtenus["prix"].tolist(), rel=1e-4)
    assert len(attendus) > 20
    if bot != "A":
        jours = pd.DatetimeIndex([r["date"] for r in rejeu])
        refaite = poche(obtenus, df, jours)
        assert [r["poche"] * CAPITAL / 2 for r in rejeu] == pytest.approx(
            refaite.tolist(), rel=0.003
        )


class FauxDP:
    def __init__(self, tables):
        self.tables = tables

    def get_pair_dataframe(self, pair, timeframe):
        return self.tables[pair].copy()

    def get_analyzed_dataframe(self, pair, timeframe):
        return self.tables[pair], None


def strategie(classe, tables, mode=RunMode.BACKTEST):
    s = classe({"stake_currency": "USDT", "dry_run_wallet": 2000})
    s.config["runmode"], s.dp = mode, FauxDP(tables)
    return s


@pytest.mark.parametrize("classe", [PrudentE, TraderF])
@pytest.mark.parametrize("paire", PAIRES)
def test_les_signaux_suivent_les_regles(classe, paire):
    s = strategie(classe, BOUGIES)
    df = s.populate_indicators(BOUGIES[paire].copy(), {"pair": paire})
    df = s.populate_exit_trend(s.populate_entry_trend(df, {}), {})
    achats = [
        regles.decider(s.bot, m, 0)[0] == "acheter" for m in MESURES[paire].to_dict("records")
    ]
    ventes = [
        regles.decider(s.bot, m, 0.5)[0] == "vendre" for m in MESURES[paire].to_dict("records")
    ]
    assert (df["enter_long"] == 1).tolist() == achats
    assert (df["exit_long"] == 1).tolist() == ventes
    for cote in ("enter", "exit"):
        textes = df.loc[df[f"{cote}_long"] == 1, f"{cote}_tag"]
        assert textes.str.len().between(20, 200).all()
        assert df.loc[df[f"{cote}_long"] != 1, f"{cote}_tag"].isna().all()


def test_historique_trop_court_en_direct_ne_decide_rien():
    courtes = {p: df.tail(1000).reset_index(drop=True) for p, df in BOUGIES.items()}
    for classe in (PrudentE, TraderF):
        s = strategie(classe, courtes, RunMode.DRY_RUN)
        df = s.populate_indicators(courtes["ETH/USDT"].copy(), {"pair": "ETH/USDT"})
        df = s.populate_exit_trend(s.populate_entry_trend(df, {}), {})
        assert "enter_long" not in df or not (df["enter_long"] == 1).any()
        assert "exit_long" not in df or not (df["exit_long"] == 1).any()
        plein = strategie(classe, BOUGIES, RunMode.DRY_RUN)
        df = plein.populate_indicators(BOUGIES["ETH/USDT"].copy(), {"pair": "ETH/USDT"})
        assert df["score"].notna().all()


def ordre(cote, quantite, prix):
    return SimpleNamespace(ft_order_side=cote, safe_filled=quantite, safe_price=prix)


def test_taille_et_reequilibrage(monkeypatch):
    jour = pd.Timestamp("2026-01-10", tz="UTC")
    table = pd.DataFrame(
        {
            "date": [jour - pd.Timedelta(days=1), jour],
            "close": [100.0, 1.0],
            "score": [0.1, -1.0],
            "volatilite": [0.8, 9.0],
            "part_voulue": [0.4, 0.01],
        }
    )
    s = strategie(TraderF, {"ETH/USDT": table})
    achat = SimpleNamespace(
        pair="ETH/USDT",
        entry_side="buy",
        fee_open=COUT,
        fee_close=COUT,
        amount=8.0,
        stake_amount=640.0,
        has_open_orders=False,
        orders=[ordre("buy", 8.0, 80.0)],
    )
    trades = []
    monkeypatch.setattr(
        "lecture_graphique.Trade.get_trades_proxy", lambda pair: [t for t in trades]
    )
    plein = s.custom_stake_amount("ETH/USDT", jour, 100.0, 990, 10, 2000)
    assert plein == pytest.approx(0.4 * 0.99 * 1000)  # la bougie du jour même n'est pas lue
    trades.append(achat)
    liquide = 1000 - 640 * 1.0035
    montant, raison = s.adjust_trade_position(achat, jour, 100.0)
    vendu = 800 - 0.4 * 0.99 * (liquide + 800)
    assert montant == pytest.approx(-vendu * 640 / 800)
    assert raison == "Allègement : volatilité 80 % par an, part 40 % au lieu de 70 %"
    # L'ordre exécuté, la boucle suivante ne redemande rien.
    vendues = -montant * achat.amount / achat.stake_amount
    assert vendues * 100 == pytest.approx(vendu)
    achat.amount, achat.stake_amount = 8 - vendues, (8 - vendues) * 80
    achat.orders.append(ordre("sell", vendues, 100.0))
    assert s.adjust_trade_position(achat, jour, 100.0) is None
    achat.amount, achat.stake_amount, achat.orders = 8.0, 640.0, achat.orders[:1]
    achat.has_open_orders = True
    assert s.adjust_trade_position(achat, jour, 100.0) is None
    achat.has_open_orders = False
    achat.amount, achat.stake_amount = 5.0, 400.0
    achat.orders = [ordre("buy", 5.0, 80.0)]
    assert s.adjust_trade_position(achat, jour, 100.0) is None  # écart sous 0,20


def test_configuration_des_poches():
    config = json.loads((RACINE / "user_data/config_poches.json").read_text())
    assert set(config) == {"bot_name", "tradable_balance_ratio"}
    assert config["tradable_balance_ratio"] == 1
    for classe in (PrudentE, TraderF):
        assert classe.stoploss == TendanceA.stoploss == -0.20
        assert classe.can_short is False and classe.timeframe == "1d"
        assert classe.position_adjustment_enable and classe.process_only_new_candles
        # Au-delà de 4 999, Freqtrade refuse. En dessous, il manquerait des bougies.
        jours = (pd.Timestamp("2027-12-31") - pd.Timestamp("2017-08-17")).days
        assert jours < classe.startup_candle_count < 4999
    assert regles.COUT == COUT and np.isclose(regles.TOTAL, 18)
