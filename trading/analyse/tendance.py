"""Tendance : moyennes mobiles, ADX, Supertrend, Ichimoku, canal de régression."""

import numpy as np
import talib

from .base import Dessin, Donnees, bascules, borne, detecteur, espacees, evenement, prix


def paires(positifs: np.ndarray):
    """Passages au-dessus (1) et au-dessous (-1), sans les zones où la comparaison est vide."""
    return ((1, bascules(positifs > 0)), (-1, bascules(positifs < 0)))


def confirme(signe: np.ndarray, n: int) -> np.ndarray:
    """Signe tenu depuis n bougies de suite, sinon le dernier signe tenu. Évite les allers-retours."""
    resultat = np.zeros(len(signe))
    dernier = compte = courant = 0
    for t, s in enumerate(np.nan_to_num(signe).tolist()):
        compte = compte + 1 if s == courant else 1
        courant = s
        if s and compte >= n:
            dernier = s
        resultat[t] = dernier
    return resultat


@detecteur(
    "tendance",
    (
        "croisement_dore",
        "Croisement doré",
        1,
        "La moyenne des 50 dernières bougies passe au-dessus de celle des 200.",
    ),
    (
        "croisement_mort",
        "Croisement de la mort",
        -1,
        "La moyenne des 50 dernières bougies passe sous celle des 200.",
    ),
    (
        "croisement_20_50_haussier",
        "La moyenne 20 passe au-dessus de la 50",
        1,
        "Le mouvement court repart.",
    ),
    (
        "croisement_20_50_baissier",
        "La moyenne 20 passe sous la 50",
        -1,
        "Le mouvement court faiblit.",
    ),
)
def croisements(d: Donnees):
    for rapide, lente, noms, force, duree in (
        (50, 200, {1: "croisement_dore", -1: "croisement_mort"}, 0.6, 15),
        (20, 50, {1: "croisement_20_50_haussier", -1: "croisement_20_50_baissier"}, 0.4, 8),
    ):
        a, b = d.sma(rapide), d.sma(lente)
        for s, positions in paires(np.sign(a - b)):
            for t in positions:
                if np.isnan(b[t - 1]):
                    continue  # première valeur de la moyenne : ce n'est pas un croisement
                yield evenement(
                    d,
                    noms[s],
                    int(t),
                    duree,
                    force,
                    f"La moyenne {rapide} passe {'au-dessus' if s == 1 else 'au-dessous'} "
                    f"de la moyenne {lente}, vers {prix(b[t])}.",
                    dessins=[Dessin("point", "croisement", int(t), ((int(t), a[t]),), None)],
                )


