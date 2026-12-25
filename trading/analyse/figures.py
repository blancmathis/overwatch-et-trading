"""Figures : doubles, triples, tête-épaules, triangles, biseaux, drapeaux, tasse, canaux.

Une figure se lit sur les derniers pivots connus. Elle est « en formation » le jour où son
dernier pivot est connu, puis confirmée quand le cours clôture au-delà de sa ligne.
Les figures haussières et baissières sont la même fonction, sur la série retournée.
Les seuils viennent des définitions usuelles ; aucun n'est réglé sur des gains passés.
"""

import numpy as np

from .base import (
    ECHELLES,
    Dessin,
    Donnees,
    Droite,
    Obs,
    Pivot,
    borne,
    detecteur,
    droite,
    evenement,
    horizontale,
    premier,
    prix,
    sans_doublons,
    suivre,
)


def _delais(longueur: int) -> tuple[int, int]:
    """Attente de la cassure, puis suivi après la cassure : à la mesure de la figure."""
    return int(np.clip(0.6 * longueur, 10, 40)), int(np.clip(longueur, 15, 60))


def _figure(
    d: Donnees,
    s: int,
    type_: str,
    debut: int,
    vu: int,
    seuil: Droite,
    invalidation: float,
    objectif: float,
    force: float,
    constat: str,
    dessins: list[Dessin],
    longueur: int,
    pointe: float | None = None,
) -> Obs | None:
    """Assemble une figure décrite dans la vue s, avec son suivi et son trait de cassure."""
    attente, duree = _delais(longueur)
    if pointe is not None:
        attente = _avant_pointe(attente, pointe)
    vie = suivre(d, d.vue(s), vu, seuil, invalidation, objectif, attente, duree)
    if vie is None:
        return None
    etapes, fin = vie
    casse = next((i for i, statut in etapes if statut == "confirmee"), None)
    if casse is not None:
        dessins = [
            *dessins,
            Dessin("etiquette", "cassure", casse, ((casse, s * seuil.a(casse)),), "Cassure"),
            *(
                [
                    Dessin(
                        "segment",
                        "cou",
                        casse,
                        ((vu, s * seuil.a(vu)), (casse, s * seuil.a(casse))),
                    )
                ]
                if casse > vu
                else []
            ),
        ]
    return Obs(
        type=type_,
        debut=debut,
        vu=vu,
        force=borne(force, 0.05, 0.95),
        constat=constat,
        fin=fin,
        etapes=etapes,
        declencheur=s * seuil.a(vu),
        invalidation=s * invalidation,
        objectif=s * objectif,
        dessins=dessins,
    )


def _pointe(debut: float, fin: float, longueur: int) -> float | None:
    """Bougies restantes avant que deux lignes se rejoignent, ou None si elles s'écartent."""
    return fin * longueur / (debut - fin) if fin < debut else None


def _avant_pointe(attente: int, pointe: float) -> int:
    """La figure perd son sens avant la pointe de ses deux lignes."""
    return max(4, min(attente, int(0.8 * pointe)))


def _contour(s: int, pivots, vu: int) -> Dessin:
    return Dessin("polyligne", "contour", vu, tuple((p.i, s * p.y) for p in pivots))


def _objectif(s: int, but: float) -> bool:
    """Un prix visé doit rester positif."""
    return s * but > 0


# --- Doubles, triples, tête-épaules -------------------------------------------------------


