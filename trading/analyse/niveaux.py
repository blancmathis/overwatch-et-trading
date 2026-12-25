"""Niveaux : zones de support et de résistance, Fibonacci, volume par prix, extrêmes récents."""

from dataclasses import dataclass, field

import numpy as np

from .base import (
    Dessin,
    Donnees,
    Obs,
    avant,
    borne,
    detecteur,
    espacees,
    evenement,
    horizontale,
    premier,
    prix,
)
from .lignes import suites_cassure

SANS_TOUCHE = 120  # une zone oubliée depuis tant de bougies n'est plus suivie
MARGE_CASSURE = 0.5  # en ATR : la clôture doit dépasser le bord de plus que ça pour casser la zone


@dataclass
class Zone:
    vu: int
    bas: float
    haut: float
    role: int  # 1 support, -1 résistance
    touches: list[tuple[int, int, float]]  # (connue, bougie, prix)
    ajouts: list[tuple[int, int, float]] = field(default_factory=list)
    casse: int | None = None
    loin: int | None = None

    @property
    def bord(self) -> float:
        """Le côté que le cours doit franchir pour casser la zone."""
        return self.bas if self.role == 1 else self.haut

    @property
    def derniere(self) -> int:
        return (self.ajouts or self.touches)[-1][0]

    def fin(self) -> tuple[int, str]:
        """Fin connue ou prévue, et le statut qui l'accompagne."""
        candidats = [(self.derniere + SANS_TOUCHE, "expiree")]
        if self.casse is not None:
            candidats.append((self.casse, "annulee"))
        if self.loin is not None:
            candidats.append((self.loin, "expiree"))
        return min(candidats)

    def active(self, t: int) -> bool:
        return self.vu <= t < self.fin()[0]


def zones(d: Donnees) -> list[Zone]:
    return d.memo("zones", lambda: _zones(d))


def _zones(d: Donnees) -> list[Zone]:
    """Au moins trois retournements au même prix font une zone.

    Les pivots sont lus dans l'ordre où ils deviennent connus.
    """
    pivots = sorted({(p.connu, p.i, p.y) for e in (0, 1) for p in d.pivots(e)})
    suivies: list[Zone] = []
    for j, (vu, i, y) in enumerate(pivots):
        atr = d.atr[vu]
        actives = [z for z in suivies if z.active(vu)]
        dedans = [z for z in actives if z.bas - 0.4 * atr <= y <= z.haut + 0.4 * atr]
        if dedans:
            zone = min(dedans, key=lambda z: abs((z.bas + z.haut) / 2 - y))
            if i - (zone.ajouts or zone.touches)[-1][1] >= 5:
                zone.ajouts.append((vu, i, y))
            continue
        voisins = [q for q in pivots[max(0, j - 60) : j] if i - q[1] <= 250]
        proches = [q for q in voisins if abs(q[2] - y) <= 0.6 * atr]
        touches: list[tuple[int, int, float]] = []
        for q in sorted(proches, key=lambda q: q[1]):
            if (not touches or q[1] - touches[-1][1] >= 5) and i - q[1] >= 5:
                touches.append(q)
        if len(touches) < 2 or i - touches[0][1] < 20:
            continue
        touches.append((vu, i, y))
        valeurs = [q[2] for q in touches]
        bas, haut = min(valeurs), max(valeurs)
        milieu = (bas + haut) / 2
        # Une zone que le cours traverse sans arrêt n'arrête rien.
        cote = np.sign(d.c[touches[0][1] : vu + 1] - milieu)
        if (cote[1:] != cote[:-1]).sum() > 2 * len(touches):
            continue
        demi = max((haut - bas) / 2, 0.2 * atr)
        bas, haut = milieu - demi, milieu + demi
        if bas <= d.c[vu] <= haut:
            continue  # le cours est dedans : ni support ni résistance
        role = 1 if d.c[vu] > haut else -1
        if any(z.bas <= haut and z.haut >= bas for z in actives):
            continue
        zone = Zone(vu, bas, haut, role, touches)
        clo = role * d.c[vu:]
        zone.casse = premier(clo < role * zone.bord - MARGE_CASSURE * d.atr[vu:], vu)
        zone.loin = premier(clo > role * milieu + 12 * d.atr[vu:], vu)
        suivies.append(zone)
    return suivies