@detecteur(
    "tendance",
    (
        "passage_moyenne_200_haussier",
        "Le cours passe au-dessus de la moyenne 200",
        1,
        "Le cours repasse au-dessus de sa moyenne longue et y reste trois bougies.",
    ),
    (
        "passage_moyenne_200_baissier",
        "Le cours passe sous la moyenne 200",
        -1,
        "Le cours repasse sous sa moyenne longue et y reste trois bougies.",
    ),
    (
        "moyenne_200_monte",
        "La moyenne 200 se remet à monter",
        1,
        "La tendance longue change de pente vers le haut.",
    ),
    (
        "moyenne_200_baisse",
        "La moyenne 200 se met à baisser",
        -1,
        "La tendance longue change de pente vers le bas.",
    ),
    (
        "moyennes_alignees_haussier",
        "Les moyennes se rangent pour la hausse",
        1,
        "Moyenne 20 au-dessus de la 50, elle-même au-dessus de la 200.",
    ),
    (
        "moyennes_alignees_baissier",
        "Les moyennes se rangent pour la baisse",
        -1,
        "Moyenne 20 sous la 50, elle-même sous la 200.",
    ),
)
def moyenne_longue(d: Donnees):
    m20, m50, m200 = d.sma(20), d.sma(50), d.sma(200)
    vide = np.isnan(m200)
    cote = confirme(np.where(vide, 0, np.sign(d.c - m200)), 3)
    pente = np.full(d.n, np.nan)
    pente[20:] = (m200[20:] - m200[:-20]) / d.atr[20:]
    pente = np.where(np.abs(pente) > 0.3, np.sign(pente), 0)
    sens_pente = confirme(pente, 3)
    range_ = np.where((m20 > m50) & (m50 > m200), 1, np.where((m20 < m50) & (m50 < m200), -1, 0))
    # Le jour où les moyennes passent d'un ordre à l'autre, le dernier ordre tenu trois jours est
    # encore l'ancien. Le score le compte ainsi depuis le début : la règle reste, le texte le dit.
    ordre = confirme(range_, 3) * (range_ != 0)
    for s in (1, -1):
        fin = "haussier" if s == 1 else "baissier"
        cote_texte = "au-dessus" if s == 1 else "au-dessous"
        for t in bascules(cote == s):
            if (cote[:t] == -s).any():
                yield evenement(
                    d,
                    f"passage_moyenne_200_{fin}",
                    int(t),
                    12,
                    0.55,
                    f"Trois clôtures {cote_texte} de la moyenne 200, à {prix(m200[t])}.",
                    declencheur=m200[t],
                    dessins=[Dessin("point", "passage", int(t), ((int(t), m200[t]),), None)],
                )
        for t in bascules(sens_pente == s):
            if (sens_pente[:t] == -s).any():
                yield evenement(
                    d,
                    "moyenne_200_monte" if s == 1 else "moyenne_200_baisse",
                    int(t),
                    15,
                    0.45,
                    f"Sur 20 bougies, la moyenne 200 {'monte' if s == 1 else 'baisse'} de nouveau.",
                    dessins=[
                        Dessin(
                            "segment",
                            "pente",
                            int(t),
                            ((int(t) - 20, m200[t - 20]), (int(t), m200[t])),
                        )
                    ],
                )
        voulu, inverse = ("hausse", "baisse") if s == 1 else ("baisse", "hausse")
        for t in espacees(bascules(ordre == s), 20):
            o = evenement(
                d,
                f"moyennes_alignees_{fin}",
                t,
                10,
                0.45,
                f"Les moyennes 20, 50 et 200 sont rangées dans l'ordre d'une {voulu}.",
                dessins=[Dessin("point", "alignement", t, ((t, m20[t]),), None)],
            )
            if range_[t] != s:
                o.titre = f"Moyennes : {inverse} pas encore confirmée"
                o.constat = (
                    f"Les moyennes 20, 50 et 200 passent dans l'ordre d'une {inverse}. Il faut trois "
                    f"{d.mot('jours', 'bougies')} pour le confirmer : "
                    f"{d.mot('ce jour-là', 'ici')}, la règle compte encore l'ordre d'une {voulu}."
                )
            yield o


@detecteur(
    "tendance",
    (
        "rebond_moyenne",
        "Rebond sur une moyenne",
        1,
        "Dans une hausse, le cours touche sa moyenne puis repart.",
    ),
    (
        "rejet_moyenne",
        "Rejet sous une moyenne",
        -1,
        "Dans une baisse, le cours touche sa moyenne puis retombe.",
    ),
)
def rebonds_moyennes(d: Donnees):
    for s, nom in ((1, "rebond_moyenne"), (-1, "rejet_moyenne")):
        v = d.vue(s)
        candidats: list[tuple[int, int]] = []
        for periode in (200, 50):
            m = s * d.sma(periode)
            if d.n <= 10:
                continue
            avant = np.zeros(d.n, dtype=bool)
            # Les dix clôtures précédentes tenaient du bon côté : c'est un retour, pas du bruit.
            tenue = (v.clo > m).astype(float)
            cumul = np.concatenate([[0.0], np.cumsum(tenue)])
            avant[10:] = cumul[10:-1] - cumul[:-11] >= 9
            monte = np.zeros(d.n, dtype=bool)
            monte[10:] = m[10:] > m[:-10]
            corps = np.zeros(d.n, dtype=bool)
            corps[1:] = (v.clo[1:] > v.clo[:-1]) & (s * d.o[1:] < v.clo[1:])
            touche = v.bas <= m + 0.15 * d.atr
            signal = avant & monte & touche & corps & (v.clo > m + 0.15 * d.atr)
            candidats += [(t, periode) for t in espacees(np.flatnonzero(signal), 10)]
        vus = set()
        for t, periode in candidats:
            if t in vus:
                continue
            vus.add(t)
            y = d.sma(periode)[t]
            yield evenement(
                d,
                nom,
                t,
                6,
                0.55 if periode == 200 else 0.45,
                f"Le cours touche sa moyenne {periode}, vers {prix(y)}, puis "
                f"{'remonte' if s == 1 else 'redescend'}.",
                invalidation=y - s * d.atr[t],
                dessins=[Dessin("point", "rebond", t, ((t, y),), f"Moyenne {periode} tenue")],
            )


