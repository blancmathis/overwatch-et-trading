"""Quatre variantes emboîtées : A tendance, B + régime, C + bougies, D + figures.

Au comptant, sans levier ni vente à découvert. Signal à la clôture, ordre à l'ouverture suivante.
"""

import detection as det
import pandas as pd
import talib
from freqtrade.strategy import IStrategy
from pandas import DataFrame

LIBELLES = {
    "avalement_haussier": "avalement haussier",
    "marteau": "marteau",
    "etoile_matin": "étoile du matin",
    "avalement_baissier": "avalement baissier",
    "etoile_filante": "étoile filante",
    "etoile_soir": "étoile du soir",
    "double_creux": "double creux",
    "cassure_haute": "cassure de range par le haut",
    "double_sommet": "double sommet",
    "cassure_basse": "cassure de range par le bas",
}
VALIDITE_FIGURE = 3  # une figure compte pendant 3 bougies


def _raisons(df: DataFrame, cas: list[tuple[pd.Series, str]]) -> pd.Series:
    """Pour chaque ligne, les textes des cas vrais, séparés par « + »."""
    texte = pd.Series("", index=df.index, dtype=object)
    for masque, libelle in cas:
        prefixe = texte.where(texte == "", texte + " + ")
        texte = texte.mask(masque, prefixe + libelle)
    return texte


class TendanceA(IStrategy):
    """A : au-dessus de la moyenne 200 jours, le bot est investi. En dessous, il est en cash."""

    INTERFACE_VERSION = 3
    timeframe = "1d"
    can_short = False
    startup_candle_count = 220
    process_only_new_candles = True
    minimal_roi = {}
    stoploss = -0.20
    use_exit_signal = True

    avec_regime = False
    avec_bougies = False
    avec_figures = False

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["moyenne_200"] = talib.SMA(dataframe["close"], timeperiod=200)
        if self.avec_regime:
            dataframe["regime"] = det.regime(dataframe)
        if self.avec_bougies:
            formes = det.bougies(dataframe)
            dataframe["doji"] = formes["doji"]
            confirmees = det.bougies_confirmees(dataframe, formes)
            dataframe[list(confirmees.columns)] = confirmees
        if self.avec_figures:
            recentes = det.figures(dataframe).rolling(VALIDITE_FIGURE, min_periods=1).max()
            dataframe[list(recentes.columns)] = recentes.astype(int)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        df = dataframe
        entree = (df["close"] > df["moyenne_200"]) & (df["volume"] > 0)
        cas = [(entree, "Tendance : cours au-dessus de la moyenne 200 j")]
        if self.avec_regime:
            permis = df["regime"] == det.HAUSSIER
            cas.append((permis, "régime haussier"))
            if self.avec_figures:
                cassure = (df["regime"] == det.STAGNANT) & (df["cassure_haute"] == 1)
                cas.append((cassure, "régime stagnant"))
                permis = permis | cassure
            entree &= permis
        if self.avec_bougies:
            signaux = det.BOUGIES_HAUSSIERES
            if self.avec_figures:
                signaux += det.FIGURES_HAUSSIERES
            entree &= (df[list(signaux)] == 1).any(axis=1) & (df["doji"] == 0)
            cas += [(df[s] == 1, LIBELLES[s]) for s in signaux]
        df.loc[entree, "enter_long"] = 1
        df.loc[entree, "enter_tag"] = _raisons(df, cas)[entree]
        return df

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        df = dataframe
        cas = [(df["close"] < df["moyenne_200"], "Tendance : cours sous la moyenne 200 j")]
        if self.avec_regime:
            cas.append((df["regime"] == det.BAISSIER, "régime baissier"))
        if self.avec_bougies:
            cas += [(df[s] == 1, f"alerte {LIBELLES[s]}") for s in det.BOUGIES_BAISSIERES]
        if self.avec_figures:
            cas += [(df[s] == 1, f"alerte {LIBELLES[s]}") for s in det.FIGURES_BAISSIERES]
        raisons = _raisons(df, cas)
        sortie = raisons != ""
        df.loc[sortie, "exit_long"] = 1
        df.loc[sortie, "exit_tag"] = raisons[sortie]
        return df


class RegimeB(TendanceA):
    """B : A + entrée seulement en régime haussier, sortie en régime baissier."""

    avec_regime = True


class BougiesC(RegimeB):
    """C : B + bougie haussière confirmée pour entrer, bougie baissière confirmée pour sortir."""

    avec_bougies = True


class FiguresD(BougiesC):
    """D : C + figures, seule porte d'entrée en régime stagnant (cassure par le haut)."""

    avec_figures = True