@detecteur(
    "niveau",
    (
        "support",
        "Support",
        1,
        "Une zone de prix où le cours s'est déjà retourné au moins trois fois, sous le cours actuel.",
    ),
    (
        "resistance",
        "Résistance",
        -1,
        "Une zone de prix où le cours s'est déjà retourné au moins trois fois, au-dessus du cours actuel.",
    ),
)
def zones_prix(d: Donnees):
    for z in zones(d):
        fin, statut = z.fin()
        nom = "support" if z.role == 1 else "resistance"
        etapes = [(z.vu, "confirmee")]
        if fin < d.n:
            etapes.append((fin, statut))
        n = len(z.touches)
        portee = z.touches[-1][1] - z.touches[0][1]
        yield Obs(
            type=nom,
            debut=z.touches[0][1],
            vu=z.vu,
            force=borne(0.35 + 0.12 * (n - 3) + 0.2 * borne(portee / 200), 0.05, 0.95),
            constat=(
                f"Le cours s'est retourné {n} fois entre {prix(z.bas)} et {prix(z.haut)}. "
                f"{d.mot('Ce jour-là, il', 'La bougie')} finit {'au-dessus' if z.role == 1 else 'au-dessous'}."
            ),
            fin=fin,
            etapes=etapes,
            # Au jour de la découverte ; ensuite la limite suit l'ATR du jour, comme dans zones().
            invalidation=z.role * (z.role * z.bord - MARGE_CASSURE * d.atr[z.vu]),
            dessins=[
                Dessin(
                    "zone",
                    nom,
                    z.vu,
                    ((z.touches[0][1], z.bas), (z.vu, z.haut)),
                    "Support" if z.role == 1 else "Résistance",
                ),
                *(Dessin("point", "touche", z.vu, ((i, y),), None) for _, i, y in z.touches),
                *(
                    Dessin("point", "touche", vu, ((i, y),), None)
                    for vu, i, y in z.ajouts
                    if vu < d.n
                ),
            ],
        )


@detecteur(
    "niveau",
    (
        "cassure_resistance",
        "Résistance cassée",
        1,
        "Le cours clôture nettement au-dessus d'une résistance.",
    ),
    ("cassure_support", "Support cassé", -1, "Le cours clôture nettement sous un support."),
    (
        "fausse_cassure_support",
        "Fausse cassure d'un support",
        1,
        "Le cours passe sous le support, puis revient vite au-dessus : piège à vendeurs.",
    ),
    (
        "fausse_cassure_resistance",
        "Fausse cassure d'une résistance",
        -1,
        "Le cours passe au-dessus de la résistance, puis revient vite dessous : piège à acheteurs.",
    ),
    (
        "resistance_devient_support",
        "Une résistance devient un support",
        1,
        "Le cours revient sur l'ancienne résistance, elle le soutient et il repart.",
    ),
    (
        "support_devient_resistance",
        "Un support devient une résistance",
        -1,
        "Le cours revient sous l'ancien support, il le bloque et il rechute.",
    ),
)
def cassures_zones(d: Donnees):
    for z in zones(d):
        fin, statut = z.fin()
        if statut != "annulee" or fin >= d.n:
            continue
        s = -z.role
        ancien, nouveau = ("resistance", "support") if s == 1 else ("support", "resistance")
        noms = {
            "cassure": f"cassure_{ancien}",
            "fausse": f"fausse_cassure_{ancien}",
            "retour": f"{ancien}_devient_{nouveau}",
        }
        bord = z.haut if s == 1 else z.bas
        objet = "la résistance" if s == 1 else "le support"
        yield from suites_cassure(d, horizontale(bord), fin, s, noms, objet)


@detecteur(
    "niveau",
    (
        "rebond_support",
        "Rebond sur un support",
        1,
        "Le cours touche un support connu et repart vers le haut.",
    ),
    (
        "rejet_resistance",
        "Rejet sous une résistance",
        -1,
        "Le cours touche une résistance connue et repart vers le bas.",
    ),
)
def rebonds_zones(d: Donnees):
    for z in zones(d):
        fin = min(z.fin()[0], d.n)
        s, a = z.role, z.vu + 1
        if a >= fin:
            continue
        v = d.vue(s)
        bord = s * (z.haut if s == 1 else z.bas)
        atr = d.atr[a:fin]
        touche = v.bas[a:fin] <= bord + 0.1 * atr
        repart = (v.clo[a:fin] > bord + 0.1 * atr) & (v.clo[a:fin] > s * d.o[a:fin])
        # Le cours venait d'ailleurs : la clôture précédente était au-dessus de la zone.
        venu = v.clo[a - 1 : fin - 1] > bord + 0.5 * atr
        for t in espacees(np.flatnonzero(touche & repart & venu) + a, 8):
            yield evenement(
                d,
                "rebond_support" if s == 1 else "rejet_resistance",
                t,
                8,
                0.5 + 0.05 * (len(z.touches) - 3),
                f"Le cours touche {'le support' if s == 1 else 'la résistance'} vers "
                f"{prix(s * bord)} et clôture {'au-dessus' if s == 1 else 'au-dessous'}.",
                invalidation=(z.bas if s == 1 else z.haut) - s * 0.5 * d.atr[t],
                dessins=[
                    Dessin("segment", "niveau", t, ((t - 20, s * bord), (t, s * bord)), None),
                    Dessin(
                        "etiquette",
                        "rebond",
                        t,
                        ((t, d.l[t] if s == 1 else d.h[t]),),
                        "Rebond" if s == 1 else "Rejet",
                    ),
                ],
            )


