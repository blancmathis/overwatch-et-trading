"""Probabilité de hausse à 10 jours : la normale, corrigée par le contexte et les indices.

Règles : PROTOCOLE.md, partie 8. La régression part de la normale connue ce jour-là et
apprend seulement de combien s'en écarter. Chaque écart se lit famille par famille.
"""

import itertools

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.special import expit, logit

from etude import hasard
from etude import reglages as r
from etude.panneau import Panneau

CIBLE = f"hausse_{r.HORIZON}"
CONTEXTE = {
    "regime_haussier": "tendance",
    "regime_baissier": "tendance",
    "ecart_moyenne_50": "tendance",
    "ecart_moyenne_200": "tendance",
    "rendement_5": "elan",
    "rendement_20": "elan",
    "volatilite_20": "volatilite",
    "volatilite_relative": "volatilite",
    "volume_relatif": "volume",
    "marche_ecart_50": "relatif",
    "marche_rendement_20": "relatif",
    "force_contre_btc": "relatif",
}


def _contexte(seg: pd.DataFrame) -> pd.DataFrame:
    """Mesures d'une série, avec le passé seulement. Historique trop court : 0 (neutre)."""
    c = np.log(seg["close"])
    bruit = c.diff().rolling(20).std().clip(lower=1e-4)
    long = c.diff().rolling(100, min_periods=20).std().clip(lower=1e-4)
    volume = np.log1p(seg["volume_usdt"])
    return pd.DataFrame(
        {
            "regime_haussier": (seg["regime"] == "haussier").astype(float),
            "regime_baissier": (seg["regime"] == "baissier").astype(float),
            "ecart_moyenne_50": (c - c.rolling(50).mean()) / (bruit * 50**0.5),
            "ecart_moyenne_200": (c - c.rolling(200).mean()) / (bruit * 200**0.5),
            "rendement_5": c.diff(5) / (bruit * 5**0.5),
            "rendement_20": c.diff(20) / (bruit * 20**0.5),
            "volatilite_20": np.log(bruit),
            "volatilite_relative": np.log(bruit / long),
            "volume_relatif": volume.rolling(5).mean() - volume.rolling(50).mean(),
            "brut_20": c.diff(20),
        },
        index=seg.index,
    )


def entrees(panneau: Panneau) -> tuple[pd.DataFrame, dict[str, str]]:
    """Une ligne par bougie, et la famille de chaque colonne."""
    lignes = panneau.lignes
    x = pd.concat([_contexte(g) for _, g in lignes.groupby(["paire", "segment"])]).sort_index()
    btc = lignes["paire"] == "BTCUSDT"
    marche = x[btc].set_index(lignes.loc[btc, "date"])
    x["marche_ecart_50"] = lignes["date"].map(marche["ecart_moyenne_50"])
    x["marche_rendement_20"] = lignes["date"].map(marche["rendement_20"])
    x["force_contre_btc"] = x["brut_20"] - lignes["date"].map(marche["brut_20"])
    x = x[list(CONTEXTE)].fillna(0.0)
    familles = dict(CONTEXTE)

    fin = lignes.groupby(["paire", "segment"])["ligne"].transform("max").to_numpy()
    indices = {}
    for type_, g in panneau.evenements.groupby("type"):
        colonne = np.zeros(len(lignes))
        depart, force = g["ligne"].to_numpy(), g["force"].to_numpy(dtype=float)
        for age in range(r.DUREE_ACTIVE):
            ici = depart + age
            dedans = ici <= fin[depart]
            valeur = force[dedans] * (1 - age / r.DUREE_ACTIVE)
            np.maximum.at(colonne, ici[dedans], valeur)
        indices[f"indice:{type_}"] = colonne
        familles[f"indice:{type_}"] = g["famille"].iloc[0]
    return pd.concat([x, pd.DataFrame(indices, index=x.index)], axis=1), familles


def normales(cases: pd.DataFrame, y: np.ndarray, w: np.ndarray) -> dict:
    """Part de hausses par paire et régime, ramenée vers celle du régime."""
    d = pd.DataFrame({"paire": cases["paire"], "regime": cases["regime"], "n": w, "s": w * y})
    generale = float(d["s"].sum() / d["n"].sum())
    k = r.POIDS_NORMALE
    regime = d.groupby("regime")[["n", "s"]].sum()
    regime = (regime["s"] + k * generale) / (regime["n"] + k)
    paire = d.groupby(["paire", "regime"])[["n", "s"]].sum()
    attendu = regime.reindex(paire.index.get_level_values("regime")).to_numpy()
    paire = (paire["s"] + k * attendu) / (paire["n"] + k)
    return {
        "generale": generale,
        "regime": regime.to_dict(),
        "paire": {f"{p}|{g}": v for (p, g), v in paire.items()},
    }


