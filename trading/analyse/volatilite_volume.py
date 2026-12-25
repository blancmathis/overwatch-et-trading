"""Volatilité (Bollinger, ATR) et volume (pics, OBV, cassures)."""

import numpy as np
import talib

from .base import Dessin, Donnees, bascules, borne, detecteur, espacees, evenement, nombre, prix
from .structure import rang, rang_atr


def bollinger(d: Donnees):
    """Haut, milieu, bas."""
    return d.memo("bollinger", lambda: d._ta_multi(talib.BBANDS, 3, d.c, timeperiod=20))


def rang_largeur(d: Donnees):
    def calcul():
        haut, milieu, bas = bollinger(d)
        return rang((haut - bas) / milieu, 120, 60)

    return d.memo("rang_largeur", calcul)


@detecteur(
    "volatilite",
    (
        "resserrement_bollinger",
        "Les bandes se resserrent",
        0,
        "Les bandes de Bollinger sont très serrées : le calme précède souvent un grand mouvement, sans dire son sens.",
    ),
    (
        "expansion_haussiere",
        "Réveil vers le haut",
        1,
        "Après un resserrement, le cours sort par la bande du haut.",
    ),
    (
        "expansion_baissiere",
        "Réveil vers le bas",
        -1,
        "Après un resserrement, le cours sort par la bande du bas.",
    ),
)
def resserrements(d: Donnees):
    haut, _, bas = bollinger(d)
    largeur = rang_largeur(d)
    serre = largeur <= 0.1
    for t in espacees(bascules(serre), 15):
        a = t - 19
        yield evenement(
            d,
            "resserrement_bollinger",
            t,
            12,
            0.45,
            f"Les bandes vont de {prix(bas[t])} à {prix(haut[t])} : plus serrées que 90 % du temps "
            "récent.",
            debut=a,
            dessins=[
                Dessin("zone", "resserrement", t, ((a, bas[t]), (t, haut[t])), "Resserrement")
            ],
        )
    cumul = np.concatenate([[0], np.cumsum(serre)])
    recent = np.zeros(d.n, dtype=bool)
    if d.n > 10:
        recent[10:] = cumul[10:-1] - cumul[:-11] >= 3
    for s, type_ in ((1, "expansion_haussiere"), (-1, "expansion_baissiere")):
        dehors = d.c > haut if s == 1 else d.c < bas
        elargit = np.zeros(d.n, dtype=bool)
        elargit[1:] = (haut - bas)[1:] > (haut - bas)[:-1]
        for t in espacees(np.flatnonzero(dehors & recent & elargit), 10):
            yield evenement(
                d,
                type_,
                t,
                10,
                0.55,
                f"Après une période calme, clôture hors de la bande "
                f"{'du haut' if s == 1 else 'du bas'}, à {prix(d.c[t])}.",
                invalidation=(haut[t] + bas[t]) / 2,
            )


@detecteur(
    "volatilite",
    (
        "volatilite_extreme",
        "La volatilité devient extrême",
        0,
        "Les bougies sont plus grandes que 95 % du temps récent : le risque est plus grand.",
    ),
    (
        "volatilite_basse",
        "La volatilité devient très basse",
        0,
        "Les bougies sont plus petites que 95 % du temps récent.",
    ),
)
def rangs_atr(d: Donnees):
    r = rang_atr(d)
    amplitude = 100 * d.atr / d.c
    for type_, condition, mot in (
        ("volatilite_extreme", r >= 0.95, "grande"),
        ("volatilite_basse", r <= 0.05, "petite"),
    ):
        for t in espacees(bascules(condition), 20):
            yield evenement(
                d,
                type_,
                t,
                8,
                0.35,
                f"Une bougie moyenne fait {nombre(amplitude[t])} % du prix : très {mot} pour la "
                "période.",
            )