@detecteur(
    "figure",
    ("double_creux", "Double creux", 1, "Le cours rebondit deux fois au même prix, comme un W."),
    ("double_sommet", "Double sommet", -1, "Le cours bute deux fois au même prix, comme un M."),
)
def doubles(d: Donnees):
    trouves = []
    for e in range(3):
        for s in (1, -1):
            p = d.pivots_vue(e, s)
            for j in range(3, len(p)):
                h0, l1, h1, l2 = p[j - 3 : j + 1]
                if l2.k != -1 or l2.i - l1.i < 8:
                    continue
                vu, atr = l2.connu, d.atr[l2.connu]
                fond = min(l1.y, l2.y)
                hauteur = h1.y - fond
                ecart = abs(l1.y - l2.y) / hauteur
                # Deux fonds proches, un vrai rebond entre eux, une baisse avant.
                if ecart > 0.2 or hauteur < 3 * atr or h0.y - l1.y < hauteur:
                    continue
                if not _objectif(s, h1.y + hauteur):
                    continue
                sorte, partie = ("creux", "rebondi") if s == 1 else ("sommet", "buté")
                nom = f"double_{sorte}"
                o = _figure(
                    d,
                    s,
                    nom,
                    l1.i,
                    vu,
                    horizontale(h1.y),
                    fond,
                    h1.y + hauteur,
                    0.4
                    + 0.25 * (1 - ecart / 0.2)
                    + 0.2 * borne(hauteur / atr / 10)
                    + 0.1 * borne((h0.y - h1.y) / hauteur),
                    f"Le cours a {partie} deux fois près de {prix(s * fond)}. "
                    f"La figure compte s'il clôture {'au-dessus' if s == 1 else 'au-dessous'} "
                    f"de {prix(s * h1.y)}.",
                    [
                        _contour(s, (h0, l1, h1, l2), vu),
                        Dessin(
                            "segment", "cou", vu, ((l1.i, s * h1.y), (vu, s * h1.y)), "Ligne de cou"
                        ),
                        Dessin(
                            "etiquette", sorte, vu, ((l1.i, s * l1.y),), f"{sorte.capitalize()} 1"
                        ),
                        Dessin(
                            "etiquette", sorte, vu, ((l2.i, s * l2.y),), f"{sorte.capitalize()} 2"
                        ),
                    ],
                    l2.i - l1.i,
                )
                if o:
                    trouves.append(o)
    return sans_doublons(trouves, d)


@detecteur(
    "figure",
    ("triple_creux", "Triple creux", 1, "Le cours rebondit trois fois au même prix."),
    ("triple_sommet", "Triple sommet", -1, "Le cours bute trois fois au même prix."),
    (
        "tete_epaules_inversee",
        "Tête-épaules inversée",
        1,
        "Trois creux, celui du milieu plus bas : la baisse s'épuise.",
    ),
    (
        "tete_epaules",
        "Tête-épaules",
        -1,
        "Trois sommets, celui du milieu plus haut : la hausse s'épuise.",
    ),
)
def triples(d: Donnees):
    trouves = []
    for e in range(3):
        for s in (1, -1):
            p = d.pivots_vue(e, s)
            for j in range(5, len(p)):
                h0, l1, h1, l2, h2, l3 = p[j - 5 : j + 1]
                if l3.k != -1:
                    continue
                vu, atr = l3.connu, d.atr[l3.connu]
                fond, toit = min(l1.y, l2.y, l3.y), max(h1.y, h2.y)
                hauteur = toit - fond
                if hauteur < 3 * atr or l3.i - l1.i < 12 or h0.y < min(h1.y, h2.y):
                    continue
                for o in (
                    _triple(d, s, h0, l1, h1, l2, h2, l3, vu, atr),
                    _tete(d, s, h0, l1, h1, l2, h2, l3, vu, atr),
                ):
                    if o:
                        trouves.append(o)
    return sans_doublons(trouves, d)


def _triple(d, s, h0, l1, h1, l2, h2, l3, vu, atr):
    fonds = (l1.y, l2.y, l3.y)
    fond, toit = min(fonds), max(h1.y, h2.y)
    hauteur = toit - fond
    ecart = (max(fonds) - fond) / hauteur
    if ecart > 0.2 or abs(h1.y - h2.y) > 0.35 * hauteur or not _objectif(s, toit + hauteur):
        return None
    sorte, verbe = ("creux", "rebondi") if s == 1 else ("sommet", "buté")
    return _figure(
        d,
        s,
        f"triple_{sorte}",
        l1.i,
        vu,
        horizontale(toit),
        fond,
        toit + hauteur,
        0.5 + 0.25 * (1 - ecart / 0.2) + 0.2 * borne(hauteur / atr / 10),
        f"Le cours a {verbe} trois fois près de {prix(s * fond)}. La figure compte s'il clôture "
        f"{'au-dessus' if s == 1 else 'au-dessous'} de {prix(s * toit)}.",
        [
            _contour(s, (h0, l1, h1, l2, h2, l3), vu),
            Dessin("segment", "cou", vu, ((l1.i, s * toit), (vu, s * toit)), "Ligne de cou"),
            *(
                Dessin("etiquette", sorte, vu, ((q.i, s * q.y),), f"{sorte.capitalize()} {n}")
                for n, q in enumerate((l1, l2, l3), 1)
            ),
        ],
        l3.i - l1.i,
    )


