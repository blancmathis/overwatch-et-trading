"""Détection du régime, des bougies et des figures.

Règle commune : la valeur d'une ligne n'utilise que cette bougie et les précédentes.
Chaque fonction reçoit un tableau avec les colonnes open, high, low, close.
"""

import numpy as np
import pandas as pd
import talib

HAUSSIER, STAGNANT, BAISSIER = 1, 0, -1

BOUGIES_HAUSSIERES = ("avalement_haussier", "marteau", "etoile_matin")
BOUGIES_BAISSIERES = ("avalement_baissier", "etoile_filante", "etoile_soir")
FIGURES_HAUSSIERES = ("double_creux", "cassure_haute")
FIGURES_BAISSIERES = ("double_sommet", "cassure_basse")


def regime(df: pd.DataFrame, moyenne: int = 50, adx_min: float = 20) -> pd.Series:
    """1 haussier, 0 stagnant (ADX faible ou historique trop court), -1 baissier."""
    adx = talib.ADX(df["high"], df["low"], df["close"], timeperiod=14)
    ligne = talib.SMA(df["close"], timeperiod=moyenne)
    tendance = adx >= adx_min
    valeurs = np.select(
        [tendance & (df["close"] > ligne), tendance & (df["close"] < ligne)],
        [HAUSSIER, BAISSIER],
        STAGNANT,
    )
    return pd.Series(valeurs, index=df.index)


def bougies(df: pd.DataFrame) -> pd.DataFrame:
    """Une colonne 0/1 par forme de bougie reconnue par TA-Lib, réglages d'origine."""
    ohlc = (df["open"], df["high"], df["low"], df["close"])
    avalement = talib.CDLENGULFING(*ohlc)
    formes = {
        "avalement_haussier": avalement > 0,
        "marteau": talib.CDLHAMMER(*ohlc) > 0,
        "etoile_matin": talib.CDLMORNINGSTAR(*ohlc) > 0,
        "avalement_baissier": avalement < 0,
        "etoile_filante": talib.CDLSHOOTINGSTAR(*ohlc) < 0,
        "etoile_soir": talib.CDLEVENINGSTAR(*ohlc) < 0,
        "doji": talib.CDLDOJI(*ohlc) > 0,
    }
    return pd.DataFrame(formes, index=df.index).astype(int)


def bougies_confirmees(df: pd.DataFrame, formes: pd.DataFrame, delai: int = 3) -> pd.DataFrame:
    """Forme des `delai` bougies précédentes que la clôture actuelle confirme.

    Haussière : clôture au-dessus de son plus haut. Baissière : clôture sous son plus bas.
    """
    resultat = {}
    for nom in BOUGIES_HAUSSIERES + BOUGIES_BAISSIERES:
        confirmee = pd.Series(False, index=df.index)
        for j in range(1, delai + 1):
            if nom in BOUGIES_HAUSSIERES:
                depasse = df["close"] > df["high"].shift(j)
            else:
                depasse = df["close"] < df["low"].shift(j)
            confirmee |= (formes[nom].shift(j) == 1) & depasse
        resultat[nom] = confirmee
    return pd.DataFrame(resultat, index=df.index).astype(int)


def pivots_bas(bas: np.ndarray, k: int = 3) -> np.ndarray:
    """Positions des creux : plus bas que les k bougies de chaque côté.

    Un creux en position p n'est connu qu'à la bougie p + k. L'appelant doit le respecter.
    """
    return np.array(
        [
            p
            for p in range(k, len(bas) - k)
            if bas[p] < bas[p - k : p].min() and bas[p] <= bas[p + 1 : p + k + 1].min()
        ],
        dtype=int,
    )


def _double_creux(
    bas: np.ndarray,
    haut: np.ndarray,
    cloture: np.ndarray,
    k: int = 3,
    tolerance: float = 0.03,
    ecart_min: int = 10,
    ecart_max: int = 60,
    hauteur_min: float = 0.10,
    attente_max: int = 30,
) -> np.ndarray:
    signal = np.zeros(len(bas), dtype=int)
    creux = pivots_bas(bas, k)
    for i, p2 in enumerate(creux):
        for p1 in creux[:i]:
            if not ecart_min <= p2 - p1 <= ecart_max:
                continue
            fond = min(bas[p1], bas[p2])
            cou = haut[p1 + 1 : p2].max()
            if (
                abs(bas[p2] - bas[p1]) > tolerance * abs(bas[p1])
                or bas[p1 : p2 + 1].min() < fond
                or cou - fond < hauteur_min * abs(fond)
            ):
                continue
            for t in range(p2 + 1, min(p2 + attente_max + 1, len(bas))):
                if bas[t] < fond:
                    break  # le fond a cédé : figure annulée
                if cloture[t] > cou:
                    if t >= p2 + k:  # avant, le deuxième creux n'est pas encore connu
                        signal[t] = 1
                    break
    return signal


def _cassures(df: pd.DataFrame, n: int = 20, largeur_atr: float = 4) -> tuple[pd.Series, pd.Series]:
    """Range étroit de n bougies, puis deux clôtures de suite au-delà du même bord."""
    atr = talib.ATR(df["high"], df["low"], df["close"], timeperiod=14).shift(1)
    haut = df["high"].shift(1).rolling(n).max()
    bas = df["low"].shift(1).rolling(n).min()
    etroit = (haut - bas) <= largeur_atr * atr
    sortie_haute = (etroit & (df["close"] > haut)).shift(1, fill_value=False)
    sortie_basse = (etroit & (df["close"] < bas)).shift(1, fill_value=False)
    return (
        sortie_haute & (df["close"] > haut.shift(1)),
        sortie_basse & (df["close"] < bas.shift(1)),
    )


def figures(df: pd.DataFrame) -> pd.DataFrame:
    """Une colonne 0/1 par figure, à 1 sur la bougie où la figure est confirmée."""
    haut, bas, cloture = (df[c].to_numpy(dtype=float) for c in ("high", "low", "close"))
    cassure_haute, cassure_basse = _cassures(df)
    return pd.DataFrame(
        {
            "double_creux": _double_creux(bas, haut, cloture),
            # Un double sommet est un double creux vu à l'envers.
            "double_sommet": _double_creux(-haut, -bas, -cloture),
            "cassure_haute": cassure_haute,
            "cassure_basse": cassure_basse,
        },
        index=df.index,
    ).astype(int)
