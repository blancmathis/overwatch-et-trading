"""Formes de bougies de TA-Lib, avec le lieu où elles apparaissent."""

from typing import NamedTuple

import numpy as np
import talib

from .base import (
    REGISTRE,
    Dessin,
    Donnees,
    Obs,
    borne,
    detecteur,
    espacees,
    evenement,
    premier,
    prix,
)
from .lignes import droites
from .niveaux import zones

DUREE = 3


class Forme(NamedTuple):
    fonction: str
    cle: str
    nom: str
    taille: int  # nombre de bougies de la forme
    genre: str  # retournement ou continuation
    sens: tuple[int, ...]
    explication: str


R, C = "retournement", "continuation"
DEUX = (1, -1)
# La première forme de la liste l'emporte quand plusieurs tombent le même jour.
FORMES = (
    Forme(
        "CDLMORNINGDOJISTAR",
        "etoile_matin_doji",
        "Étoile du matin en doji",
        3,
        R,
        (1,),
        "Une chute, un doji, puis une forte bougie de hausse.",
    ),
    Forme(
        "CDLEVENINGDOJISTAR",
        "etoile_soir_doji",
        "Étoile du soir en doji",
        3,
        R,
        (-1,),
        "Une montée, un doji, puis une forte bougie de baisse.",
    ),
    Forme(
        "CDLMORNINGSTAR",
        "etoile_matin",
        "Étoile du matin",
        3,
        R,
        (1,),
        "Une chute, une petite bougie, puis une forte bougie de hausse.",
    ),
    Forme(
        "CDLEVENINGSTAR",
        "etoile_soir",
        "Étoile du soir",
        3,
        R,
        (-1,),
        "Une montée, une petite bougie, puis une forte bougie de baisse.",
    ),
    Forme(
        "CDLUNIQUE3RIVER",
        "trois_rivieres",
        "Trois rivières",
        3,
        R,
        (1,),
        "Une baisse qui marque un dernier creux, puis se calme.",
    ),
    Forme(
        "CDL3OUTSIDE",
        "trois_exterieur",
        "Avalement confirmé",
        3,
        R,
        DEUX,
        "Un avalement, puis une bougie de plus dans le même sens.",
    ),
    Forme(
        "CDL3INSIDE",
        "trois_interieur",
        "Harami confirmé",
        3,
        R,
        DEUX,
        "Une petite bougie dans la précédente, puis une sortie franche.",
    ),
    Forme(
        "CDL3WHITESOLDIERS",
        "trois_soldats",
        "Trois soldats blancs",
        3,
        C,
        (1,),
        "Trois grandes bougies de hausse de suite.",
    ),
    Forme(
        "CDLIDENTICAL3CROWS",
        "trois_corbeaux_identiques",
        "Trois corbeaux identiques",
        3,
        C,
        (-1,),
        "Trois bougies de baisse qui s'enchaînent sans pause.",
    ),
    Forme(
        "CDL3BLACKCROWS",
        "trois_corbeaux",
        "Trois corbeaux noirs",
        3,
        C,
        (-1,),
        "Trois grandes bougies de baisse de suite.",
    ),
    Forme(
        "CDLADVANCEBLOCK",
        "avance_bloquee",
        "Avance bloquée",
        3,
        R,
        (-1,),
        "Trois bougies de hausse de plus en plus faibles.",
    ),
    Forme(
        "CDLSTALLEDPATTERN",
        "hausse_calee",
        "Hausse calée",
        3,
        R,
        (-1,),
        "Deux grandes bougies de hausse, puis une toute petite.",
    ),
    Forme(
        "CDLRISEFALL3METHODS",
        "trois_methodes",
        "Trois méthodes",
        5,
        C,
        DEUX,
        "Une grande bougie, une courte pause, puis une grande bougie dans le même sens.",
    ),
    Forme(
        "CDL3LINESTRIKE",
        "trois_lignes",
        "Trois lignes et une frappe",
        4,
        C,
        DEUX,
        "Trois bougies dans un sens, puis une grande bougie contraire.",
    ),
    Forme(
        "CDLENGULFING",
        "avalement",
        "Avalement",
        2,
        R,
        DEUX,
        "Le corps de la bougie recouvre tout le corps de la précédente.",
    ),
    Forme(
        "CDLPIERCING",
        "percee",
        "Percée",
        2,
        R,
        (1,),
        "Une bougie de hausse reprend plus de la moitié de la baisse d'avant.",
    ),
    Forme(
        "CDLDARKCLOUDCOVER",
        "nuage_noir",
        "Nuage noir",
        2,
        R,
        (-1,),
        "Une bougie de baisse reprend plus de la moitié de la hausse d'avant.",
    ),
    Forme(
        "CDLHAMMER",
        "marteau",
        "Marteau",
        1,
        R,
        (1,),
        "Petit corps en haut, longue mèche basse : les acheteurs ont repris la main.",
    ),
    Forme(
        "CDLTAKURI",
        "takuri",
        "Takuri",
        1,
        R,
        (1,),
        "Une très longue mèche basse : la chute a été rachetée.",
    ),
    Forme(
        "CDLDRAGONFLYDOJI",
        "doji_libellule",
        "Doji libellule",
        1,
        R,
        (1,),
        "Ouverture et clôture en haut, longue mèche basse.",
    ),
    Forme(
        "CDLGRAVESTONEDOJI",
        "doji_pierre_tombale",
        "Doji pierre tombale",
        1,
        R,
        (-1,),
        "Ouverture et clôture en bas, longue mèche haute.",
    ),
    Forme(
        "CDLSHOOTINGSTAR",
        "etoile_filante",
        "Étoile filante",
        1,
        R,
        (-1,),
        "Petit corps en bas, longue mèche haute : les vendeurs ont repris la main.",
    ),
    Forme(
        "CDLINVERTEDHAMMER",
        "marteau_inverse",
        "Marteau inversé",
        1,
        R,
        (1,),
        "Après une baisse, longue mèche haute : les acheteurs essaient.",
    ),
    Forme(
        "CDLHANGINGMAN",
        "pendu",
        "Pendu",
        1,
        R,
        (-1,),
        "Après une hausse, longue mèche basse : les vendeurs se montrent.",
    ),
    Forme(
        "CDLHARAMICROSS",
        "harami_croix",
        "Harami en croix",
        2,
        R,
        DEUX,
        "Un doji contenu dans la grande bougie précédente.",
    ),
    Forme(
        "CDLHARAMI",
        "harami",
        "Harami",
        2,
        R,
        DEUX,
        "Une petite bougie contenue dans la grande bougie précédente.",
    ),
    Forme(
        "CDLDOJISTAR",
        "etoile_doji",
        "Doji en étoile",
        2,
        R,
        DEUX,
        "Un doji juste après une grande bougie : le mouvement hésite.",
    ),
    Forme(
        "CDLMATCHINGLOW",
        "creux_identiques",
        "Clôtures basses identiques",
        2,
        R,
        (1,),
        "Deux bougies de baisse qui clôturent au même prix.",
    ),
    Forme(
        "CDLHIKKAKEMOD",
        "hikkake_modifie",
        "Hikkake modifié",
        4,
        C,
        DEUX,
        "Une fausse sortie de bougie, près d'un extrême.",
    ),
    Forme(
        "CDLSEPARATINGLINES",
        "lignes_separees",
        "Lignes séparées",
        2,
        C,
        DEUX,
        "Deux bougies contraires qui ouvrent au même prix.",
    ),
    Forme(
        "CDLTASUKIGAP",
        "tasuki",
        "Écart de Tasuki",
        3,
        C,
        DEUX,
        "Un écart de prix que la bougie suivante ne comble pas.",
    ),
    Forme(
        "CDLGAPSIDESIDEWHITE",
        "lignes_cote_a_cote",
        "Bougies côte à côte",
        3,
        C,
        DEUX,
        "Deux bougies semblables après un écart de prix.",
    ),
    Forme(
        "CDLXSIDEGAP3METHODS",
        "ecart_trois_methodes",
        "Écart à trois méthodes",
        3,
        C,
        DEUX,
        "Un écart de prix comblé pendant une tendance.",
    ),
    Forme(
        "CDLTHRUSTING",
        "poussee",
        "Poussée faible",
        2,
        C,
        (-1,),
        "Dans une baisse, un rebond trop petit pour compter.",
    ),
    Forme(
        "CDLMARUBOZU",
        "marubozu",
        "Marubozu",
        1,
        C,
        DEUX,
        "Une grande bougie presque sans mèche : un camp domine.",
    ),
    Forme(
        "CDLBELTHOLD",
        "prise_de_ceinture",
        "Prise de ceinture",
        1,
        R,
        DEUX,
        "Une grande bougie qui part sans mèche d'ouverture.",
    ),
)
# Laissées de côté : LONGLINE, SHORTLINE, SPINNINGTOP, CLOSINGMARUBOZU, RICKSHAWMAN et DOJI seul
# décrivent une bougie banale, pas une situation. Le doji compte s'il tombe sur un lieu utile.
# Quinze formes exigent un écart d'ouverture : zéro ou un cas sur 9 ans de BTC, ETH et SOL en jour et
# en 4 h. Elles sont retirées (ABANDONEDBABY, KICKING, TRISTAR, BREAKAWAY, CONCEALBABYSWALL,
# 3STARSINSOUTH, 2CROWS, UPSIDEGAP2CROWS, MATHOLD, COUNTERATTACK, LADDERBOTTOM, HOMINGPIGEON,
# INNECK, ONNECK, STICKSANDWICH).
# HIKKAKE sort un jour sur dix : trop courant pour dire quelque chose. KICKINGBYLENGTH double KICKING.