def _tete(d, s, h0, l1, h1, l2, h2, l3, vu, atr):
    cou = droite((h1.i, h1.y), (h2.i, h2.y))
    hauteur = cou.a(l2.i) - l2.y
    if hauteur < 3 * atr:
        return None
    epaules = (cou.a(l1.i) - l1.y) / hauteur, (cou.a(l3.i) - l3.y) / hauteur
    temps = (l2.i - l1.i) / max(l3.i - l2.i, 1)
    # Épaules nettement moins profondes que la tête, assez semblables, cou peu penché.
    if not all(0.25 <= x <= 0.8 for x in epaules):
        return None
    if abs(epaules[0] - epaules[1]) > 0.35 or not 0.33 <= temps <= 3:
        return None
    if abs(h1.y - h2.y) > 0.25 * hauteur or not _objectif(s, cou.a(vu) + hauteur):
        return None
    sorte = "creux" if s == 1 else "sommets"
    return _figure(
        d,
        s,
        "tete_epaules_inversee" if s == 1 else "tete_epaules",
        l1.i,
        vu,
        cou,
        l3.y,
        cou.a(vu) + hauteur,
        0.5
        + 0.2 * (1 - abs(epaules[0] - epaules[1]) / 0.35)
        + 0.1 * (1 - abs(np.log(temps)) / np.log(3))
        + 0.15 * borne(hauteur / atr / 10),
        f"Trois {sorte}, celui du milieu à {prix(s * l2.y)}, plus {'bas' if s == 1 else 'haut'} que "
        f"les deux autres. La ligne de cou passe vers {prix(s * cou.a(vu))}.",
        [
            _contour(s, (h0, l1, h1, l2, h2, l3), vu),
            Dessin(
                "segment", "cou", vu, ((l1.i, s * cou.a(l1.i)), (vu, s * cou.a(vu))), "Ligne de cou"
            ),
            Dessin("etiquette", "epaule", vu, ((l1.i, s * l1.y),), "Épaule"),
            Dessin("etiquette", "tete", vu, ((l2.i, s * l2.y),), "Tête"),
            Dessin("etiquette", "epaule", vu, ((l3.i, s * l3.y),), "Épaule"),
        ],
        l3.i - l1.i,
    )


# --- Deux lignes : triangles, biseaux, rectangle, élargissement, canaux -------------------