@detecteur(
    "niveau",
    (
        "fibonacci_haussier",
        "Repli sur Fibonacci dans une hausse",
        1,
        "Après une forte hausse, le cours rend 38 à 62 % du chemin, zone où il repart souvent selon les traders.",
    ),
    (
        "fibonacci_baissier",
        "Rebond sur Fibonacci dans une baisse",
        -1,
        "Après une forte baisse, le cours reprend 38 à 62 % du chemin, zone où il rechute souvent selon les traders.",
    ),
)
def fibonacci(d: Donnees):
    """En formation : les niveaux sont posés. Confirmée : le cours touche la zone et repart."""
    pivots = d.pivots(1)
    for j in range(1, len(pivots)):
        a, b = pivots[j - 1], pivots[j]
        s, vu = b.k, b.connu
        hauteur = abs(b.y - a.y)
        if hauteur < 8 * d.atr[vu]:
            continue
        v = d.vue(s)
        niveaux = {q: b.y - s * q * hauteur for q in (0.382, 0.5, 0.618, 0.786)}
        prevue = vu + 60
        # Les niveaux sont remplacés dès qu'un nouveau pivot du même côté est connu.
        if j + 2 < len(pivots):
            prevue = min(prevue, pivots[j + 2].connu)
        fin = min(prevue, d.n - 1)
        clo = v.clo[vu : fin + 1]
        fond = np.minimum.accumulate(v.bas[b.i + 1 : fin + 1])[vu - b.i - 1 :]
        signal = premier(
            (fond <= s * niveaux[0.382])
            & (clo > s * niveaux[0.382])
            & (np.concatenate([[False], clo[1:] > clo[:-1]])),
            vu,
        )
        perdu = premier(clo < s * niveaux[0.786], vu)
        if perdu == vu:
            continue
        but = premier(v.haut[vu : fin + 1] >= s * b.y, vu)
        etapes = [(vu, "en_formation")]
        if avant(but, signal) and avant(but, perdu):
            # Reparti sans avoir touché la zone : il n'y a plus de repli à surveiller.
            etapes.append((but, "expiree"))
            fin = but
        elif avant(signal, perdu):
            etapes.append((signal, "confirmee"))
        else:
            but = None
        if fin == but and etapes[-1][1] == "expiree":
            pass
        elif perdu is not None and (but is None or perdu <= but):
            etapes.append((perdu, "annulee"))
            fin = perdu
        elif but is not None:
            etapes.append((but, "atteinte"))
            fin = but
        else:
            fin = prevue
            if fin < d.n:
                etapes.append((fin, "expiree"))
        mot = "hausse" if s == 1 else "baisse"
        yield Obs(
            type="fibonacci_haussier" if s == 1 else "fibonacci_baissier",
            debut=a.i,
            vu=vu,
            force=borne(0.3 + 0.015 * hauteur / d.atr[vu], 0.05, 0.6),
            constat=(
                f"Après une {mot} de {prix(a.y)} à {prix(b.y)}, la zone de repli surveillée va de "
                f"{prix(niveaux[0.382])} à {prix(niveaux[0.618])}."
            ),
            fin=fin,
            etapes=etapes,
            declencheur=niveaux[0.382],
            invalidation=niveaux[0.786],
            objectif=b.y,
            dessins=[
                Dessin("segment", "jambe", vu, ((a.i, a.y), (b.i, b.y)), None),
                *(
                    Dessin(
                        "segment",
                        "fibonacci",
                        vu,
                        ((b.i, y), (vu, y)),
                        f"{100 * q:.1f} %".replace(".", ","),
                    )
                    for q, y in niveaux.items()
                ),
            ],
        )


def prix_plus_echange(d: Donnees, fenetre: int = 150, pas: int = 5, cases: int = 40) -> np.ndarray:
    """Prix autour duquel il s'est échangé le plus de volume sur les 150 dernières bougies."""

    def calcul():
        resultat = np.full(d.n, np.nan)
        typique = (d.h + d.l + d.c) / 3
        # Recalcul toutes les 5 bougies, à des positions fixes depuis le début de la série.
        for t in range(fenetre - 1, d.n, pas):
            x, w = typique[t - fenetre + 1 : t + 1], d.v[t - fenetre + 1 : t + 1]
            bas, haut = x.min(), x.max()
            if haut <= bas:
                continue
            rang = np.minimum(((x - bas) / (haut - bas) * cases).astype(int), cases - 1)
            volume = np.bincount(rang, weights=w, minlength=cases)
            # Lissage sur trois cases : une seule bougie énorme ne suffit pas.
            volume = np.convolve(volume, [0.5, 1, 0.5], mode="same")
            resultat[t : t + pas] = bas + (volume.argmax() + 0.5) * (haut - bas) / cases
        return resultat

    return d.memo("poc", calcul)