def _sans_ecart(cle_: str, o, h, b, c) -> np.ndarray:
    """Percée, nuage noir, étoiles, soldats et corbeaux sans écart d'ouverture.

    TA-Lib exige un trou entre deux bougies. La crypto cote sans pause, donc ce trou n'existe
    presque jamais. Même forme, même mesure des corps, sans le trou.
    """
    n = len(c)
    trouve = np.zeros(n, dtype=bool)
    s = 1 if cle_ in ("percee", "etoile_matin", "trois_soldats") else -1
    corps = s * (c - o)
    moyen = np.full(n, np.nan)
    taille = np.concatenate([[0.0], np.cumsum(np.abs(c - o))])
    moyen[10:] = (taille[10:-1] - taille[:-11]) / 10
    if cle_ in ("percee", "nuage_noir"):
        milieu = (o[:-1] + c[:-1]) / 2
        trouve[1:] = (
            (corps[:-1] < -moyen[:-1])
            & (s * (o[1:] - c[:-1]) <= 0.1 * moyen[1:])
            & (s * (c[1:] - milieu) > 0)
            & (s * (c[1:] - o[:-1]) < 0)
        )
    elif cle_ in ("trois_soldats", "trois_corbeaux"):
        # Trois grands corps de suite, qui clôturent près de leur extrême.
        meche = s * (np.where(s == 1, h, b) - c)
        franche = (corps > moyen) & (meche < 0.35 * corps)
        progres = np.concatenate([[False], s * (c[1:] - c[:-1]) > 0])
        franche &= progres
        trouve[2:] = franche[2:] & franche[1:-1] & franche[:-2]
    else:
        milieu = (o[:-2] + c[:-2]) / 2
        trouve[2:] = (
            (corps[:-2] < -moyen[:-2])
            & (np.abs(corps[1:-1]) < 0.4 * moyen[1:-1])
            & (s * (np.maximum(s * o[1:-1], s * c[1:-1]) * s - milieu) < 0)
            & (corps[2:] > 0.8 * moyen[2:])
            & (s * (c[2:] - milieu) > 0)
        )
    return np.where(trouve, 100 * s, 0)