def _bords(pivots) -> tuple[Droite, Droite, float] | None:
    """Ligne du haut, ligne du bas et défaut d'alignement, pour cinq pivots alternés."""
    lignes = {}
    defaut = 0.0
    for k in (1, -1):
        points = [p for p in pivots if p.k == k]
        x = np.array([p.i for p in points], dtype=float)
        y = np.array([p.y for p in points])
        pente = ((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum()
        ligne = Droite(points[0].i, y.mean() + pente * (points[0].i - x.mean()), pente)
        defaut = max(defaut, float(np.abs(y - ligne.a(x)).max()))
        lignes[k] = ligne
    return lignes[1], lignes[-1], defaut


def _classer(dh: float, db: float, reste: float) -> tuple[str, int] | None:
    """Nom et sens d'après la pente des deux bords, en part de la hauteur de départ."""
    if reste < 0.1:
        return None
    if abs(dh) < 0.2 and abs(db) < 0.2:
        return "rectangle", 0
    if abs(dh) < 0.2 and db > 0.3:
        return "triangle_ascendant", 1
    if dh < -0.3 and abs(db) < 0.2:
        return "triangle_descendant", -1
    if dh < -0.2 and db > 0.2:
        return "triangle_symetrique", 0
    if dh > 0.2 and db < -0.2:
        return "elargissement", 0
    if dh > 0.2 and db > 0.2:
        if reste < 0.65:
            return "biseau_montant", -1
        return ("canal_ascendant", 1) if 0.75 <= reste <= 1.33 else None
    if dh < -0.2 and db < -0.2:
        if reste < 0.65:
            return "biseau_descendant", 1
        return ("canal_descendant", -1) if 0.75 <= reste <= 1.33 else None
    return None


TEXTES = {
    "rectangle": "Le cours oscille entre deux bords horizontaux",
    "triangle_ascendant": "Le haut reste plat et les creux montent",
    "triangle_descendant": "Le bas reste plat et les sommets descendent",
    "triangle_symetrique": "Les sommets descendent et les creux montent",
    "elargissement": "Les sommets montent et les creux descendent : le marché hésite",
    "biseau_montant": "Le cours monte entre deux lignes qui se resserrent : la hausse s'essouffle",
    "biseau_descendant": "Le cours descend entre deux lignes qui se resserrent : la baisse s'essouffle",
    "canal_ascendant": "Le cours monte entre deux lignes parallèles",
    "canal_descendant": "Le cours descend entre deux lignes parallèles",
}
SORTIES = {
    "rectangle": ("rectangle_haussier", "rectangle_baissier"),
    "triangle_symetrique": ("triangle_symetrique_haussier", "triangle_symetrique_baissier"),
    "elargissement": ("elargissement_haussier", "elargissement_baissier"),
    "canal_ascendant": ("sortie_canal_haute", "sortie_canal_basse"),
    "canal_descendant": ("sortie_canal_haute", "sortie_canal_basse"),
}


def deux_lignes(d: Donnees) -> list[tuple[Obs, Droite, Droite]]:
    return d.memo("deux_lignes", lambda: _deux_lignes(d))


def _deux_lignes(d: Donnees):
    candidats: list[tuple[Obs, Droite, Droite]] = []
    for e in range(3):
        pivots = d.pivots(e)
        for j in range(4, len(pivots)):
            cinq = pivots[j - 4 : j + 1]
            debut, vu = cinq[0].i, cinq[-1].connu
            atr = d.atr[vu]
            if vu - debut < 15:
                continue
            haut, bas, defaut = _bords(cinq)
            h0, h1 = haut.a(debut) - bas.a(debut), haut.a(vu) - bas.a(vu)
            grand = max(h0, h1)
            if min(h0, h1) <= 0 or grand < 3 * atr or defaut > 0.12 * grand:
                continue
            # Trop longue ou trop haute, une figure en ligne droite ne veut plus rien dire.
            prix_pivots = [p.y for p in cinq]
            if vu - debut > 250 or max(prix_pivots) > 3.5 * min(prix_pivots):
                continue
            if bas.a(vu) < 0.5 * min(prix_pivots):
                continue
            # Les touches sont réparties sur toute la figure, et ne sont pas de simples mèches.
            dates = [p.i for p in cinq] + [vu]
            if max(np.diff(dates)) > 0.45 * (vu - debut):
                continue
            if any(abs(p.y - d.c[p.i]) > 0.6 * (haut.a(p.i) - bas.a(p.i)) for p in cinq):
                continue
            classe = _classer(
                (haut.a(vu) - haut.a(debut)) / h0, (bas.a(vu) - bas.a(debut)) / h0, h1 / h0
            )
            if classe is None:
                continue
            # Avant le dernier pivot, aucune clôture franche hors des bords.
            t = np.arange(debut, cinq[-1].i + 1)
            clo = d.c[t]
            marge = 0.08 * grand
            if (clo > haut.a(t) + marge).any() or (clo < bas.a(t) - marge).any():
                continue
            nom, sens = classe
            o = _suivre_deux_lignes(d, nom, sens, cinq, haut, bas, defaut / grand, ECHELLES[e])
            if o:
                candidats.append((o, haut, bas))
    lignes = {id(o): (h, b) for o, h, b in candidats}
    # Une même zone ne porte qu'une figure à deux lignes de chaque type à la fois.
    return [(o, *lignes[id(o)]) for o in sans_doublons([c[0] for c in candidats], d, 1e9)]


def _suivre_deux_lignes(d, nom, sens, cinq, haut, bas, defaut, echelle):
    debut, vu = cinq[0].i, cinq[-1].connu
    longueur = vu - debut
    attente, _ = _delais(longueur)
    h0, h1 = haut.a(debut) - bas.a(debut), haut.a(vu) - bas.a(vu)
    pointe = _pointe(h0, h1, longueur)
    if pointe is not None:
        attente = _avant_pointe(attente, pointe)
    force = 0.45 + 0.3 * (1 - defaut / 0.12) + 0.2 * borne(max(h0, h1) / d.atr[vu] / 12)
    constat = (
        f"{TEXTES[nom]}, entre {prix(bas.a(vu))} et {prix(haut.a(vu))}{d.mot(" aujourd'hui", '')}."
    )
    # Droite.i est le premier pivot de chaque bord : le trait commence là, pas avant.
    dessins = [
        Dessin("segment", role, vu, ((ligne.i, ligne.y), (vu, ligne.a(vu))), texte)
        for role, ligne, texte in (("haut", haut, NOMS[nom]), ("bas", bas, None))
    ]
    dessins += [Dessin("point", "touche", vu, ((p.i, p.y),), None) for p in cinq]
    if sens and nom not in SORTIES:
        v = d.vue(sens)
        seuil = haut if sens == 1 else Droite(bas.i, -bas.y, -bas.pente)
        oppose = [p for p in cinq if p.k == -sens][-1]
        # Triangle : la hauteur reportée. Biseau : retour au point de départ du biseau.
        if nom.startswith("triangle"):
            but = seuil.a(vu) + h0
        else:
            but = v.haut[debut : vu + 1].max()
        if not _objectif(sens, but) or but <= seuil.a(vu):
            return None
        return _figure(
            d,
            sens,
            nom,
            debut,
            vu,
            seuil,
            sens * oppose.y,
            but,
            force,
            constat,
            dessins,
            longueur,
            pointe,
        )
    # Figure à deux issues : elle s'arrête à la première sortie, d'un côté ou de l'autre.
    marge = 0.1 * d.atr[vu]
    prevue = vu + attente
    fin = min(prevue, d.n - 1)
    t = np.arange(vu, fin + 1)
    dehors = (d.c[t] > haut.a(t) + marge) | (d.c[t] < bas.a(t) - marge)
    sortie = premier(dehors, vu)
    canal = nom.startswith("canal")
    if canal and sortie == vu:
        return None
    etapes = [(vu, "confirmee" if canal else "en_formation")]
    if sortie is not None:
        etapes.append((sortie, "annulee" if canal else "confirmee"))
        fin = sortie
    else:
        fin = prevue
        if fin < d.n:
            etapes.append((fin, "expiree"))
    return Obs(
        type=nom,
        debut=debut,
        vu=vu,
        force=borne(force, 0.05, 0.95),
        constat=constat,
        fin=fin,
        etapes=etapes,
        dessins=dessins,
    )


@detecteur(
    "figure",
    (
        "triangle_ascendant",
        "Triangle ascendant",
        1,
        "Un plafond plat et des creux qui montent : la pression vient d'en bas.",
    ),
    (
        "triangle_descendant",
        "Triangle descendant",
        -1,
        "Un plancher plat et des sommets qui descendent : la pression vient d'en haut.",
    ),
    (
        "triangle_symetrique",
        "Triangle symétrique",
        0,
        "Sommets qui descendent et creux qui montent : le cours se resserre avant de choisir.",
    ),
    (
        "biseau_montant",
        "Biseau montant",
        -1,
        "Le cours monte entre deux lignes qui se rejoignent : la hausse perd de la force.",
    ),
    (
        "biseau_descendant",
        "Biseau descendant",
        1,
        "Le cours descend entre deux lignes qui se rejoignent : la baisse perd de la force.",
    ),
    ("rectangle", "Rectangle", 0, "Le cours va et vient entre un plancher et un plafond plats."),
    (
        "elargissement",
        "Élargissement",
        0,
        "Des sommets plus hauts et des creux plus bas : les écarts grandissent.",
    ),
)
def figures_deux_lignes(d: Donnees):
    for o, *_ in deux_lignes(d):
        if not o.type.startswith("canal"):
            yield o


@detecteur(
    "ligne",
    ("canal_ascendant", "Canal montant", 1, "Le cours monte entre deux lignes parallèles."),
    ("canal_descendant", "Canal descendant", -1, "Le cours descend entre deux lignes parallèles."),
)
def canaux(d: Donnees):
    for o, *_ in deux_lignes(d):
        if o.type.startswith("canal"):
            yield o


NOMS = {
    "rectangle": "Rectangle",
    "triangle_ascendant": "Triangle ascendant",
    "triangle_descendant": "Triangle descendant",
    "triangle_symetrique": "Triangle symétrique",
    "elargissement": "Élargissement",
    "biseau_montant": "Biseau montant",
    "biseau_descendant": "Biseau descendant",
    "canal_ascendant": "Canal montant",
    "canal_descendant": "Canal descendant",
}


def _sorties(d: Donnees, prefixes: tuple[str, ...]):
    """La sortie d'une figure à deux issues est une observation à part, avec son sens."""
    for o, haut, bas in deux_lignes(d):
        if o.type not in SORTIES or not o.type.startswith(prefixes):
            continue
        casse = o.etape("annulee" if o.type.startswith("canal") else "confirmee")
        if casse is None:
            continue
        s = 1 if d.c[casse] > haut.a(casse) else -1
        franchie, autre = (haut, bas) if s == 1 else (bas, haut)
        y = franchie.a(casse)
        hauteur = max(haut.a(o.debut) - bas.a(o.debut), haut.a(o.vu) - bas.a(o.vu))
        but = y + s * hauteur
        nom = SORTIES[o.type][0 if s == 1 else 1]
        milieu = (franchie.a(casse) + autre.a(casse)) / 2
        volume = d.v[casse] / d.volume_moyen[casse] if d.volume_moyen[casse] > 0 else 1.0
        yield evenement(
            d,
            nom,
            casse,
            _delais(o.vu - o.debut)[1],
            o.force - 0.05 + 0.15 * borne((volume - 1) / 1.5),
            f"Le cours sort {'par le haut' if s == 1 else 'par le bas'} : "
            f"{NOMS[o.type].lower()}, bord à {prix(y)}.",
            debut=o.debut,
            declencheur=y,
            invalidation=milieu,
            objectif=but if but > 0 else None,
            dessins=[
                Dessin("segment", role, casse, ((ligne.i, ligne.y), (casse, ligne.a(casse))), None)
                for role, ligne in (("haut", haut), ("bas", bas))
            ]
            + [Dessin("etiquette", "cassure", casse, ((casse, y),), "Sortie")],
        )


@detecteur(
    "figure",
    (
        "triangle_symetrique_haussier",
        "Triangle symétrique cassé vers le haut",
        1,
        "Le cours sort du triangle par le haut.",
    ),
    (
        "triangle_symetrique_baissier",
        "Triangle symétrique cassé vers le bas",
        -1,
        "Le cours sort du triangle par le bas.",
    ),
    (
        "rectangle_haussier",
        "Rectangle cassé vers le haut",
        1,
        "Le cours sort du rectangle par le haut.",
    ),
    (
        "rectangle_baissier",
        "Rectangle cassé vers le bas",
        -1,
        "Le cours sort du rectangle par le bas.",
    ),
    (
        "elargissement_haussier",
        "Élargissement cassé vers le haut",
        1,
        "Le cours sort de l'élargissement par le haut.",
    ),
    (
        "elargissement_baissier",
        "Élargissement cassé vers le bas",
        -1,
        "Le cours sort de l'élargissement par le bas.",
    ),
)
def sorties_figures(d: Donnees):
    yield from _sorties(d, ("triangle", "rectangle", "elargissement"))


@detecteur(
    "ligne",
    (
        "sortie_canal_haute",
        "Sortie d'un canal par le haut",
        1,
        "Le cours quitte son canal par la ligne du haut.",
    ),
    (
        "sortie_canal_basse",
        "Sortie d'un canal par le bas",
        -1,
        "Le cours quitte son canal par la ligne du bas.",
    ),
)
def sorties_canaux(d: Donnees):
    yield from _sorties(d, ("canal",))


# --- Drapeaux, fanions, tasse -------------------------------------------------------------


@detecteur(
    "figure",
    (
        "drapeau_haussier",
        "Drapeau haussier",
        1,
        "Une montée rapide, puis une petite pause qui penche vers le bas.",
    ),
    (
        "drapeau_baissier",
        "Drapeau baissier",
        -1,
        "Une chute rapide, puis une petite pause qui penche vers le haut.",
    ),
    (
        "fanion_haussier",
        "Fanion haussier",
        1,
        "Une montée rapide, puis une petite pause qui se resserre en pointe.",
    ),
    (
        "fanion_baissier",
        "Fanion baissier",
        -1,
        "Une chute rapide, puis une petite pause qui se resserre en pointe.",
    ),
)
def drapeaux(d: Donnees):
    trouves = []
    for e in (0, 1):
        for s in (1, -1):
            v = d.vue(s)
            for haut in d.pivots_vue(e, s):
                if haut.k != 1 or haut.i < 1:
                    continue
                # Le mât part du point le plus bas des 15 bougies d'avant.
                a = max(0, haut.i - 15)
                pied = a + int(v.bas[a : haut.i].argmin())
                mat = haut.y - v.bas[pied]
                if not mat >= 5 * d.atr[pied]:
                    continue
                o = _drapeau(d, s, Pivot(pied, float(v.bas[pied]), -1, haut.connu), haut, mat)
                if o:
                    trouves.append(o)
    return sans_doublons(trouves, d)


def _drapeau(d, s, bas, haut, mat):
    """Première bougie, entre la 7e et la 20e après le mât, où la pause a la bonne forme."""
    v = d.vue(s)
    for vu in range(max(haut.connu, haut.i + 7), min(haut.i + 21, d.n)):
        a = haut.i + 1
        t = np.arange(a, vu + 1)
        h, b, clo = v.haut[a : vu + 1], v.bas[a : vu + 1], v.clo[a : vu + 1]
        if clo.max() > haut.y or b.min() < haut.y - 0.5 * mat:
            return None  # déjà reparti, ou repli trop profond : ce n'est plus une pause
        x = t - t.mean()
        carre = (x**2).sum()
        ph, pb = (x * (h - h.mean())).sum() / carre, (x * (b - b.mean())).sum() / carre
        # Lignes parallèles aux pentes, posées sur les extrêmes.
        ligne_h = Droite(a, float((h - ph * (t - a)).max()), float(ph))
        ligne_b = Droite(a, float((b - pb * (t - a)).min()), float(pb))
        n = vu - a
        e0, e1 = ligne_h.y - ligne_b.y, ligne_h.a(vu) - ligne_b.a(vu)
        if e0 <= 0 or e1 <= 0 or max(e0, e1) > 0.5 * mat:
            continue
        glisse = (ligne_h.a(vu) + ligne_b.a(vu) - ligne_h.y - ligne_b.y) / 2 / mat
        if e1 < 0.6 * e0 and ph < 0 < pb:
            genre, image = "fanion", "se resserre en pointe"
        elif 0.6 <= e1 / e0 <= 1.5 and -0.4 <= glisse <= 0.02 and ph <= 0:
            genre, image = "drapeau", "reste entre deux lignes parallèles"
        else:
            continue
        but = ligne_h.a(vu) + mat
        if not _objectif(s, but):
            return None
        nom = f"{genre}_{'haussier' if s == 1 else 'baissier'}"
        o = _figure(
            d,
            s,
            nom,
            bas.i,
            vu,
            ligne_h,
            haut.y - 0.5 * mat,  # au-delà de la moitié du mât, ce n'est plus une pause
            but,
            0.4
            + 0.25 * borne(mat / d.atr[bas.i] / 10)
            + 0.2 * (1 - (haut.y - b.min()) / mat / 0.5),
            f"Après une {'montée' if s == 1 else 'chute'} rapide de {prix(s * bas.y)} à "
            f"{prix(s * haut.y)}, le cours fait une pause qui {image}.",
            [
                Dessin("segment", "mat", vu, ((bas.i, s * bas.y), (haut.i, s * haut.y)), "Mât"),
                Dessin(
                    "segment",
                    "haut",
                    vu,
                    ((a, s * ligne_h.y), (vu, s * ligne_h.a(vu))),
                    genre.capitalize(),
                ),
                Dessin("segment", "bas", vu, ((a, s * ligne_b.y), (vu, s * ligne_b.a(vu))), None),
            ],
            2 * n,
            _pointe(e0, e1, n),
        )
        if o:
            return o
    return None


@detecteur(
    "figure",
    ("tasse_anse", "Tasse avec anse", 1, "Un long creux arrondi, puis un petit repli : l'anse."),
    (
        "tasse_anse_inversee",
        "Tasse avec anse inversée",
        -1,
        "Un long sommet arrondi, puis un petit rebond : l'anse.",
    ),
)
def tasses(d: Donnees):
    trouves = []
    for e in (0, 1):
        for s in (1, -1):
            v, pivots = d.vue(s), d.pivots_vue(e, s)
            for j in range(3, len(pivots)):
                anse, bord = pivots[j], pivots[j - 1]
                if anse.k != -1:
                    continue
                for q in pivots[j - 3 :: -2]:
                    duree = bord.i - q.i
                    if duree > 200:
                        break
                    if duree < 30:
                        continue
                    o = _tasse(d, s, v, q, bord, anse)
                    if o:
                        trouves.append(o)
                        break
    return sans_doublons(trouves, d)


def _tasse(d, s, v, gauche, droite_, anse):
    vu = anse.connu
    creux = v.bas[gauche.i : droite_.i + 1]
    fond = float(creux.min())
    rebord = min(gauche.y, droite_.y)
    profondeur = rebord - fond
    if profondeur < 5 * d.atr[vu] or abs(gauche.y - droite_.y) > 0.15 * profondeur:
        return None
    # Rien ne dépasse les bords, le fond est au milieu, l'anse est petite et courte.
    if v.clo[gauche.i + 1 : droite_.i].max() > max(gauche.y, droite_.y):
        return None
    place = int(creux.argmin()) / len(creux)
    repli = (droite_.y - anse.y) / profondeur
    duree = droite_.i - gauche.i
    if not 0.25 <= place <= 0.75 or not 0.1 <= repli <= 0.4 or anse.i - droite_.i > 0.4 * duree:
        return None
    # Arrondi : une parabole explique bien les clôtures, et elle est creuse.
    x = np.linspace(-1, 1, duree + 1)
    y = v.clo[gauche.i : droite_.i + 1]
    coefficients = np.polyfit(x, y, 2)
    reste = y - np.polyval(coefficients, x)
    qualite = 1 - reste.var() / y.var() if y.var() > 0 else 0.0
    # Un vrai fond : le cours passe du temps en bas. Une pointe en V n'est pas une tasse.
    temps_au_fond = (y < fond + 0.4 * profondeur).mean()
    if coefficients[0] <= 0 or qualite < 0.6 or temps_au_fond < 0.45:
        return None
    but = rebord + profondeur
    if not _objectif(s, but):
        return None
    pas = max(1, duree // 12)
    arrondi = [
        (gauche.i + k, s * float(np.polyval(coefficients, x[k]))) for k in range(0, duree + 1, pas)
    ]
    return _figure(
        d,
        s,
        "tasse_anse" if s == 1 else "tasse_anse_inversee",
        gauche.i,
        vu,
        horizontale(max(gauche.y, droite_.y)),
        anse.y,
        but,
        0.45 + 0.3 * (qualite - 0.6) / 0.4 + 0.15 * borne(duree / 120),
        f"Le cours a dessiné un arrondi de {duree} bougies, puis un petit "
        f"{'repli' if s == 1 else 'rebond'}. Le bord est vers {prix(s * rebord)}.",
        [
            Dessin("polyligne", "contour", vu, tuple(arrondi), "Tasse"),
            Dessin(
                "polyligne",
                "anse",
                vu,
                ((droite_.i, s * droite_.y), (anse.i, s * anse.y), (vu, d.c[vu])),
                "Anse",
            ),
            Dessin(
                "segment",
                "cou",
                vu,
                ((gauche.i, s * max(gauche.y, droite_.y)), (vu, s * max(gauche.y, droite_.y))),
                "Bord",
            ),
        ],
        duree,
    )
