"""Deux bots en argent fictif : E « Prudent » et F « Trader graphique ».

Au comptant, sans levier. Signal à la clôture, ordre à l'ouverture suivante. Les règles sont dans
analyse/regles.py, que les films utilisent aussi. Chaque crypto a sa poche : la moitié du capital.
À lancer avec user_data/config_poches.json en plus de user_data/config.json.
"""

import logging
import sys
from pathlib import Path

import pandas as pd
from freqtrade.enums import RunMode
from freqtrade.exceptions import StrategyError
from freqtrade.persistence import Trade
from freqtrade.strategy import IStrategy, timeframe_to_prev_date
from pandas import DataFrame

RACINE = Path(__file__).resolve().parents[2]
if str(RACINE) not in sys.path:
    sys.path.append(str(RACINE))
from analyse import regles

REFERENCE = "BTC/USDT"
POCHES = 2  # moitié BTC, moitié ETH
# Le score dépend de tout l'historique : les bougies de Binance commencent le 2017-08-17.
DEBUT_MAX = pd.Timestamp("2017-08-31", tz="UTC")
logger = logging.getLogger(__name__)


class PrudentE(IStrategy):
    """E : la direction de A (moyenne 200 jours), avec une part réduite quand le cours s'agite."""

    INTERFACE_VERSION = 3
    timeframe = "1d"
    can_short = False
    # Quatre appels à Binance, soit 4 000 jours : tout l'historique jusqu'en 2028.
    startup_candle_count = 3999
    process_only_new_candles = True
    minimal_roi = {}
    stoploss = -regles.STOP
    use_exit_signal = True
    position_adjustment_enable = True

    bot = "E"

    def _en_direct(self) -> bool:
        return self.config.get("runmode") in (RunMode.DRY_RUN, RunMode.LIVE)

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        reference = None
        if metadata["pair"] != REFERENCE:
            reference = self.dp.get_pair_dataframe(REFERENCE, self.timeframe)
            if self._en_direct():
                self._meme_cloture(metadata["pair"], dataframe, reference)
        mesures = regles.mesurer(dataframe, reference)
        colonnes = mesures.columns.difference(dataframe.columns)
        dataframe[colonnes] = mesures[colonnes].to_numpy()
        if self._en_direct() and not self._historique_complet(dataframe, reference):
            # Mieux vaut ne rien faire un jour que décider avec une autre mesure que le test.
            logger.warning("%s : historique incomplet, aucune décision.", metadata["pair"])
            dataframe[["score", "moyenne_200"]] = float("nan")
        return dataframe

    @staticmethod
    def _meme_cloture(paire: str, df: DataFrame, reference: DataFrame) -> None:
        """Sans la clôture du BTC du même jour, le score serait faux. Freqtrade refait l'analyse à
        la boucle suivante, quelques secondes plus tard, tant que cette erreur sort d'ici."""
        dates = [t["date"].iloc[-1] if len(t) else None for t in (df, reference)]
        if dates[0] != dates[1]:
            raise StrategyError(f"{paire} : bougie du {dates[0]}, mais BTC au {dates[1]}. Attente.")

    @staticmethod
    def _historique_complet(*tables: DataFrame | None) -> bool:
        return all(t is None or (len(t) and t["date"].iloc[0] <= DEBUT_MAX) for t in tables)

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        entree, _ = regles.signaux(self.bot, dataframe)
        return self._noter(dataframe, entree & (dataframe["part_voulue"] > 0), "acheter", "enter")

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        _, sortie = regles.signaux(self.bot, dataframe)
        return self._noter(dataframe, sortie, "vendre", "exit")

    def _noter(self, df: DataFrame, masque: pd.Series, action: str, cote: str) -> DataFrame:
        df.loc[masque, f"{cote}_long"] = 1
        df[f"{cote}_tag"] = pd.Series(None, index=df.index, dtype=object)
        if masque.any():
            df.loc[masque, f"{cote}_tag"] = [
                regles.motif(self.bot, action, m) for m in df[masque].to_dict("records")
            ]
        return df

    def _hier(self, pair: str, current_time) -> pd.Series | None:
        """La dernière bougie clôturée, mesures comprises."""
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if df.empty:
            return None
        df = df[df["date"] < timeframe_to_prev_date(self.timeframe, current_time)]
        return None if df.empty else df.iloc[-1]

    def _liquide(self, pair: str) -> float:
        """L'argent libre dans la poche de cette crypto, d'après ses propres ordres."""
        capital = self.config["dry_run_wallet"]
        if isinstance(capital, dict):
            capital = capital[self.config["stake_currency"]]
        reste = capital / POCHES
        for trade in Trade.get_trades_proxy(pair=pair):
            for o in trade.orders:
                montant = o.safe_filled * o.safe_price
                if o.ft_order_side == trade.entry_side:
                    reste -= montant * (1 + trade.fee_open)
                else:
                    reste += montant * (1 - trade.fee_close)
        return reste

    def custom_stake_amount(
        self, pair, current_time, current_rate, proposed_stake, min_stake, max_stake, **kwargs
    ) -> float:
        m = self._hier(pair, current_time)
        if m is None:
            return 0.0
        return min(regles.ordre(m["part_voulue"], 0.0, self._liquide(pair)), max_stake)

    def adjust_trade_position(self, trade: Trade, current_time, current_rate, *args, **kwargs):
        """Renforce ou allège quand l'écart de part atteint 0,20. La sortie passe par le signal."""
        m = self._hier(trade.pair, current_time)
        if m is None or trade.has_open_orders:
            return None
        liquide = self._liquide(trade.pair)
        valeur = trade.amount * m["close"]
        tenue = regles.part(valeur, liquide + valeur)
        action, cible = regles.decider(self.bot, m, tenue)
        if action not in ("acheter", "alleger"):
            return None
        valeur = trade.amount * current_rate
        montant = regles.ordre(cible, valeur, liquide + valeur)
        if montant < 0:
            # Freqtrade attend une vente partielle au prix de revient, pas au prix du jour.
            montant *= trade.stake_amount / valeur
        return montant, regles.motif(self.bot, action, m, tenue)


class TraderF(PrudentE):
    """F : suit le score de lecture du graphique, comme un trader classique. Rien n'est prouvé."""

    bot = "F"