def lire_normale(n: dict, cases: pd.DataFrame) -> np.ndarray:
    """Paire inconnue : normale du régime. Régime inconnu : part générale."""
    regime = cases["regime"].map(n["regime"]).fillna(n["generale"])
    return (cases["paire"] + "|" + cases["regime"]).map(n["paire"]).fillna(regime).to_numpy()


def _regression(z, y, w, depart, penalite, tours=8) -> np.ndarray:
    """Newton. Tous les coefficients, constante comprise, sont tirés vers 0, donc la normale."""
    beta = np.zeros(z.shape[1])
    for _ in range(tours):
        p = expit(depart + z @ beta)
        gradient = z.T @ (w * (y - p)) - penalite * beta
        courbure = (z * (w * p * (1 - p))[:, None]).T @ z
        pas = np.linalg.solve(courbure + penalite * np.eye(len(beta)), gradient)
        beta += pas
        if np.abs(pas).max() < 1e-7:
            break
    return beta


def ajuster(x: pd.DataFrame, cases: pd.DataFrame, y, penalite: float, w=None) -> dict:
    w = np.ones(len(y)) if w is None else w
    n = normales(cases, y, w)
    valeurs = x.to_numpy()
    centre = np.average(valeurs, axis=0, weights=w)
    echelle = np.sqrt(np.average((valeurs - centre) ** 2, axis=0, weights=w))
    # Un indice ne dure que 10 jours : on compte ses allumages, pas ses jours actifs.
    rares = [
        c.startswith("indice:") and (valeurs[:, i] > 0).sum() < r.VUS_MIN * r.DUREE_ACTIVE
        for i, c in enumerate(x.columns)
    ]
    garde = (echelle > 1e-9) & ~np.array(rares)
    z = np.zeros_like(valeurs)
    z[:, garde] = np.clip((valeurs[:, garde] - centre[garde]) / echelle[garde], -6, 6)
    z = np.column_stack([np.ones(len(z)), z])
    beta = _regression(z, y, w, logit(lire_normale(n, cases)), penalite)
    return {
        "colonnes": list(x.columns),
        "centre": centre,
        "echelle": np.where(garde, echelle, np.inf),  # colonne ignorée : toujours 0
        "constante": beta[0],
        "coefficients": beta[1:],
        "normales": n,
        "penalite": penalite,
    }


def prevoir(modele: dict, x: pd.DataFrame, cases: pd.DataFrame) -> tuple[np.ndarray, ...]:
    """Probabilité, normale, et contribution de chaque colonne (en log-cote)."""
    z = np.clip((x[modele["colonnes"]].to_numpy() - modele["centre"]) / modele["echelle"], -6, 6)
    contributions = z * modele["coefficients"]
    normale = lire_normale(modele["normales"], cases)
    score = logit(normale) + modele["constante"] + contributions.sum(axis=1)
    return expit(score), normale, contributions


def choisir_penalite(x, cases, y, jour) -> float:
    """Meilleur Brier sur la dernière année du passé disponible, avec purge et embargo."""
    limite = jour.max() - 365
    avant, apres = jour < limite - r.HORIZON - r.EMBARGO, jour >= limite
    if avant.sum() < 500:
        return max(r.PENALITES)
    scores = []
    for penalite in r.PENALITES:
        p = prevoir(ajuster(x[avant], cases[avant], y[avant], penalite), x[apres], cases[apres])[0]
        scores.append(((p - y[apres]) ** 2).mean())
    return r.PENALITES[int(np.argmin(scores))]


def _arbres(x, cases, y, x_test, cases_test) -> np.ndarray:
    from sklearn.ensemble import HistGradientBoostingClassifier

    n = normales(cases, y, np.ones(len(y)))
    modele = HistGradientBoostingClassifier(
        max_depth=3,
        max_iter=150,
        learning_rate=0.03,
        min_samples_leaf=500,
        early_stopping=False,
        random_state=r.GRAINE,
    )
    a = np.column_stack([logit(lire_normale(n, cases)), x.to_numpy()])
    b = np.column_stack([logit(lire_normale(n, cases_test)), x_test.to_numpy()])
    return modele.fit(a, y).predict_proba(b)[:, 1]


