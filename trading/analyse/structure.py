"""Structure du marché : pivots, sommets et creux, cassures ; et le contexte de chaque bougie."""

import numpy as np
import talib

from .base import (
    SANS_FIN,
    Dessin,
    Donnees,
    Obs,
    bascules,
    borne,
    detecteur,
    evenement,
    premier,
    prix,
)

NOMS_STRUCTURE = {
    1: "creux et sommets montants",
    -1: "creux et sommets descendants",
    0: "pas de direction claire",
}
ECHELLE = 1  # pivots moyens


def etat_structure(d: Donnees) -> np.ndarray:
    """1, -1 ou 0 par bougie, d'après les deux derniers sommets et creux connus.

    Une clôture au-delà du dernier creux (ou sommet) qui tenait la structure la casse.
    """
    return d.memo("structure", lambda: _etat_structure(d))


def _etat_structure(d: Donnees) -> np.ndarray:
    etat = np.zeros(d.n, dtype=int)
    pivots = d.pivots(ECHELLE)
    for j, p in enumerate(pivots):
        fin = pivots[j + 1].connu if j + 1 < len(pivots) else d.n
        if j < 3:
            continue
        s = sens_pivots(pivots[j - 3 : j + 1])
        if not s:
            continue
        # Dernier creux d'une hausse, dernier sommet d'une baisse.
        appui = s * next(q.y for q in (p, pivots[j - 1]) if q.k == -s)
        clo = s * d.c[p.connu : fin]
        casse = premier(clo < appui, p.connu)
        etat[p.connu : fin if casse is None else casse] = s
    return etat


def sens_pivots(quatre) -> int:
    """Quatre pivots alternés : les deux creux et les deux sommets montent, ou descendent."""
    a, b, c, e = (p.y for p in quatre)
    if c > a and e > b:
        return 1
    if c < a and e < b:
        return -1
    return 0


@detecteur(
    "structure",
    ("sommet_majeur", "Sommet important", -1, "Un grand sommet : le cours en est bien redescendu."),
    ("creux_majeur", "Creux important", 1, "Un grand creux : le cours en est bien remonté."),
)
def pivots_majeurs(d: Donnees):
    pivots = d.pivots(2)
    for j, p in enumerate(pivots):
        ampleur = abs(p.y - pivots[j - 1].y) / d.atr[p.connu] if j else 6.0
        nom = "sommet" if p.k == 1 else "creux"
        yield evenement(
            d,
            f"{nom}_majeur",
            p.connu,
            10,
            0.3 + 0.2 * borne(ampleur / 20),
            f"Le cours s'est nettement éloigné de {prix(p.y)} : c'est un {nom} important.",
            debut=p.i,
            invalidation=p.y,
            dessins=[Dessin("point", nom, p.connu, ((p.i, p.y),), f"{nom.capitalize()} important")],
        )


@detecteur(
    "structure",
    (
        "structure_haussiere",
        "La structure devient haussière",
        1,
        "Creux et sommets de plus en plus hauts.",
    ),
    (
        "structure_baissiere",
        "La structure devient baissière",
        -1,
        "Creux et sommets de plus en plus bas.",
    ),
)
def structures(d: Donnees):
    etat = etat_structure(d)
    pivots = d.pivots(ECHELLE)
    for s, nom in ((1, "structure_haussiere"), (-1, "structure_baissiere")):
        for t in bascules(np.concatenate([[False], etat == s])) - 1:
            fin = premier(etat[t:] != s, t)
            connus = [p for p in pivots if p.connu <= t][-4:]
            etapes = [(t, "confirmee")] + ([(fin, "annulee")] if fin is not None else [])
            appui = next(p.y for p in reversed(connus) if p.k == -s)
            mot = "haut" if s == 1 else "bas"
            etiquettes = [
                Dessin(
                    "etiquette",
                    "sommet" if p.k == 1 else "creux",
                    t,
                    ((p.i, p.y),),
                    f"{'Sommet' if p.k == 1 else 'Creux'} plus {mot}",
                )
                for p in connus[2:]
            ]
            yield Obs(
                type=nom,
                debut=connus[0].i,
                vu=int(t),
                force=0.55,
                constat=(
                    f"Les derniers sommets et creux {'montent' if s == 1 else 'descendent'}. "
                    f"Cette lecture tient tant que le cours reste "
                    f"{'au-dessus' if s == 1 else 'au-dessous'} de {prix(appui)}."
                ),
                fin=SANS_FIN if fin is None else fin,
                etapes=etapes,
                invalidation=appui,
                dessins=[
                    Dessin("polyligne", "structure", int(t), tuple((p.i, p.y) for p in connus)),
                    *etiquettes,
                ],
            )


