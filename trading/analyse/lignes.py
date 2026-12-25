"""Droites de tendance, et ce qui suit la cassure d'une ligne ou d'un niveau."""

import numpy as np

from .base import (
    Dessin,
    Donnees,
    Droite,
    Obs,
    borne,
    detecteur,
    droite,
    evenement,
    premier,
    prix,
)

DUREE_MAX = 200


def _trait(ligne: Droite, t: int) -> Dessin:
    """Les 40 dernières bougies de la ligne : assez pour voir ce qui est franchi."""
    a = max(ligne.i, t - 40)
    return Dessin("segment", "ligne", t, ((a, ligne.a(a)), (t, ligne.a(t))), None)


def suites_cassure(d: Donnees, ligne: Droite, b: int, s: int, noms: dict[str, str], objet: str):
    """Cassure à la bougie b dans le sens s, puis fausse cassure ou retour sur la ligne.

    `noms` donne le type de chaque suite. Les trois évènements ont chacun leur date.
    """
    v = d.vue(s)
    y = ligne.a(b)
    cote = "au-dessus" if s == 1 else "au-dessous"
    de = f"de {objet}".replace("de le ", "du ")
    marge = s * (d.c[b] - y) / d.atr[b]
    volume = d.v[b] / d.volume_moyen[b] if d.volume_moyen[b] > 0 else 1.0
    yield evenement(
        d,
        noms["cassure"],
        b,
        12,
        0.4 + 0.15 * borne(marge / 2) + 0.2 * borne((volume - 1) / 1.5),
        f"Clôture nettement {cote} {de}, vers {prix(y)}.",
        declencheur=y,
        invalidation=y - s * 0.75 * d.atr[b],
        dessins=[_trait(ligne, b), Dessin("etiquette", "cassure", b, ((b, y),), "Cassure")],
    )
    fin = min(b + 25, d.n - 1)
    t = np.arange(b + 1, fin + 1)
    if not len(t):
        return
    clo, contact, atr = v.clo[b + 1 : fin + 1], v.bas[b + 1 : fin + 1], d.atr[b + 1 : fin + 1]
    niveau = s * ligne.a(t)
    rentre = premier(clo < niveau - 0.25 * atr, b + 1)
    if rentre is not None and rentre <= b + 4:
        extreme = s * v.haut[b : rentre + 1].max()
        yield evenement(
            d,
            noms["fausse"],
            rentre,
            10,
            0.6,
            f"Le cours a passé {objet}, puis est revenu de l'autre côté "
            f"en {rentre - b} bougie{'s' if rentre - b > 1 else ''}. C'est un piège.",
            debut=b,
            invalidation=extreme,
            dessins=[
                _trait(ligne, rentre),
                Dessin(
                    "etiquette", "piege", rentre, ((rentre, ligne.a(rentre)),), "Fausse cassure"
                ),
            ],
        )
        return
    # Retour : le cours s'est d'abord éloigné, revient toucher la ligne et repart. Il n'est lu
    # qu'une fois passé le délai de la fausse cassure : avant, on ne sait pas encore trancher.
    loin = np.maximum.accumulate(v.haut[b : fin + 1])[:-1] >= niveau + 1.0 * atr
    precedente = v.clo[b:fin]
    retour = premier(
        (t > b + 4)
        & loin
        & (contact <= niveau + 0.25 * atr)
        & (clo > niveau + 0.1 * atr)
        & (clo > precedente),
        b + 1,
    )
    if retour is not None and (rentre is None or retour < rentre):
        y = ligne.a(retour)
        yield evenement(
            d,
            noms["retour"],
            retour,
            12,
            0.6,
            f"Après la cassure, le cours revient toucher {objet}, vers {prix(y)}, et repart "
            f"{'vers le haut' if s == 1 else 'vers le bas'}. La ligne a changé de rôle.",
            debut=b,
            invalidation=y - s * 0.75 * d.atr[retour],
            dessins=[
                _trait(ligne, retour),
                Dessin("point", "retour", retour, ((retour, y),), "Retour sur la ligne"),
            ],
        )


def droites(d: Donnees) -> list[tuple[Obs, Droite, int | None, int]]:
    """Droites suivies : observation, droite, bougie de cassure (ou None), sens de l'appui."""
    return d.memo("droites", lambda: [x for s in (1, -1) for x in _droites(d, s)])