ADAPTEES = (
    "percee",
    "nuage_noir",
    "etoile_matin",
    "etoile_soir",
    "trois_soldats",
    "trois_corbeaux",
)


def cle(forme: Forme, s: int) -> str:
    """Suffixe du sens seulement quand la forme existe dans les deux sens."""
    if len(forme.sens) == 1:
        return forme.cle
    return f"{forme.cle}_{'haussier' if s == 1 else 'baissier'}"


def _types():
    for f in FORMES:
        for s in f.sens:
            suffixe = "" if len(f.sens) == 1 else " (hausse)" if s == 1 else " (baisse)"
            yield cle(f, s), f.nom + suffixe, s, f.explication


RETOURNEMENTS = {cle(f, s) for f in FORMES if f.genre == R for s in f.sens}


class Lieux:
    """Ce qu'il y a autour d'une bougie, avec seulement ce qui est connu ce jour-là."""

    def __init__(self, d: Donnees):
        self.d = d
        sommes = {n: d.sma(n) for n in (50, 200)}
        self.marques: dict[int, dict[str, np.ndarray]] = {}
        milieu, ecart = d.sma(20), d._ta(talib.STDDEV, d.c, timeperiod=20)
        for s in (1, -1):
            v = d.vue(s)
            marques = {}
            contact = np.zeros(d.n, dtype=bool)
            for z in zones(d):
                if z.role != s:
                    continue
                a, b = z.vu, min(z.fin()[0], d.n)
                bord = s * (z.haut if s == 1 else z.bas)
                fond = s * (z.bas if s == 1 else z.haut)
                contact[a:b] |= (v.bas[a:b] <= bord + 0.3 * d.atr[a:b]) & (v.clo[a:b] > fond)
            marques["sur un support" if s == 1 else "sous une résistance"] = contact
            contact = np.zeros(d.n, dtype=bool)
            for o, ligne, _, appui in droites(d):
                if appui != s:
                    continue
                a, b = o.vu, min(o.fin, d.n)
                y = s * ligne.a(np.arange(a, b))
                contact[a:b] |= (v.bas[a:b] <= y + 0.3 * d.atr[a:b]) & (v.clo[a:b] > y)
            marques["sur une droite montante" if s == 1 else "sous une droite descendante"] = (
                contact
            )
            for n, m in sommes.items():
                y = s * m
                marques[f"sur la moyenne {n}" if s == 1 else f"sous la moyenne {n}"] = (
                    v.bas <= y + 0.2 * d.atr
                ) & (v.clo > y)
            bande = s * milieu - 2 * ecart
            marques["sur la bande basse" if s == 1 else "sur la bande haute"] = v.bas <= bande
            self.marques[s] = marques
        # Mouvement des dix bougies d'avant, en ATR.
        self.elan = np.zeros(d.n)
        if d.n > 12:
            self.elan[11:] = (d.c[10:-1] - d.c[:-11]) / d.atr[11:]
        self.elan = np.nan_to_num(self.elan)

    def autour(self, t: int, s: int) -> list[str]:
        return [nom for nom, marque in self.marques[s].items() if marque[t]]