@detecteur(
    "niveau",
    (
        "retour_prix_echange_haussier",
        "Retour au-dessus du prix le plus échangé",
        1,
        "Le cours repasse au-dessus du prix où il s'est échangé le plus de volume.",
    ),
    (
        "retour_prix_echange_baissier",
        "Retour sous le prix le plus échangé",
        -1,
        "Le cours repasse sous le prix où il s'est échangé le plus de volume.",
    ),
)
def profil_volume(d: Donnees):
    poc = prix_plus_echange(d)
    for s, nom in ((1, "retour_prix_echange_haussier"), (-1, "retour_prix_echange_baissier")):
        dessus = np.where(np.isnan(poc), 0, (s * d.c > s * poc + 0.25 * d.atr).astype(int))
        dessous = np.where(np.isnan(poc), 0, (s * d.c < s * poc).astype(int))
        cumul = np.concatenate([[0], np.cumsum(dessous)])
        avant = np.zeros(d.n, dtype=int)
        if d.n > 10:
            avant[10:] = cumul[10:-1] - cumul[:-11]
        # Le prix le plus échangé peut sauter : la veille doit être sous sa valeur du jour.
        veille = np.concatenate([[False], s * d.c[:-1] < s * poc[1:]])
        for t in espacees(np.flatnonzero((dessus == 1) & (avant >= 9) & veille), 10):
            yield evenement(
                d,
                nom,
                t,
                8,
                0.4,
                f"Clôture {'au-dessus' if s == 1 else 'au-dessous'} de {prix(poc[t])}, le prix le "
                f"plus échangé des 150 dernières bougies.",
                declencheur=poc[t],
                dessins=[
                    Dessin(
                        "segment",
                        "volume_prix",
                        t,
                        ((max(0, t - 60), poc[t]), (t, poc[t])),
                        "Prix le plus échangé",
                    )
                ],
            )


@detecteur(
    "niveau",
    (
        "plus_haut_20",
        "Nouveau plus haut de 20 bougies",
        1,
        "La clôture dépasse tous les prix des 20 bougies précédentes.",
    ),
    (
        "plus_bas_20",
        "Nouveau plus bas de 20 bougies",
        -1,
        "La clôture passe sous tous les prix des 20 bougies précédentes.",
    ),
    (
        "plus_haut_100",
        "Nouveau plus haut de 100 bougies",
        1,
        "La clôture dépasse tous les prix des 100 bougies précédentes.",
    ),
    (
        "plus_bas_100",
        "Nouveau plus bas de 100 bougies",
        -1,
        "La clôture passe sous tous les prix des 100 bougies précédentes.",
    ),
    (
        "record_historique",
        "Nouveau record historique",
        1,
        "La clôture dépasse tous les prix connus, au moins 200 bougies en arrière.",
    ),
)
def extremes(d: Donnees):
    def cassures(s: int, n: int | None):
        haut = d.vue(s).haut
        if n is None:
            borne_ = np.maximum.accumulate(haut)
            borne_ = np.concatenate([np.full(200, np.inf), borne_[199:-1]])[: d.n]
        else:
            borne_ = np.full(d.n, np.inf)
            if d.n > n:
                vues = np.lib.stride_tricks.sliding_window_view(haut, n)
                borne_[n:] = vues[:-1].max(axis=1)
        return np.flatnonzero(d.vue(s).clo > borne_), borne_

    pris: set[tuple[int, int]] = set()
    for type_, s, n, ecart, force in (
        ("record_historique", 1, None, 30, 0.65),
        ("plus_haut_100", 1, 100, 25, 0.55),
        ("plus_bas_100", -1, 100, 25, 0.55),
        ("plus_haut_20", 1, 20, 10, 0.35),
        ("plus_bas_20", -1, 20, 10, 0.35),
    ):
        positions, limites = cassures(s, n)
        for t in espacees(positions, ecart):
            if (t, s) in pris:
                continue  # le plus grand extrême suffit
            pris.add((t, s))
            y = s * limites[t]
            depuis = t - (n or 60)
            quoi = "de tout l'historique" if n is None else f"des {n} bougies précédentes"
            yield evenement(
                d,
                type_,
                t,
                8,
                force,
                f"Clôture {'au-dessus du plus haut' if s == 1 else 'sous le plus bas'} {quoi}, "
                f"à {prix(y)}.",
                declencheur=y,
                dessins=[Dessin("segment", "extreme", t, ((max(0, depuis), y), (t, y)), None)],
            )