def _droites(d: Donnees, s: int):
    """Dans la vue, une droite qui monte et passe sous au moins trois creux."""
    v = d.vue(s)
    creux = sorted({(p.connu, p.i, p.y) for e in (0, 1) for p in d.pivots_vue(e, s) if p.k == -1})
    suivies = []
    for j, (vu, ic, yc) in enumerate(creux):
        connus = list({(i, y) for _, i, y in creux[max(0, j - 14) : j] if i < ic})
        connus.sort()
        ligne, points = _meilleure(d, v, connus, (ic, yc), vu)
        if ligne is None:
            continue
        atr = d.atr[vu]
        # Déjà suivie : une droite active presque confondue.
        if any(
            o.fin >= vu
            and abs(s * autre.a(vu) - ligne.a(vu)) < 1.0 * atr
            and abs(s * autre.a(vu - 30) - ligne.a(vu - 30)) < 1.5 * atr
            for o, autre, _, _ in suivies
        ):
            continue
        portee = ic - points[0][0]
        limite = min(vu + min(max(60, portee), DUREE_MAX), d.n - 1)
        t = np.arange(vu, limite + 1)
        niveau = ligne.a(t)
        clo, amplitude = v.clo[vu : limite + 1], d.atr[vu : limite + 1]
        casse = premier(clo < niveau - 0.5 * amplitude, vu)
        if casse == vu:
            continue
        loin = premier(clo > niveau + 12 * amplitude, vu)
        prevue = vu + min(max(60, portee), DUREE_MAX)
        etapes = [(vu, "confirmee")]
        if casse is not None and (loin is None or casse < loin):
            fin = casse
            etapes.append((casse, "annulee"))
        else:
            casse = None
            fin = prevue if loin is None else loin
            if fin < d.n:
                etapes.append((fin, "expiree"))
        reel = Droite(ligne.i, s * ligne.y, s * ligne.pente)
        n = len(points)
        nom = "creux" if s == 1 else "sommets"
        dessins = [
            Dessin(
                "demi_droite",
                "support" if s == 1 else "resistance",
                vu,
                ((points[0][0], reel.a(points[0][0])), (vu, reel.a(vu))),
                f"Droite {'montante' if s == 1 else 'descendante'}",
            )
        ]
        dessins += [Dessin("point", "touche", vu, ((i, s * y),), None) for i, y in points]
        # Les touches suivantes s'ajoutent le jour où elles sont connues.
        dessins += [
            Dessin("point", "touche", connu, ((i, s * y),), None)
            for connu, i, y in creux[j + 1 :]
            if connu <= min(fin, d.n - 1) and i > ic and abs(y - ligne.a(i)) <= 0.5 * d.atr[connu]
        ]
        suivies.append(
            (
                Obs(
                    type="droite_haussiere" if s == 1 else "droite_baissiere",
                    debut=points[0][0],
                    vu=vu,
                    force=borne(0.3 + 0.12 * (n - 3) + 0.25 * borne(portee / 150), 0.05, 0.95),
                    constat=(
                        f"{n} {nom} s'alignent sur une droite qui "
                        f"{'monte' if s == 1 else 'descend'}. Elle passe vers {prix(reel.a(vu))}."
                    ),
                    fin=fin,
                    etapes=etapes,
                    invalidation=reel.a(vu) - s * 0.5 * atr,
                    dessins=dessins,
                ),
                reel,
                casse,
                s,
            )
        )
    return suivies


def _meilleure(d: Donnees, v, connus, dernier, vu):
    """La droite qui touche le plus de creux, sans clôture franche au-dessous."""
    ic, yc = dernier
    atr = d.atr[vu]
    meilleure, touches, note = None, [], 0.0
    for a in range(len(connus)):
        ia, ya = connus[a]
        # Assez longue et assez pentue pour être une tendance.
        if ic - ia < 15 or yc - ya < 1.5 * atr or max(yc / ya, ya / yc) > 4:
            continue
        ligne = droite((ia, ya), (ic, yc))
        points = [(ia, ya)]
        for i, y in connus[a + 1 :]:
            if i - points[-1][0] >= 5 and ic - i >= 5 and abs(y - ligne.a(i)) <= 0.4 * atr:
                points.append((i, y))
        points.append((ic, yc))
        if len(points) < 3:
            continue
        t = np.arange(ia, vu + 1)
        ecart = v.clo[ia : vu + 1] - ligne.a(t)
        if ecart.min() < -0.3 * atr:
            continue
        essai = len(points) + (ic - ia) / 100
        if essai > note:
            meilleure, touches, note = ligne, points, essai
    return meilleure, touches


@detecteur(
    "ligne",
    (
        "droite_haussiere",
        "Droite de tendance montante",
        1,
        "Au moins trois creux alignés sur une droite qui monte : elle soutient le cours.",
    ),
    (
        "droite_baissiere",
        "Droite de tendance descendante",
        -1,
        "Au moins trois sommets alignés sur une droite qui descend : elle freine le cours.",
    ),
)
def droites_tendance(d: Donnees):
    for o, *_ in droites(d):
        yield o


@detecteur(
    "ligne",
    (
        "cassure_ligne_haussiere",
        "Cassure d'une droite descendante",
        1,
        "Le cours clôture nettement au-dessus d'une droite descendante.",
    ),
    (
        "cassure_ligne_baissiere",
        "Cassure d'une droite montante",
        -1,
        "Le cours clôture nettement sous une droite montante.",
    ),
    (
        "fausse_cassure_ligne_haussiere",
        "Fausse cassure d'une droite montante",
        1,
        "Le cours passe sous la droite, puis revient vite au-dessus : piège à vendeurs.",
    ),
    (
        "fausse_cassure_ligne_baissiere",
        "Fausse cassure d'une droite descendante",
        -1,
        "Le cours passe au-dessus de la droite, puis revient vite dessous : piège à acheteurs.",
    ),
    (
        "retour_ligne_haussier",
        "Retour réussi sur une droite cassée vers le haut",
        1,
        "Après la cassure, le cours revient toucher la droite et remonte.",
    ),
    (
        "retour_ligne_baissier",
        "Retour réussi sur une droite cassée vers le bas",
        -1,
        "Après la cassure, le cours revient toucher la droite et redescend.",
    ),
)
def cassures_lignes(d: Donnees):
    for _, ligne, casse, appui in droites(d):
        if casse is None:
            continue
        s = -appui
        fin, inverse = ("haussier", "baissier") if s == 1 else ("baissier", "haussier")
        noms = {
            "cassure": f"cassure_ligne_{fin}e",
            "fausse": f"fausse_cassure_ligne_{inverse}e",
            "retour": f"retour_ligne_{fin}",
        }
        objet = f"la droite {'descendante' if s == 1 else 'montante'}"
        yield from suites_cassure(d, ligne, casse, s, noms, objet)