@detecteur(
    "tendance",
    (
        "adx_hausse",
        "La tendance haussière prend de la force",
        1,
        "L'ADX, qui mesure la force d'une tendance, dépasse 25 pendant une hausse.",
    ),
    (
        "adx_baisse",
        "La tendance baissière prend de la force",
        -1,
        "L'ADX, qui mesure la force d'une tendance, dépasse 25 pendant une baisse.",
    ),
    (
        "adx_essoufflement",
        "La tendance s'essouffle",
        0,
        "L'ADX se retourne au-dessus de 40 : la tendance perd de sa force.",
    ),
)
def force_tendance(d: Donnees):
    plus = d._ta(talib.PLUS_DI, d.h, d.l, d.c, timeperiod=14)
    moins = d._ta(talib.MINUS_DI, d.h, d.l, d.c, timeperiod=14)
    adx = d.adx
    for t in espacees(bascules(adx > 25), 10):
        if np.isnan(adx[t - 1]):
            continue
        s = 1 if plus[t] > moins[t] else -1
        yield evenement(
            d,
            "adx_hausse" if s == 1 else "adx_baisse",
            t,
            8,
            0.4,
            f"L'ADX passe 25 : la {'hausse' if s == 1 else 'baisse'} devient une vraie tendance.",
        )
    tombe = np.zeros(d.n, dtype=bool)
    tombe[3:] = (adx[2:-1] > 40) & (adx[3:] < adx[2:-1]) & (adx[2:-1] < adx[1:-2])
    for t in espacees(np.flatnonzero(tombe), 15):
        yield evenement(
            d,
            "adx_essoufflement",
            t,
            5,
            0.3,
            f"L'ADX baisse depuis un niveau élevé ({adx[t]:.0f}) : le mouvement ralentit.",
        )


def supertrend(d: Donnees, periode: int = 10, facteur: float = 3.0):
    return d.memo("supertrend", lambda: _supertrend(d, periode, facteur))


def _supertrend(d: Donnees, periode: int, facteur: float):
    """Ligne d'arrêt qui suit le cours à 3 ATR et change de côté quand elle est franchie."""
    ligne, sens = np.full(d.n, np.nan), np.zeros(d.n)
    atr = d._ta(talib.ATR, d.h, d.l, d.c, timeperiod=periode)
    milieu = (d.h + d.l) / 2
    haut, bas, cote = np.inf, -np.inf, 1
    for t in np.flatnonzero(~np.isnan(atr)):
        nouveau_haut, nouveau_bas = milieu[t] + facteur * atr[t], milieu[t] - facteur * atr[t]
        haut = nouveau_haut if nouveau_haut < haut or d.c[t - 1] > haut else haut
        bas = nouveau_bas if nouveau_bas > bas or d.c[t - 1] < bas else bas
        if cote == 1 and d.c[t] < bas:
            cote = -1
        elif cote == -1 and d.c[t] > haut:
            cote = 1
        ligne[t], sens[t] = (bas if cote == 1 else haut), cote
    return ligne, sens


@detecteur(
    "tendance",
    (
        "supertrend_haussier",
        "Le Supertrend passe à la hausse",
        1,
        "Le cours franchit vers le haut une ligne d'arrêt placée à 3 fois l'amplitude habituelle.",
    ),
    (
        "supertrend_baissier",
        "Le Supertrend passe à la baisse",
        -1,
        "Le cours franchit vers le bas une ligne d'arrêt placée à 3 fois l'amplitude habituelle.",
    ),
)
def bascule_supertrend(d: Donnees):
    ligne, sens = supertrend(d)
    for s, nom in ((1, "supertrend_haussier"), (-1, "supertrend_baissier")):
        for t in bascules(sens == s):
            if sens[t - 1] == 0:
                continue
            yield evenement(
                d,
                nom,
                int(t),
                10,
                0.45,
                f"Le Supertrend passe à la {'hausse' if s == 1 else 'baisse'}. "
                f"Sa ligne d'arrêt est à {prix(ligne[t])}.",
                invalidation=ligne[t],
            )


def ichimoku(d: Donnees):
    """Tenkan, Kijun et nuage. Le nuage du jour vient des valeurs d'il y a 26 bougies."""

    def milieu(n):
        return (d._ta(talib.MAX, d.h, timeperiod=n) + d._ta(talib.MIN, d.l, timeperiod=n)) / 2

    def calcul():
        tenkan, kijun, longue = milieu(9), milieu(26), milieu(52)
        vide = np.full(min(26, d.n), np.nan)
        a = np.concatenate([vide, ((tenkan + kijun) / 2)[:-26]])[: d.n]
        b = np.concatenate([vide, longue[:-26]])[: d.n]
        return tenkan, kijun, a, b

    return d.memo("ichimoku", calcul)


