"""Bases de simulation fabriquées, au vrai schéma Freqtrade, et cours inventés pour les tests."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from backtests import COUT

MAINTENANT = datetime(2026, 12, 25, 1, 30, tzinfo=UTC)
ENTREE = "Tendance : cours au-dessus de la moyenne 200 j"
SORTIE = "Tendance : cours sous la moyenne 200 j"


def trade(paire, entree, prix, quantite, sortie=None, prix_sortie=None, raison=None):
    """Une ligne de la table trades, avec le calcul de gain net de Freqtrade."""
    achat = quantite * prix * (1 + COUT)
    vente = quantite * prix_sortie * (1 - COUT) if sortie else None
    return {
        "exchange": "binance", "pair": paire, "is_open": sortie is None,
        "fee_open": COUT, "fee_close": COUT, "open_rate": prix, "close_rate": prix_sortie,
        "open_trade_value": achat, "stake_amount": quantite * prix, "amount": quantite,
        "open_date": f"{entree} 00:00:12.500000",
        "close_date": f"{sortie} 00:00:07.000000" if sortie else None,
        "close_profit_abs": vente - achat if sortie else None,
        "close_profit": vente / achat - 1 if sortie else None,
        "stop_loss": prix * 0.8, "enter_tag": ENTREE, "exit_reason": raison,
        "is_stop_loss_trailing": False, "is_short": False, "interest_rate": 0, "record_version": 2,
    }  # fmt: skip


OUVERTE = trade("BTC/USDT", "2026-12-20", 40000, 0.02)
GAGNANT = trade("BTC/USDT", "2026-11-01", 40000, 0.02, "2026-11-21", 46000, SORTIE)
PERDANT = trade("ETH/USDT", "2026-11-03", 2000, 0.4, "2026-11-08", 1900, SORTIE)
STOP = trade("ETH/USDT", "2026-12-01", 2000, 0.4, "2026-12-06", 1600, "stop_loss")
BASES = {
    "vide": [],
    "ouverte": [OUVERTE],
    "fermes": [GAGNANT, PERDANT],
    "stop": [GAGNANT, STOP, OUVERTE],
}


# Trades ajustés en route : (jour, achat ou vente, prix, quantité, raison de l'ordre).
FERME_AJUSTE = (
    "BTC/USDT",
    [
        ("2026-11-02", "buy", 40000, 0.010, "Tendance : cours au-dessus de la moyenne 200 j ; part 40 %"),
        ("2026-11-10", "buy", 44000, 0.005, "Renfort : part 65 % au lieu de 45 %"),
        ("2026-11-18", "sell", 48000, 0.006, "Allègement : part 40 % au lieu de 66 %"),
        ("2026-11-25", "buy", 42000, 0.004, "Renfort : part 60 % au lieu de 35 %"),
        ("2026-12-05", "sell", 43000, 0.013, "Tendance : cours sous la moyenne 200 j"),
    ],
)  # fmt: skip
OUVERT_AJUSTE = (
    "ETH/USDT",
    [
        ("2026-12-10", "buy", 1700, 0.30, "Lecture : score +0,31 (seuil +0,25) ; part 51 %"),
        ("2026-12-15", "sell", 1900, 0.10, "Allègement : part 34 % au lieu de 55 %"),
    ],
)
# Achat annulé avant d'être rempli : Freqtrade garde la ligne, mais rien n'a été acheté.
JAMAIS_REMPLI = (
    "BTC/USDT",
    [("2026-12-24", "buy", 45000, 0, "Lecture : score +0,26 (seuil +0,25)")],
)


def ajuster(paire: str, ordres: list[tuple]):
    """Un trade à plusieurs ordres, calculé par Freqtrade lui-même."""
    from freqtrade.persistence import Order, Trade

    dates = [datetime.fromisoformat(f"{jour}T00:00:09") for jour, *_ in ordres]
    _, _, prix, quantite, raison = ordres[0]
    trade = Trade(
        pair=paire, exchange="binance", stake_amount=prix * quantite, amount=quantite,
        open_rate=prix, fee_open=COUT, fee_close=COUT, open_date=dates[0], is_open=True,
        enter_tag=raison, leverage=1.0, is_short=False,
    )  # fmt: skip
    trade.recalc_open_trade_value()
    trade.adjust_stop_loss(prix, -0.2, initial=True)  # recalc_trade_from_orders le remonte ensuite
    for n, (quand, (jour, cote, prix, quantite, raison)) in enumerate(
        zip(dates, ordres, strict=True)
    ):
        trade.orders.append(
            Order(
                ft_order_side=cote, side=cote, ft_pair=paire, symbol=paire, ft_is_open=False,
                ft_amount=quantite, ft_price=prix, order_id=f"{paire}-{jour}-{n}", price=prix,
                status="closed" if quantite else "canceled", average=prix if quantite else None,
                amount=quantite, filled=quantite, order_date=quand,
                order_filled_date=quand if quantite else None, ft_order_tag=raison,
            )
        )  # fmt: skip
    reste = sum(q if cote == "buy" else -q for _, cote, _, q, _ in ordres)
    fini = abs(reste) < 1e-9 and len(ordres) > 1
    trade.recalc_trade_from_orders(is_closing=fini)
    if fini:
        trade.is_open, trade.close_date = False, dates[-1]
        trade.close_rate, trade.exit_reason = ordres[-1][2], ordres[-1][4]
    return trade


def fabriquer(chemin: Path, trades: list[dict], ajustes: list[tuple] = ()) -> Path:
    from freqtrade.persistence import Trade, init_db

    init_db(f"sqlite:///{chemin}")
    for paire, ordres in ajustes:
        Trade.session.add(ajuster(paire, ordres))
    Trade.session.commit()
    Trade.session.remove()
    with closing(sqlite3.connect(chemin)) as base, base:
        base.execute(
            "INSERT INTO KeyValueStore (key, value_type, datetime_value) "
            "VALUES ('bot_start_time', 'datetime', '2026-10-30 23:47:55.510276')"
        )
        for t in trades:
            base.execute(
                f"INSERT INTO trades ({', '.join(t)}) VALUES ({', '.join('?' * len(t))})",
                list(t.values()),
            )
    return chemin


def cours(btc: float = 50000, eth: float = 1500) -> dict:
    """300 bougies plates à 45 000 et 1 800, puis une dernière clôture et un dernier prix."""
    debut = str((pd.Timestamp("2026-12-24") - pd.Timedelta(days=299)).date())
    return {
        "date": MAINTENANT.isoformat(),
        "paires": {
            paire: {
                "prix": prix,
                "debut": debut,
                "bougies": [[plat, plat * 1.01, plat * 0.99, plat]] * 299
                + [[plat, max(plat, prix), min(plat, prix), prix]],
            }
            for paire, plat, prix in (("BTC/USDT", 45000.0, btc), ("ETH/USDT", 1800.0, eth))
        },
    }
