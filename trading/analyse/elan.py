"""Élan : RSI, MACD, stochastique et divergences."""

from itertools import pairwise

import numpy as np
import talib

from .base import Dessin, Donnees, bascules, borne, detecteur, espacees, evenement, premier, prix


def macd(d: Donnees):
    return d.memo("macd", lambda: d._ta_multi(talib.MACD, 3, d.c))


def stochastique(d: Donnees):
    return d.memo(
        "stoch",
        lambda: d._ta_multi(
            talib.STOCH, 2, d.h, d.l, d.c, fastk_period=14, slowk_period=3, slowd_period=3
        ),
    )


@detecteur(
    "elan",
    (
        "rsi_survente",
        "Le RSI entre en survente",
        1,
        "Le RSI passe sous 30 : la baisse a été rapide, un rebond devient possible.",
    ),
    (
        "rsi_surachat",
        "Le RSI entre en surachat",
        -1,
        "Le RSI passe au-dessus de 70 : la hausse a été rapide, une pause devient possible.",
    ),
    (
        "rsi_sortie_survente",
        "Le RSI sort de la survente",
        1,
        "Le RSI repasse au-dessus de 30 : la pression vendeuse se relâche.",
    ),
    (
        "rsi_sortie_surachat",
        "Le RSI sort du surachat",
        -1,
        "Le RSI repasse sous 70 : la pression acheteuse se relâche.",
    ),
    (
        "rsi_passe_50_haussier",
        "Le RSI passe au-dessus de 50",
        1,
        "Après dix bougies sous 50, le RSI repasse au-dessus : les acheteurs reprennent la main.",
    ),
    (
        "rsi_passe_50_baissier",
        "Le RSI passe sous 50",
        -1,
        "Après dix bougies au-dessus de 50, le RSI repasse dessous : les vendeurs reprennent la main.",
    ),
)
def rsi(d: Donnees):
    r = d.rsi
    connu = ~np.isnan(r)
    for type_, condition, duree, force in (
        ("rsi_survente", r < 30, 5, 0.35),
        ("rsi_surachat", r > 70, 5, 0.35),
        ("rsi_sortie_survente", connu & (r > 30), 6, 0.45),
        ("rsi_sortie_surachat", connu & (r < 70), 6, 0.45),
    ):
        for t in espacees(bascules(condition), 5):
            if connu[t - 1]:
                yield evenement(d, type_, t, duree, force, f"Le RSI est à {r[t]:.0f}.")
    for s, type_ in ((1, "rsi_passe_50_haussier"), (-1, "rsi_passe_50_baissier")):
        dessous = s * (r - 50) < 0
        cumul = np.concatenate([[0], np.cumsum(dessous)])
        avant = np.zeros(d.n, dtype=int)
        if d.n > 10:
            avant[10:] = cumul[10:-1] - cumul[:-11]
        for t in np.flatnonzero((s * (r - 50) > 0) & (avant == 10)).tolist():
            yield evenement(d, type_, t, 6, 0.35, f"Le RSI passe à {r[t]:.0f}.")


@detecteur(
    "elan",
    (
        "macd_croisement_haussier",
        "Croisement du MACD vers le haut",
        1,
        "Le MACD passe au-dessus de sa ligne de signal alors qu'il était sous zéro.",
    ),
    (
        "macd_croisement_baissier",
        "Croisement du MACD vers le bas",
        -1,
        "Le MACD passe sous sa ligne de signal alors qu'il était au-dessus de zéro.",
    ),
    (
        "macd_zero_haussier",
        "Le MACD passe au-dessus de zéro",
        1,
        "Le mouvement court devient plus fort que le mouvement long.",
    ),
    (
        "macd_zero_baissier",
        "Le MACD passe sous zéro",
        -1,
        "Le mouvement court devient plus faible que le mouvement long.",
    ),
)
def croisements_macd(d: Donnees):
    ligne, _, ecart = macd(d)
    for s in (1, -1):
        fin = "haussier" if s == 1 else "baissier"
        for t in espacees(bascules(s * ecart > 0), 5):
            if np.isnan(ecart[t - 1]) or s * ligne[t] > 0:
                continue
            yield evenement(
                d,
                f"macd_croisement_{fin}",
                t,
                6,
                0.35 + 0.15 * borne(abs(ligne[t]) / d.atr[t]),
                f"Le MACD croise sa ligne de signal vers le {'haut' if s == 1 else 'bas'}.",
            )
        for t in espacees(bascules(s * ligne > 0), 10):
            if not np.isnan(ligne[t - 1]):
                yield evenement(
                    d,
                    f"macd_zero_{fin}",
                    t,
                    6,
                    0.35,
                    f"Le MACD passe {'au-dessus' if s == 1 else 'au-dessous'} de zéro.",
                )