@detecteur(
    "structure",
    (
        "cassure_structure_haussiere",
        "Cassure de structure vers le haut",
        1,
        "Dans une hausse, le cours clôture au-dessus du dernier sommet : la hausse continue.",
    ),
    (
        "cassure_structure_baissiere",
        "Cassure de structure vers le bas",
        -1,
        "Dans une baisse, le cours clôture sous le dernier creux : la baisse continue.",
    ),
    (
        "changement_caractere_haussier",
        "Changement de caractère haussier",
        1,
        "Pour la première fois dans une baisse, le cours dépasse le dernier sommet.",
    ),
    (
        "changement_caractere_baissier",
        "Changement de caractère baissier",
        -1,
        "Pour la première fois dans une hausse, le cours passe sous le dernier creux.",
    ),
)
def cassures_structure(d: Donnees):
    """Chaque sommet ou creux moyen ne peut être cassé qu'une fois."""
    pivots = d.pivots(ECHELLE)
    cassures = []
    for j, p in enumerate(pivots):
        v = d.vue(p.k)
        suivant = pivots[j + 2].connu if j + 2 < len(pivots) else d.n
        t = premier(v.clo[p.connu : suivant] > p.k * p.y, p.connu)
        if t is not None:
            cassures.append((t, j, p))
    tendance = 0
    for t, j, p in sorted(cassures, key=lambda x: (x[0], x[1])):
        s = p.k
        change = tendance == -s
        continue_ = tendance == s
        tendance = s
        if not (change or continue_):
            continue
        genre = "changement_caractere" if change else "cassure_structure"
        appuis = [q for q in pivots[max(0, j - 3) : j + 3] if q.k == -s and q.connu <= t]
        cote = "au-dessus du dernier sommet" if s == 1 else "sous le dernier creux"
        suite = (
            "C'est le premier signe d'un retournement."
            if change
            else f"La {'hausse' if s == 1 else 'baisse'} se prolonge."
        )
        marge = s * (d.c[t] - p.y) / d.atr[t]
        yield evenement(
            d,
            f"{genre}_{'haussier' if s == 1 else 'baissier'}{'' if change else 'e'}",
            t,
            10,
            (0.6 if change else 0.45) + 0.1 * borne(marge),
            f"Clôture {cote}, à {prix(p.y)}. {suite}",
            debut=p.i,
            declencheur=p.y,
            invalidation=appuis[-1].y if appuis else None,
            dessins=[
                Dessin(
                    "segment",
                    "cassure",
                    t,
                    ((p.i, p.y), (t, p.y)),
                    "Changement de caractère" if change else "Cassure de structure",
                )
            ],
        )


# --- Contexte de chaque bougie ----------------------------------------------------------


def regime(d: Donnees) -> np.ndarray:
    """Même règle que user_data/strategies/detection.py : ADX d'au moins 20 et moyenne 50."""
    tendance = d.adx >= 20
    ligne = d.sma(50)
    return np.select([tendance & (d.c > ligne), tendance & (d.c < ligne)], [1, -1], 0)


def rang(x: np.ndarray, fenetre: int = 250, minimum: int = 100) -> np.ndarray:
    """Part des `fenetre` dernières valeurs qui sont inférieures ou égales à celle du jour."""
    n = len(x)
    if n < minimum:
        return np.full(n, np.nan)
    borde = np.concatenate([np.full(fenetre - 1, np.nan), x])
    vues = np.lib.stride_tricks.sliding_window_view(borde, fenetre)
    nombre = (~np.isnan(vues)).sum(axis=1)
    with np.errstate(invalid="ignore"):
        sous = (vues <= x[:, None]).sum(axis=1)
    return np.where((nombre >= minimum) & ~np.isnan(x), sous / np.maximum(nombre, 1), np.nan)


def rang_atr(d: Donnees) -> np.ndarray:
    return d.memo("rang_atr", lambda: rang(d.atr / d.c))


def phases(d: Donnees) -> np.ndarray:
    """Tendance longue (moyenne 200) croisée avec le mouvement court (moyenne 20)."""
    longue = d.sma(200)
    longue = np.where(np.isnan(longue), d.sma(50), longue)
    courte = d.sma(20)
    pente = d.memo("pente20", lambda: talib.MOM(courte, timeperiod=5) if d.n > 6 else courte * 0)
    dessus, monte = d.c > longue, d.c > courte
    plat = (d.adx < 20) & (np.abs(pente) < 0.5 * d.atr)
    phase = np.select(
        [plat, dessus & monte, dessus & ~monte, ~dessus & monte, ~dessus & ~monte],
        [
            "marché sans direction",
            "hausse en cours",
            "repli dans une hausse",
            "rebond dans une baisse",
            "baisse en cours",
        ],
        "",
    ).astype(object)
    phase[np.isnan(longue) | np.isnan(courte)] = None
    return phase