def lieux(d: Donnees) -> Lieux:
    return d.memo("lieux", lambda: Lieux(d))


def _confirmation(d: Donnees, t: int, s: int, taille: int) -> tuple[list, int, float, float]:
    """Confirmée si une des trois clôtures suivantes dépasse la forme, annulée si elle casse."""
    a = max(0, t - taille + 1)
    v = d.vue(s)
    haut, bas = float(v.haut[a : t + 1].max()), float(v.bas[a : t + 1].min())
    fin = min(t + DUREE, d.n - 1)
    clo = v.clo[t + 1 : fin + 1]
    oui, non = premier(clo > haut, t + 1), premier(clo < bas, t + 1)
    etapes = [(t, "en_formation")]
    if oui is not None and (non is None or oui < non):
        etapes.append((oui, "confirmee"))
        non = premier(v.clo[oui + 1 : fin + 1] < bas, oui + 1)
    if non is not None:
        return [*etapes, (non, "annulee")], non, s * haut, s * bas
    if t + DUREE < d.n:
        etapes.append((t + DUREE, "expiree"))
    return etapes, t + DUREE, s * haut, s * bas


@detecteur("bougie", *_types())
def formes(d: Donnees):
    """Au plus une forme par jour et par sens : la plus complète."""
    if d.n < 15:
        return
    l_ = lieux(d)
    pris: set[tuple[int, int]] = set()
    extreme = {}
    for s in (1, -1):
        bas = d.vue(s).bas
        extreme[s] = -talib.MAX(-bas, timeperiod=12)
    for forme in FORMES:
        valeurs = getattr(talib, forme.fonction)(d.o, d.h, d.l, d.c)
        if forme.cle in ADAPTEES:
            valeurs = np.where(valeurs == 0, _sans_ecart(forme.cle, d.o, d.h, d.l, d.c), valeurs)
        for t in np.flatnonzero(valeurs).tolist():
            # Deux formes n'ont qu'un sens de lecture, quel que soit le signe rendu par TA-Lib.
            s = forme.sens[0] if len(forme.sens) == 1 else int(np.sign(valeurs[t]))
            if (t, s) in pris or np.isnan(d.atr[t]):
                continue
            v = d.vue(s)
            avant = s * l_.elan[t]
            if forme.genre == R:
                # Un retournement exige un mouvement à retourner et un extrême récent.
                fond = v.bas[max(0, t - forme.taille + 1) : t + 1].min()
                if avant > -0.8 or fond > extreme[s][t] + 0.5 * d.atr[t]:
                    continue
            pris.add((t, s))
            autour = l_.autour(t, s)
            contexte = []
            if avant < -0.8:
                contexte.append("après une baisse" if s == 1 else "après une hausse")
            elif avant > 0.8:
                contexte.append("pendant une hausse" if s == 1 else "pendant une baisse")
            contexte += autour[:2]
            etapes, fin, haut, bas = _confirmation(d, t, s, forme.taille)
            volume = d.v[t] / d.volume_moyen[t] if d.volume_moyen[t] > 0 else 1.0
            yield Obs(
                type=cle(forme, s),
                debut=max(0, t - forme.taille + 1),
                vu=t,
                force=borne(
                    0.15
                    + 0.05 * min(forme.taille, 3)
                    + 0.12 * min(len(autour), 3)
                    + 0.1 * borne((volume - 1) / 1.5),
                    0.05,
                    0.75,
                ),
                constat=f"{forme.nom}{' ' if contexte else ''}{', '.join(contexte)}.",
                fin=fin,
                etapes=etapes,
                declencheur=haut,
                invalidation=bas,
                dessins=[Dessin("etiquette", "bougie", t, ((t, bas),), forme.nom)],
            )


