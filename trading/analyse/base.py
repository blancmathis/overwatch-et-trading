"""Briques communes : données préparées, pivots, observations, suivi et registre.

Règle absolue : ce qui est connu à la bougie t ne dépend que des bougies 0 à t.
Un détecteur peut parcourir toute la série, mais chaque date qu'il écrit (`vu`, étape,
`depuis` d'un dessin) est la bougie où l'information existait déjà. Les textes, la force et
les niveaux d'une observation sont fixés à `vu` et ne changent plus.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import cached_property
from typing import NamedTuple

import numpy as np
import pandas as pd
import talib

FAMILLES = (
    "structure",
    "tendance",
    "niveau",
    "ligne",
    "figure",
    "bougie",
    "elan",
    "volatilite",
    "volume",
    "unites",
    "relatif",
)
# Un pivot est retenu quand le cours s'en est éloigné de tant d'ATR.
ECHELLES = (2.0, 3.5, 6.0)
# Position de fin d'une observation qui dure jusqu'à sa cassure, sans date prévue.
SANS_FIN = 10**9


# --- Registre ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Type:
    type: str
    famille: str
    nom: str
    sens: int
    explication: str


REGISTRE: dict[str, Type] = {}
DETECTEURS: list[Callable] = []


def detecteur(famille: str, *types: tuple[str, str, int, str]):
    """Déclare une fonction et les types qu'elle peut produire : (type, nom, sens, explication)."""
    if famille not in FAMILLES:
        raise ValueError(f"famille inconnue : {famille}")

    def declarer(fonction):
        for cle, nom, sens, explication in types:
            if cle in REGISTRE:
                raise ValueError(f"type déclaré deux fois : {cle}")
            REGISTRE[cle] = Type(cle, famille, nom, sens, explication)
        DETECTEURS.append(fonction)
        return fonction

    return declarer


# --- Observations -----------------------------------------------------------------------


class Dessin(NamedTuple):
    forme: str
    role: str
    depuis: int
    points: tuple[tuple[int, float], ...]
    texte: str | None = None


@dataclass(slots=True)
class Obs:
    """Une situation reconnue. Les dates sont des positions de bougie.

    `fin` : dernière étape si l'observation est terminée, sinon sa date d'expiration prévue.
    """

    type: str
    debut: int
    vu: int
    force: float
    constat: str
    fin: int
    etapes: list[tuple[int, str]]
    declencheur: float | None = None
    invalidation: float | None = None
    objectif: float | None = None
    dessins: list[Dessin] = field(default_factory=list)
    titre: str | None = None  # remplace le nom du type quand il serait faux ce jour-là

    @property
    def sens(self) -> int:
        return REGISTRE[self.type].sens

    @property
    def nom(self) -> str:
        return self.titre or REGISTRE[self.type].nom

    def etape(self, statut: str) -> int | None:
        return next((i for i, s in self.etapes if s == statut), None)


def borne(x: float, bas: float = 0.0, haut: float = 1.0) -> float:
    return float(min(max(x, bas), haut))