def trimestres(lignes: pd.DataFrame) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Début et fin de chaque trimestre, jusqu'à celui du lendemain de la dernière bougie.

    Des données finies le 31 décembre donnent donc déjà le modèle du 1er janvier.
    """
    lendemain = lignes["date"].max() + pd.Timedelta(days=1)
    fin = lendemain + pd.offsets.QuarterBegin(1, startingMonth=1)
    return list(itertools.pairwise(pd.date_range(r.PREMIER_TEST, fin, freq="QS")))


def numero(date) -> int:
    """Numéro de jour, comme la colonne jour du panneau."""
    return (pd.Timestamp(date) - pd.Timestamp("2017-01-01")).days


def _trimestre(x, familles, lignes, y, debut, fin, avec):
    jour = lignes["jour"].to_numpy()
    j0, j1 = numero(debut), numero(fin)
    compte = lignes["comptee"].to_numpy()
    # Résultat connu 10 jours après : purge de 10 jours, puis embargo de 10 jours.
    passe = compte & (jour < j0 - r.HORIZON - r.EMBARGO) & ~np.isnan(y)
    test = compte & (jour >= j0) & (jour < j1)
    if not test.any():
        return None
    xa, ca, ya = x[passe], lignes[passe], y[passe]
    xt, ct = x[test], lignes[test]
    sortie = ct[["ligne", "paire", "date", "jour", "regime"]].copy()
    sortie["reel"] = y[test]
    sortie["generale"] = ya.mean()
    if "regression" in avec:
        penalite = choisir_penalite(xa, ca, ya, jour[passe])
        modele = ajuster(xa, ca, ya, penalite)
        p, normale, contributions = prevoir(modele, xt, ct)
        sortie["regression"], sortie["normale"], sortie["penalite"] = p, normale, penalite
        groupes = pd.Series([familles[c] for c in x.columns])
        sortie["part_constante"] = modele["constante"]
        for famille in sorted(set(groupes)):
            sortie[f"part_{famille}"] = contributions[:, groupes == famille].sum(axis=1)
    else:
        sortie["normale"] = lire_normale(normales(ca, ya, np.ones(len(ya))), ct)
    if "arbres" in avec:
        sortie["arbres"] = _arbres(xa, ca, ya, xt, ct)
    return sortie


def glissant(
    x, familles, lignes, y, avec=("regression", "arbres"), processus=r.PROCESSUS
) -> pd.DataFrame:
    """Réapprend chaque trimestre sur le passé seul, puis prévoit le trimestre suivant."""
    morceaux = Parallel(n_jobs=processus)(
        delayed(_trimestre)(x, familles, lignes, y, a, b, avec) for a, b in trimestres(lignes)
    )
    return pd.concat([m for m in morceaux if m is not None], ignore_index=True)


def _auc(score: np.ndarray, y: np.ndarray) -> tuple[float, np.ndarray]:
    """AUC et contribution de chaque ligne à son erreur (méthode de DeLong)."""
    plus, moins = score[y == 1], score[y == 0]

    def rang(trie, v):
        return (np.searchsorted(trie, v, "left") + np.searchsorted(trie, v, "right")) / 2

    influence = np.empty(len(y))
    influence[y == 1] = rang(np.sort(moins), plus) / len(moins)
    influence[y == 0] = 1 - rang(np.sort(plus), moins) / len(plus)
    auc = influence[y == 1].mean()
    influence -= auc
    influence[y == 1] /= len(plus)
    influence[y == 0] /= len(moins)
    return float(auc), influence


def evaluer(prevision: pd.DataFrame, modele: str, periode=r.CONTROLE, tirages=r.TIRAGES) -> dict:
    """Brier, AUC et calibration sur une période, avec intervalles par blocs de jours."""
    d = prevision[
        prevision["date"].between(*map(pd.Timestamp, periode)) & prevision["reel"].notna()
    ]
    jour = (d["jour"] - d["jour"].min()).to_numpy()
    w = hasard.poids(jour.max() + 1, tirages)
    y, p = d["reel"].to_numpy(), d[modele].to_numpy()
    erreurs = {k: (d[k].to_numpy() - y) ** 2 for k in (modele, "normale", "generale")}
    resultat = {"n": len(d), "jours": len(np.unique(jour)), "hausses": float(y.mean())}
    resultat |= {f"brier_{k}": float(e.mean()) for k, e in erreurs.items()}
    for reference in ("normale", "generale"):
        b = hasard.moyenne(erreurs[reference] - erreurs[modele], jour, w)
        resultat[f"gain_contre_{reference}"] = b["estime"]
        resultat[f"gain_contre_{reference}_ic"] = b["ic"]
    auc, influence = _auc(p, y)
    auc_n, influence_n = _auc(d["normale"].to_numpy(), y)
    resultat["auc"] = auc
    resultat["auc_ic"] = hasard.bilan(auc, hasard.par_jour(jour, influence, w.shape[1]), w)["ic"]
    difference = hasard.par_jour(jour, influence - influence_n, w.shape[1])
    resultat["auc_normale"] = auc_n
    resultat["auc_ecart_ic"] = hasard.bilan(auc - auc_n, difference, w)["ic"]
    resultat["calibration"], resultat["erreur_calibration"] = calibration(p, y, jour, w)
    resultat["bat_la_normale"] = bool(
        resultat["gain_contre_normale_ic"][0] > 0 and resultat["gain_contre_generale_ic"][0] > 0
    )
    return resultat


def calibration(p, y, jour, w, groupes=10) -> tuple[list[dict], float]:
    """Dix groupes de même taille : probabilité annoncée contre part de hausses vue."""
    groupe = pd.qcut(pd.Series(p).rank(method="first"), groupes, labels=False).to_numpy()
    points = []
    for g in range(groupes):
        ici = groupe == g
        b = hasard.moyenne(y[ici], jour[ici], w)
        points.append(
            {"annonce": float(p[ici].mean()), "vu": b["estime"], "ic": b["ic"], "n": int(ici.sum())}
        )
    return points, float(np.mean([abs(q["annonce"] - q["vu"]) for q in points]))


def melanger(lignes: pd.DataFrame, y: np.ndarray, graine: int) -> np.ndarray:
    """Déplace les résultats par blocs de 40 jours, les mêmes pour toutes les paires.

    Un résultat déplacé vers un jour où la paire n'existait pas est perdu (vide).
    """
    alea = np.random.default_rng(graine)
    jour = lignes["jour"].to_numpy()
    utiles = lignes["comptee"].to_numpy() & ~np.isnan(y)
    j0, j1 = jour[utiles].min(), jour[utiles].max()
    blocs = np.array_split(np.arange(j0, j1 + 1), round((j1 - j0 + 1) / r.BLOC))
    source = np.concatenate([blocs[i] for i in alea.permutation(len(blocs))])
    paire, noms = pd.factorize(lignes["paire"])
    table = np.full((len(noms), j1 - j0 + 1), np.nan)
    table[paire[utiles], jour[utiles] - j0] = y[utiles]
    resultat = np.full(len(y), np.nan)
    dans = (jour >= j0) & (jour <= j1)
    resultat[dans] = table[paire[dans], source[jour[dans] - j0] - j0]
    return resultat


def placebo(x, familles, lignes, y, modele: str, repetitions: int, processus=r.PROCESSUS):
    """Gain de Brier au contrôle quand les résultats sont mélangés, puis tout réappris."""

    def un(i):
        faux = melanger(lignes, y, r.GRAINE + i)
        p = glissant(x, familles, lignes, faux, avec=(modele,), processus=1)
        e = evaluer(p, modele, tirages=200)
        return {
            "gain_contre_normale": e["gain_contre_normale"],
            "gain_contre_generale": e["gain_contre_generale"],
            "auc": e["auc"],
        }

    return pd.DataFrame(Parallel(n_jobs=processus)(delayed(un)(i) for i in range(repetitions)))


def modele_au(x, familles, lignes, y, debut, tirages=40) -> dict:
    """Le modèle qui prévoit le trimestre commençant à `debut`, avec de quoi l'expliquer.

    Même passé que `glissant` : purge et embargo compris.
    """
    limite = numero(debut) - r.HORIZON - r.EMBARGO
    passe = lignes["comptee"].to_numpy() & ~np.isnan(y) & (lignes["jour"].to_numpy() < limite)
    xa, ca, ya = x[passe], lignes[passe], y[passe]
    jour = ca["jour"].to_numpy()
    penalite = choisir_penalite(xa, ca, ya, jour)
    modele = ajuster(xa, ca, ya, penalite)
    w = hasard.poids(jour.max() - jour.min() + 1, tirages)[:, jour - jour.min()]
    variantes = [ajuster(xa, ca, ya, penalite, wi.astype(float)) for wi in w]
    return {**modele, "familles": familles, "variantes": variantes}


def expliquer(modele: dict, x: pd.DataFrame, cases: pd.DataFrame) -> list[dict]:
    """Prévision au format du schéma, avec la part de chaque famille, en points de probabilité.

    La somme normale + parts retombe exactement sur la probabilité.
    """
    p, normale, contributions = prevoir(modele, x, cases)
    variantes = np.array([prevoir(v, x, cases)[0] for v in modele["variantes"]])
    bas, haut = np.quantile(variantes, [0.025, 0.975], axis=0)
    familles = np.array([modele["familles"][c] for c in modele["colonnes"]])
    sorties = []
    for i in range(len(p)):
        parts = {f: contributions[i, familles == f].sum() for f in dict.fromkeys(familles)}
        parts["constante"] = modele["constante"]
        total = sum(parts.values())
        pente = (p[i] - normale[i]) / total if abs(total) > 1e-12 else 0.0
        sorties.append(
            {
                "horizon_jours": r.HORIZON,
                "proba_hausse": float(p[i]),
                "normale": float(normale[i]),
                "intervalle": [float(min(bas[i], p[i])), float(max(haut[i], p[i]))],
                "contributions": {f: float(v * pente) for f, v in parts.items()},
            }
        )
    return sorties