@detecteur(
    "tendance",
    (
        "ichimoku_sortie_haute",
        "Sortie du nuage par le haut",
        1,
        "Le cours passe au-dessus du nuage d'Ichimoku et y reste deux bougies.",
    ),
    (
        "ichimoku_sortie_basse",
        "Sortie du nuage par le bas",
        -1,
        "Le cours passe sous le nuage d'Ichimoku et y reste deux bougies.",
    ),
    (
        "ichimoku_croisement_haussier",
        "Croisement Ichimoku haussier",
        1,
        "La ligne rapide d'Ichimoku passe au-dessus de la lente, au-dessus du nuage.",
    ),
    (
        "ichimoku_croisement_baissier",
        "Croisement Ichimoku baissier",
        -1,
        "La ligne rapide d'Ichimoku passe sous la lente, sous le nuage.",
    ),
)
def nuage(d: Donnees):
    tenkan, kijun, a, b = ichimoku(d)
    haut, bas = np.fmax(a, b), np.fmin(a, b)
    haut[np.isnan(a) | np.isnan(b)] = np.nan
    bas[np.isnan(haut)] = np.nan
    cote = confirme(np.where(d.c > haut, 1, np.where(d.c < bas, -1, 0)), 2)
    for s in (1, -1):
        for t in espacees(bascules(cote == s), 10):
            if cote[t - 1] == 0:
                continue
            bord = haut[t] if s == 1 else bas[t]
            yield evenement(
                d,
                "ichimoku_sortie_haute" if s == 1 else "ichimoku_sortie_basse",
                t,
                10,
                0.45,
                f"Deux clôtures {'au-dessus' if s == 1 else 'au-dessous'} du nuage, "
                f"dont le bord est à {prix(bord)}.",
                declencheur=bord,
                dessins=[Dessin("point", "nuage", t, ((t, bord),), None)],
            )
        ecart = s * (tenkan - kijun)
        hors = d.c > haut if s == 1 else d.c < bas
        for t in espacees(bascules(ecart > 0), 10):
            if hors[t] and not np.isnan(ecart[t - 1]):
                yield evenement(
                    d,
                    "ichimoku_croisement_haussier" if s == 1 else "ichimoku_croisement_baissier",
                    t,
                    8,
                    0.35,
                    f"La ligne rapide passe {'au-dessus' if s == 1 else 'au-dessous'} de la lente, "
                    f"du bon côté du nuage.",
                )


def regression(d: Donnees, n: int = 100):
    """Droite moyenne des n dernières clôtures : fin, pente, écart type, qualité (0 à 1)."""

    def calcul():
        if d.n < n:
            vide = np.full(d.n, np.nan)
            return vide, vide, vide, vide
        fin = talib.LINEARREG(d.c, timeperiod=n)
        pente = talib.LINEARREG_SLOPE(d.c, timeperiod=n)
        variance = talib.VAR(d.c, timeperiod=n)
        expliquee = pente**2 * (n * n - 1) / 12
        reste = np.sqrt(np.maximum(variance - expliquee, 0))
        with np.errstate(invalid="ignore", divide="ignore"):
            qualite = np.where(variance > 0, expliquee / variance, 0.0)
        return fin, pente, reste, np.where(np.isnan(variance), np.nan, qualite)

    return d.memo("regression", calcul)


@detecteur(
    "tendance",
    (
        "canal_regression_haussier",
        "Une hausse régulière se dessine",
        1,
        "Les 100 dernières clôtures suivent de près une droite qui monte.",
    ),
    (
        "canal_regression_baissier",
        "Une baisse régulière se dessine",
        -1,
        "Les 100 dernières clôtures suivent de près une droite qui descend.",
    ),
)
def canal_regression(d: Donnees, n: int = 100):
    fin, pente, reste, qualite = regression(d, n)
    for s, nom in ((1, "canal_regression_haussier"), (-1, "canal_regression_baissier")):
        arme = True
        bon = np.nan_to_num(qualite) * (np.sign(pente) == s)
        for t in np.flatnonzero((bon >= 0.75) | (bon < 0.5)).tolist():
            if bon[t] < 0.5:
                arme = True
            elif arme:
                arme = False
                debut = t - n + 1
                depart = fin[t] - pente[t] * (n - 1)
                traits = [
                    Dessin(
                        "segment",
                        role,
                        t,
                        ((debut, depart + e * reste[t]), (t, fin[t] + e * reste[t])),
                        texte,
                    )
                    for e, role, texte in (
                        (2, "haut", "Canal de régression"),
                        (0, "milieu", None),
                        (-2, "bas", None),
                    )
                ]
                yield evenement(
                    d,
                    nom,
                    t,
                    20,
                    0.3 + 0.3 * borne((qualite[t] - 0.75) / 0.2),
                    f"Sur {n} bougies, le cours {'monte' if s == 1 else 'baisse'} de façon régulière.",
                    debut=debut,
                    invalidation=fin[t] - s * 3 * reste[t],
                    dessins=traits,
                )