@detecteur(
    "bougie",
    (
        "bougie_haussiere_sur_appui",
        "Bougie de retournement sur un appui",
        1,
        "Une forme de bougie haussière tombe juste sur un support, une droite ou une moyenne.",
    ),
    (
        "bougie_baissiere_sous_plafond",
        "Bougie de retournement sous un plafond",
        -1,
        "Une forme de bougie baissière tombe juste sous une résistance, une droite ou une moyenne.",
    ),
    (
        "doji_sur_niveau",
        "Doji sur un niveau",
        0,
        "Une bougie d'hésitation tombe juste sur un niveau important.",
    ),
)
def bougies_au_bon_endroit(d: Donnees):
    """Confirmée seulement : la forme est au bon endroit, puis le cours la valide."""
    if d.n < 15:
        return
    l_ = lieux(d)
    for o in d.memo("formes", lambda: list(formes(d))):
        forme_retournement = o.type in RETOURNEMENTS
        validee = o.etape("confirmee")
        autour = [x for x in l_.autour(o.vu, o.sens) if "bande" not in x]
        if not forme_retournement or validee is None or not autour:
            continue
        s = o.sens
        yield evenement(
            d,
            "bougie_haussiere_sur_appui" if s == 1 else "bougie_baissiere_sous_plafond",
            validee,
            6,
            0.45 + 0.1 * len(autour),
            f"{REGISTRE[o.type].nom.split(' (')[0]} {', '.join(autour)}, puis clôture "
            f"{'au-dessus' if s == 1 else 'au-dessous'} de {prix(o.declencheur)}.",
            debut=o.debut,
            declencheur=o.declencheur,
            invalidation=o.invalidation,
            dessins=[
                Dessin("etiquette", "bougie", validee, ((o.vu, o.invalidation),), "Forme validée")
            ],
        )
    niveaux = {}
    for s in (1, -1):
        noms = [x for x in l_.marques[s] if "support" in x or "résistance" in x or "droite" in x]
        niveaux[s] = {x: l_.marques[s][x] for x in noms}
    doji = talib.CDLDOJI(d.o, d.h, d.l, d.c) != 0
    for t in espacees(np.flatnonzero(doji), 1):
        autour = [x for s in (1, -1) for x, m in niveaux[s].items() if m[t]]
        if autour:
            yield evenement(d, "doji_sur_niveau", t, 3, 0.3, f"Le cours hésite {autour[0]} : doji.")