@detecteur(
    "elan",
    (
        "stochastique_haussier",
        "Le stochastique repart vers le haut",
        1,
        "Le stochastique se retourne vers le haut depuis sa zone basse.",
    ),
    (
        "stochastique_baissier",
        "Le stochastique repart vers le bas",
        -1,
        "Le stochastique se retourne vers le bas depuis sa zone haute.",
    ),
)
def croisements_stochastique(d: Donnees):
    k, lente = stochastique(d)
    for s, type_ in ((1, "stochastique_haussier"), (-1, "stochastique_baissier")):
        zone = lente < 20 if s == 1 else lente > 80
        for t in espacees(bascules(s * (k - lente) > 0), 5):
            if zone[t] and not np.isnan(k[t - 1]):
                yield evenement(
                    d,
                    type_,
                    t,
                    4,
                    0.3,
                    f"Le stochastique se retourne depuis sa zone {'basse' if s == 1 else 'haute'} "
                    f"({k[t]:.0f}).",
                )


@detecteur(
    "elan",
    (
        "divergence_haussiere",
        "Divergence haussière",
        1,
        "Le cours fait un creux plus bas, mais pas le RSI : la baisse perd de la force.",
    ),
    (
        "divergence_baissiere",
        "Divergence baissière",
        -1,
        "Le cours fait un sommet plus haut, mais pas le RSI : la hausse perd de la force.",
    ),
    (
        "divergence_cachee_haussiere",
        "Divergence cachée haussière",
        1,
        "Le cours fait un creux plus haut alors que le RSI est plus bas : la hausse peut reprendre.",
    ),
    (
        "divergence_cachee_baissiere",
        "Divergence cachée baissière",
        -1,
        "Le cours fait un sommet plus bas alors que le RSI est plus haut : la baisse peut reprendre.",
    ),
)
def divergences(d: Donnees):
    """Deux creux voisins du cours, comparés au RSI au même endroit. Le miroir donne les sommets."""
    _, _, histogramme = macd(d)
    vus: set[tuple[int, int]] = set()
    # Par date de découverte : un petit pivot peut être connu avant un moyen, au même endroit.
    paires = [
        (b.connu, -e, s, a, b)
        for e in (1, 0)
        for s in (1, -1)
        for a, b in pairwise([p for p in d.pivots_vue(e, s) if p.k == -1])
    ]
    for vu, _, s, a, b in sorted(paires):
        r = d.rsi if s == 1 else 100 - d.rsi
        h = s * histogramme
        if not 5 <= b.i - a.i <= 60 or (s, b.i) in vus or a.i < 16:
            continue
        # Le creux du RSI tombe parfois une ou deux bougies à côté de celui du cours.
        ra = r[a.i - 2 : a.i + 3].min()
        rb = r[b.i - 2 : min(b.i + 2, vu) + 1].min()
        ecart = (b.y - a.y) / d.atr[vu]
        if np.isnan(ra) or np.isnan(rb):
            continue
        if ecart < -0.3 and rb > ra + 4 and ra < 45:
            genre = "divergence"
        elif ecart > 0.3 and rb < ra - 4 and rb < 50:
            genre = "divergence_cachee"
        else:
            continue
        # Une divergence n'a de sens que si le RSI ne la contredit pas entre les deux.
        if premier(r[a.i + 3 : b.i - 2] < min(ra, rb), 0) is not None:
            continue
        vus.add((s, b.i))
        accord = np.sign(h[b.i] - h[a.i]) == np.sign(rb - ra)
        sorte, sorte_pluriel = ("creux", "creux") if s == 1 else ("sommet", "sommets")
        compare = "plus bas" if (ecart < 0) == (s == 1) else "plus haut"
        contraire = "monte" if (rb > ra) == (s == 1) else "baisse"
        yield evenement(
            d,
            f"{genre}_{'haussiere' if s == 1 else 'baissiere'}",
            vu,
            12,
            (0.5 if genre == "divergence" else 0.4)
            + 0.15 * borne((abs(rb - ra) - 4) / 12)
            + 0.1 * accord,
            f"Entre les deux {sorte_pluriel}, le {sorte} du cours est {compare} "
            f"({prix(s * b.y)}), mais le RSI {contraire}.",
            debut=a.i,
            invalidation=s * b.y,
            dessins=[
                Dessin(
                    "segment",
                    "divergence",
                    vu,
                    ((a.i, s * a.y), (b.i, s * b.y)),
                    "Divergence" if genre == "divergence" else "Divergence cachée",
                )
            ],
        )