@detecteur(
    "volume",
    (
        "pic_volume_haussier",
        "Pic de volume à la hausse",
        1,
        "Le volume dépasse 2,5 fois sa moyenne pendant une bougie de hausse.",
    ),
    (
        "pic_volume_baissier",
        "Pic de volume à la baisse",
        -1,
        "Le volume dépasse 2,5 fois sa moyenne pendant une bougie de baisse.",
    ),
)
def pics_volume(d: Donnees):
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = np.where(d.volume_moyen > 0, d.v / d.volume_moyen, 0)
    corps = (d.c - d.o) / d.atr
    for s, type_ in ((1, "pic_volume_haussier"), (-1, "pic_volume_baissier")):
        for t in espacees(np.flatnonzero((ratio > 2.5) & (s * corps > 0.3)), 5):
            yield evenement(
                d,
                type_,
                t,
                5,
                0.4 + 0.2 * borne((ratio[t] - 2.5) / 3),
                f"Volume de {nombre(ratio[t])} fois la moyenne des 20 bougies précédentes.",
            )


@detecteur(
    "volume",
    (
        "cassure_volume_haussiere",
        "Cassure avec volume vers le haut",
        1,
        "Le cours dépasse son plus haut de 20 bougies avec un gros volume.",
    ),
    (
        "cassure_volume_baissiere",
        "Cassure avec volume vers le bas",
        -1,
        "Le cours passe sous son plus bas de 20 bougies avec un gros volume.",
    ),
    (
        "cassure_sans_volume_haussiere",
        "Cassure sans volume vers le haut",
        0,
        "Le cours dépasse son plus haut de 20 bougies, mais peu de monde suit.",
    ),
    (
        "cassure_sans_volume_baissiere",
        "Cassure sans volume vers le bas",
        0,
        "Le cours passe sous son plus bas de 20 bougies, mais peu de monde suit.",
    ),
)
def cassures_volume(d: Donnees, n: int = 20):
    if d.n <= n:
        return
    for s in (1, -1):
        v = d.vue(s)
        limite = np.full(d.n, np.inf)
        limite[n:] = np.lib.stride_tricks.sliding_window_view(v.haut, n)[:-1].max(axis=1)
        for t in espacees(np.flatnonzero(v.clo > limite), 10):
            if not d.volume_moyen[t] > 0:
                continue
            ratio = d.v[t] / d.volume_moyen[t]
            if 0.9 <= ratio < 1.5:
                continue
            fort = ratio >= 1.5
            y = s * limite[t]
            yield evenement(
                d,
                f"cassure_{'' if fort else 'sans_'}volume_{'haussiere' if s == 1 else 'baissiere'}",
                t,
                8 if fort else 5,
                0.5 + 0.2 * borne((ratio - 1.5) / 2) if fort else 0.35,
                f"Le cours passe {prix(y)} avec {nombre(ratio)} fois le volume habituel.",
                declencheur=y,
                invalidation=y - s * d.atr[t] if fort else None,
                dessins=[Dessin("segment", "extreme", t, ((t - n, y), (t, y)), None)],
            )


def obv(d: Donnees):
    return d.memo("obv", lambda: d._ta(talib.OBV, d.c, d.v))


@detecteur(
    "volume",
    (
        "obv_haussier",
        "Le volume pousse avant le cours",
        1,
        "L'OBV, qui additionne le volume des hausses et retire celui des baisses, bat son record de 50 bougies avant le cours.",
    ),
    (
        "obv_baissier",
        "Le volume lâche avant le cours",
        -1,
        "L'OBV, qui additionne le volume des hausses et retire celui des baisses, fait un plus bas de 50 bougies avant le cours.",
    ),
)
def avance_obv(d: Donnees, n: int = 50):
    if d.n <= n:
        return
    flux = obv(d)
    for s, type_ in ((1, "obv_haussier"), (-1, "obv_baissier")):
        en_tete = np.zeros(d.n, dtype=bool)
        bloc = np.lib.stride_tricks.sliding_window_view
        en_tete[n:] = (s * flux[n:] > bloc(s * flux, n)[:-1].max(axis=1)) & (
            d.vue(s).haut[n:] < bloc(d.vue(s).haut, n)[:-1].max(axis=1) - d.atr[n:]
        )
        for t in espacees(np.flatnonzero(en_tete), 20):
            yield evenement(
                d,
                type_,
                t,
                10,
                0.45,
                f"L'OBV fait un {'plus haut' if s == 1 else 'plus bas'} de {n} bougies, "
                "le cours pas encore.",
            )