def nombre(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def prix(x: float) -> str:
    """43 000 ; 512,4 ; 0,0834 — assez de chiffres pour lire, pas plus."""
    a = abs(x)
    if a >= 1000:
        return f"{x:,.0f}".replace(",", " ")
    decimales = 1 if a >= 100 else 2 if a >= 1 else 4 if a >= 0.01 else 8
    texte = f"{x:.{decimales}f}"
    return texte.replace(".", ",")


# --- Pivots -----------------------------------------------------------------------------


class Pivot(NamedTuple):
    i: int  # bougie de l'extrême
    y: float  # son prix
    k: int  # 1 sommet, -1 creux
    connu: int  # bougie où le retournement est assez grand pour le savoir


def zigzag(haut: np.ndarray, bas: np.ndarray, atr: np.ndarray, seuil: float) -> list[Pivot]:
    """Sommets et creux alternés. Une seule passe, de gauche à droite : rien n'est révisé."""
    pivots: list[Pivot] = []
    valides = np.flatnonzero(~np.isnan(atr))
    if not len(valides):
        return pivots
    h, b, a = haut.tolist(), bas.tolist(), (atr * seuil).tolist()
    depart = int(valides[0])
    ih = ib = depart
    sens = 0  # sens de la jambe en cours
    for t in range(depart + 1, len(h)):
        if sens >= 0 and h[t] > h[ih]:
            ih = t
        elif sens >= 0 and b[t] <= h[ih] - a[t]:
            # Le premier pivot ne compte que si un vrai mouvement le précède dans la série.
            if sens or min(b[: ih + 1]) <= h[ih] - a[t]:
                pivots.append(Pivot(ih, h[ih], 1, t))
            sens = -1
            ib = min(range(ih + 1, t + 1), key=b.__getitem__)
            continue
        if sens <= 0 and b[t] < b[ib]:
            ib = t
        elif sens <= 0 and h[t] >= b[ib] + a[t]:
            if sens or max(h[: ib + 1]) >= b[ib] + a[t]:
                pivots.append(Pivot(ib, b[ib], -1, t))
            sens = 1
            ih = min(range(ib + 1, t + 1), key=lambda i: -h[i])
    return pivots


# --- Données préparées ------------------------------------------------------------------


class Vue(NamedTuple):
    """La même série, à l'endroit (s=1) ou retournée (s=-1) : un sommet devient un creux."""

    s: int
    haut: np.ndarray
    bas: np.ndarray
    clo: np.ndarray


class Donnees:
    def __init__(self, df: pd.DataFrame, reference=None, inferieure=None):
        manquantes = {"date", "open", "high", "low", "close", "volume"} - set(df.columns)
        if manquantes:
            raise ValueError(f"colonnes manquantes : {sorted(manquantes)}")
        self.date = pd.DatetimeIndex(pd.to_datetime(df["date"], utc=True))
        if not (self.date.is_monotonic_increasing and self.date.is_unique):
            raise ValueError("les dates doivent être croissantes et uniques")
        self.o, self.h, self.l, self.c, self.v = (
            df[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close", "volume")
        )
        self.n = len(df)
        self.reference, self.inferieure = reference, inferieure
        self.pas = duree_bougie(self.date)
        self._pivots: dict[int, list[Pivot]] = {}
        self._cache: dict[str, object] = {}

    # Indicateurs : TA-Lib avance de gauche à droite, donc couper la fin ne change pas le début.
    @cached_property
    def atr(self) -> np.ndarray:
        atr = self._ta(talib.ATR, self.h, self.l, self.c, timeperiod=14)
        # Une série plate n'a pas d'échelle : rien ne peut y être mesuré.
        return np.where(atr > 0, atr, np.nan)

    def _ta(self, fonction, *series, **options):
        if self.n < 2:
            return np.full(self.n, np.nan)
        return fonction(*series, **options)

    def _ta_multi(self, fonction, sorties: int, *series, **options):
        if self.n < 2:
            return tuple(np.full(self.n, np.nan) for _ in range(sorties))
        return fonction(*series, **options)

    def sma(self, n: int) -> np.ndarray:
        return self.memo(f"sma{n}", lambda: self._ta(talib.SMA, self.c, timeperiod=n))

    @cached_property
    def adx(self):
        return self._ta(talib.ADX, self.h, self.l, self.c, timeperiod=14)

    @cached_property
    def rsi(self):
        return self._ta(talib.RSI, self.c, timeperiod=14)

    @cached_property
    def volume_moyen(self):
        """Moyenne des 20 bougies précédentes, sans la bougie du jour."""
        moyenne = self._ta(talib.SMA, self.v, timeperiod=20)
        return np.concatenate([[np.nan], moyenne[:-1]])[: self.n]

    def memo(self, cle: str, calcul: Callable):
        if cle not in self._cache:
            self._cache[cle] = calcul()
        return self._cache[cle]

    def pivots(self, echelle: int) -> list[Pivot]:
        if echelle not in self._pivots:
            self._pivots[echelle] = zigzag(self.h, self.l, self.atr, ECHELLES[echelle])
        return self._pivots[echelle]

    def vue(self, s: int) -> Vue:
        if s == 1:
            return Vue(1, self.h, self.l, self.c)
        return self.memo("vue-1", lambda: Vue(-1, -self.l, -self.h, -self.c))

    def pivots_vue(self, echelle: int, s: int) -> list[Pivot]:
        if s == 1:
            return self.pivots(echelle)
        return self.memo(
            f"pv{echelle}",
            lambda: [Pivot(p.i, -p.y, -p.k, p.connu) for p in self.pivots(echelle)],
        )

    def mot(self, jour: str, bougie: str) -> str:
        """Le mot juste : un graphique de 15 minutes ne parle pas de jours."""
        return jour if self.pas == pd.Timedelta("1D") else bougie

    def jour(self, i: int) -> str:
        """Date ISO d'une bougie ; au-delà de la dernière, la date attendue."""
        if i < self.n:
            d = self.date[i]
        else:
            d = self.date[-1] + (i - self.n + 1) * self.pas
        return d.strftime("%Y-%m-%d" if self.pas >= pd.Timedelta("1D") else "%Y-%m-%dT%H:%MZ")


def duree_bougie(dates: pd.DatetimeIndex) -> pd.Timedelta:
    """Écart le plus courant entre deux bougies (1 jour s'il n'y en a pas assez)."""
    if len(dates) < 3:
        return pd.Timedelta("1D")
    # Les premières bougies suffisent, et le résultat ne change pas quand la série s'allonge.
    return pd.Series(dates[:50]).diff().median()


# --- Recherche et suivi -----------------------------------------------------------------


class Droite(NamedTuple):
    i: int
    y: float
    pente: float

    def a(self, t):
        return self.y + self.pente * (t - self.i)


def droite(p, q) -> Droite:
    """Droite qui passe par deux points (position, prix)."""
    return Droite(p[0], p[1], (q[1] - p[1]) / (q[0] - p[0]))


def horizontale(y: float) -> Droite:
    return Droite(0, y, 0.0)


def premier(condition: np.ndarray, decalage: int) -> int | None:
    """Position du premier vrai, ou None."""
    if not len(condition):
        return None
    k = int(condition.argmax())
    return decalage + k if condition[k] else None


def avant(a: int | None, b: int | None) -> bool:
    """a existe et arrive strictement avant b."""
    return a is not None and (b is None or a < b)


def suivre(
    d: Donnees,
    v: Vue,
    vu: int,
    seuil: Droite,
    invalidation: float,
    objectif: float | None,
    attente: int,
    duree: int,
) -> tuple[list[tuple[int, str]], int] | None:
    """Vie d'une figure, dans le repère de la vue (la figure y est toujours haussière).

    En formation à `vu` ; confirmée à la première clôture au-delà du seuil ; annulée à la
    première clôture au-delà de l'invalidation ; atteinte quand l'objectif est touché ; sinon
    expirée. Rend None si, à `vu`, la figure est déjà annulée ou déjà à mi-chemin du but.
    """
    clo = v.clo
    if clo[vu] < invalidation:
        return None
    if objectif is not None and clo[vu] > (seuil.a(vu) + objectif) / 2:
        return None
    etapes = [(vu, "en_formation")]
    fin = min(vu + attente, d.n - 1)
    t = np.arange(vu, fin + 1)
    casse = premier(clo[vu : fin + 1] > seuil.a(t), vu)
    perdu = premier(clo[vu : fin + 1] < invalidation, vu)
    if not avant(casse, perdu):
        if perdu is not None:
            return [*etapes, (perdu, "annulee")], perdu
        if vu + attente < d.n:
            return [*etapes, (vu + attente, "expiree")], vu + attente
        return etapes, vu + attente
    etapes.append((casse, "confirmee"))
    return terminer(d, v, etapes, casse, invalidation, objectif, duree)


def terminer(d, v, etapes, depart, invalidation, objectif, duree):
    """Après la confirmation : objectif touché, annulation ou fin du délai."""
    fin = min(depart + duree, d.n - 1)
    but = None
    if objectif is not None:
        but = premier(v.haut[depart : fin + 1] >= objectif, depart)
    perdu = None
    if invalidation is not None:
        perdu = premier(v.clo[depart : fin + 1] < invalidation, depart)
    if perdu is not None and (but is None or perdu <= but):
        return [*etapes, (perdu, "annulee")], perdu
    if but is not None:
        return [*etapes, (but, "atteinte")], but
    if depart + duree < d.n:
        return [*etapes, (depart + duree, "expiree")], depart + duree
    return etapes, depart + duree


def evenement(
    d: Donnees,
    type_: str,
    t: int,
    duree: int,
    force: float,
    constat: str,
    *,
    debut: int | None = None,
    dessins: Iterable[Dessin] | None = None,
    invalidation: float | None = None,
    objectif: float | None = None,
    declencheur: float | None = None,
) -> Obs:
    """Un fait daté : confirmé tout de suite, puis suivi pendant `duree` bougies."""
    sens = REGISTRE[type_].sens
    etapes = [(t, "confirmee")]
    if sens:
        etapes, fin = terminer(
            d,
            d.vue(sens),
            etapes,
            t,
            None if invalidation is None else sens * invalidation,
            None if objectif is None else sens * objectif,
            duree,
        )
    else:
        fin = t + duree
        if fin < d.n:
            etapes.append((fin, "expiree"))
    if dessins is None:
        y = d.l[t] if sens > 0 else d.h[t]
        dessins = [Dessin("etiquette", "signal", t, ((t, y),), REGISTRE[type_].nom)]
    return Obs(
        type=type_,
        debut=t if debut is None else debut,
        vu=t,
        force=borne(force, 0.05, 0.95),
        constat=constat,
        fin=fin,
        etapes=etapes,
        declencheur=declencheur,
        invalidation=invalidation,
        objectif=objectif,
        dessins=list(dessins),
    )


def bascules(etat: np.ndarray) -> np.ndarray:
    """Positions où une condition devient vraie."""
    etat = np.asarray(etat, dtype=bool)
    return np.flatnonzero(etat[1:] & ~etat[:-1]) + 1


def espacees(positions: Iterable[int], ecart: int) -> list[int]:
    """Garde la première, puis ignore les répétitions trop proches."""
    gardees: list[int] = []
    for t in positions:
        if not gardees or t - gardees[-1] >= ecart:
            gardees.append(int(t))
    return gardees


def sans_doublons(observations: Iterable[Obs], d: Donnees, marge_atr: float = 1.0) -> list[Obs]:
    """Écarte une figure déjà suivie : même type, encore active, même déclencheur.

    La comparaison ne regarde que les figures vues avant ou le même jour, et leur état ce jour-là.
    """
    ordre = sorted(observations, key=lambda o: (o.vu, o.debut, -o.force))
    gardees: list[Obs] = []
    actives: dict[str, list[Obs]] = {}
    for o in ordre:
        vivantes = [a for a in actives.get(o.type, ()) if a.fin >= o.vu]
        marge = marge_atr * d.atr[o.vu]
        double = any(
            a.declencheur is None
            or o.declencheur is None
            or abs(a.declencheur - o.declencheur) <= marge
            or a.debut == o.debut
            for a in vivantes
        )
        if not double:
            gardees.append(o)
            vivantes.append(o)
        actives[o.type] = vivantes
    return gardees
