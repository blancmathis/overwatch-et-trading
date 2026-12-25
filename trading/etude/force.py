"""Force du mouvement : amplitude des 10 prochains jours. Règles : PROTOCOLE.md, partie 11.

Tout est en logarithme. Le modèle HAR part de quatre mesures passées de l'agitation. Il doit
battre trois références : l'habitude de la paire, la volatilité à 20 jours et l'EWMA.
"""

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from etude import confluence, hasard
from etude import reglages as r

CIBLES = ("ecart_type", "etendue")
MESURES = ("mesure_1", "mesure_5", "mesure_20", "mesure_100")
REFERENCES = ("habitude", "volatilite_20", "ewma")
NOMS_RANG = ("calme", "normal", "agité")


def _journal(x) -> np.ndarray:
    return np.log(np.maximum(x, r.PLANCHER))


def _futur(serie: pd.Series, operation: str) -> pd.Series:
    """Opération sur les bougies t+1 à t+10. Moins de 5 bougies restantes : vide."""
    fenetre = serie[::-1].rolling(r.HORIZON, min_periods=r.BARRES_MIN)
    return getattr(fenetre, operation)()[::-1].shift(-1)


def _serie(seg: pd.DataFrame, fin_etude: pd.Timestamp) -> pd.DataFrame:
    """Mesures passées et cibles futures d'une série, ramenées à 10 jours."""
    h = r.HORIZON
    c = np.log(seg["close"])
    carre = c.diff() ** 2
    parkinson = np.log(seg["high"] / seg["low"]) / (2 * np.log(2) ** 0.5)
    f = pd.DataFrame(index=seg.index)
    f["mesure_1"] = _journal(parkinson * h**0.5)
    for n, minimum in ((5, 5), (20, 20), (100, 20)):
        f[f"mesure_{n}"] = _journal((h * carre.rolling(n, min_periods=minimum).mean()) ** 0.5)
    f["volatilite_20"] = f["mesure_20"]
    f["ewma"] = _journal((h * carre.ewm(alpha=1 - r.LAMBDA, min_periods=20).mean()) ** 0.5)
    f["cible_ecart_type"] = _journal((h * _futur(carre, "mean")) ** 0.5)
    f["cible_etendue"] = _journal(np.log(_futur(seg["high"], "max") / _futur(seg["low"], "min")))
    f["trajet"] = (c.shift(-h) - c).abs()
    if seg["date"].iloc[-1] >= fin_etude:  # encore cotée : la fenêtre n'est pas finie
        f.loc[f.index[-h:], ["cible_ecart_type", "cible_etendue"]] = np.nan
    return f


def entrees(lignes: pd.DataFrame) -> pd.DataFrame:
    fin = lignes["date"].max()
    morceaux = [_serie(g, fin) for _, g in lignes.groupby(["paire", "segment"])]
    return pd.concat(morceaux).sort_index()


def extras(lignes: pd.DataFrame, f: pd.DataFrame, x: pd.DataFrame) -> pd.DataFrame:
    """Entrées du modèle élargi : agitation du BTC et indices actifs du moteur."""
    btc = lignes["paire"] == "BTCUSDT"
    marche = f[btc].set_index(lignes.loc[btc, "date"])
    colonnes = {f"btc_{m}": lignes["date"].map(marche[m]) for m in MESURES[1:3]}
    indices = x[[c for c in x if c.startswith("indice:")]]
    return pd.concat([pd.DataFrame(colonnes).fillna(0.0), indices], axis=1)


def _matrice(f: pd.DataFrame) -> np.ndarray:
    return np.column_stack([np.ones(len(f)), f[list(MESURES)].to_numpy()])


def ajuster(f: pd.DataFrame, paires: pd.Series, y: np.ndarray) -> dict:
    """HAR, références mises au bon niveau, et erreurs passées de chacun."""
    generale, k = float(y.mean()), r.POIDS_NORMALE
    par_paire = pd.Series(y, index=paires.to_numpy()).groupby(level=0).agg(["sum", "count"])
    modele = {
        "coefficients": np.linalg.lstsq(_matrice(f), y, rcond=None)[0],
        "generale": generale,
        "habitudes": ((par_paire["sum"] + k * generale) / (par_paire["count"] + k)).to_dict(),
        "niveaux": {m: float((y - f[m]).mean()) for m in REFERENCES[1:]},
    }
    erreurs = {m: y - p for m, p in prevoir(modele, f, paires).items()}
    modele["quantiles"] = {m: np.quantile(e, r.QUANTILES) for m, e in erreurs.items()}
    modele["facteurs"] = {m: float(np.exp(2 * e).mean()) for m, e in erreurs.items()}
    return modele


def prevoir(modele: dict, f: pd.DataFrame, paires: pd.Series) -> dict[str, np.ndarray]:
    """Logarithme de l'amplitude attendue, pour le modèle et chaque référence."""
    return {
        "har": _matrice(f) @ modele["coefficients"],
        "habitude": paires.map(modele["habitudes"]).fillna(modele["generale"]).to_numpy(float),
        **{m: f[m].to_numpy() + modele["niveaux"][m] for m in REFERENCES[1:]},
    }


def _corriger(e, xa, xt, penalite) -> np.ndarray:
    """Corrige l'erreur du HAR. Tous les coefficients sont tirés vers 0, donc vers le HAR."""
    a, b = xa.to_numpy(), xt.to_numpy()
    centre, echelle = a.mean(axis=0), a.std(axis=0)
    rares = [
        c.startswith("indice:") and (a[:, i] > 0).sum() < r.VUS_MIN * r.DUREE_ACTIVE
        for i, c in enumerate(xa.columns)
    ]
    garde = (echelle > 1e-9) & ~np.array(rares)
    za, zb = (np.clip((v[:, garde] - centre[garde]) / echelle[garde], -6, 6) for v in (a, b))
    variance = e.var()
    courbure = za.T @ za / variance + penalite * np.eye(garde.sum())
    return zb @ np.linalg.solve(courbure, za.T @ e / variance)


def _elargi(f, ex, paires, y, jour, ft, ext) -> tuple[np.ndarray, float]:
    """Correction pour le test et facteur QLIKE. Pénalité choisie sur la dernière année connue."""

    def erreur_har(ici, modele):
        return y[ici] - _matrice(f[ici]) @ modele["coefficients"]

    limite = jour.max() - 365
    avant, apres = jour < limite - r.HORIZON - r.EMBARGO, jour >= limite
    penalite = max(r.PENALITES)
    if avant.sum() >= 500:
        m = ajuster(f[avant], paires[avant], y[avant])
        ea, eb = erreur_har(avant, m), erreur_har(apres, m)
        scores = [((eb - _corriger(ea, ex[avant], ex[apres], p)) ** 2).mean() for p in r.PENALITES]
        penalite = r.PENALITES[int(np.argmin(scores))]
    e = y - _matrice(f) @ ajuster(f, paires, y)["coefficients"]
    reste = e - _corriger(e, ex, ex, penalite)
    return _corriger(e, ex, ext, penalite), float(np.exp(2 * reste).mean())


def _sur_un_an(prevision: np.ndarray, lignes: pd.DataFrame, mesure: str, **options) -> np.ndarray:
    """Une mesure des 365 derniers jours de la même série, jour compris."""
    s = pd.Series(prevision, index=lignes.index)
    groupes = s.groupby([lignes["paire"], lignes["segment"]])
    fenetre = groupes.rolling(r.FENETRE_RANG, min_periods=r.RANG_MIN)
    resultat = getattr(fenetre, mesure)(**options)
    return resultat.droplevel([0, 1]).reindex(lignes.index).to_numpy()


def rang(prevision: np.ndarray, lignes: pd.DataFrame) -> np.ndarray:
    """Place de chaque prévision parmi celles des 365 derniers jours de la même série."""
    return _sur_un_an(prevision, lignes, "rank", pct=True)


def milieu(prevision: np.ndarray, lignes: pd.DataFrame) -> np.ndarray:
    """La prévision du milieu sur la même année que le rang : « agité » est toujours au-dessus."""
    return _sur_un_an(prevision, lignes, "median")


def nommer_rang(place: float) -> str | None:
    if np.isnan(place):
        return None
    return NOMS_RANG[0 if place < r.CALME else 2 if place > r.AGITE else 1]


def modeles_au(f, lignes, debut, cibles=CIBLES) -> dict[str, dict]:
    """Un modèle par cible, pour le trimestre commençant à `debut`, purge et embargo compris."""
    limite = confluence.numero(debut) - r.HORIZON - r.EMBARGO
    passe = lignes["comptee"].to_numpy() & (lignes["jour"].to_numpy() < limite)
    modeles = {}
    for cible in cibles:
        y = f[f"cible_{cible}"].to_numpy()
        ici = passe & ~np.isnan(y)
        modeles[cible] = ajuster(f[ici], lignes.loc[ici, "paire"], y[ici])
    return modeles


def _trimestre(f, lignes, debut, fin, cibles, ex, avec_rang):
    jour = lignes["jour"].to_numpy()
    j0, j1 = confluence.numero(debut), confluence.numero(fin)
    compte = lignes["comptee"].to_numpy()
    test = compte & (jour >= j0) & (jour < j1)
    if not test.any():
        return None
    ct = lignes[test]
    sortie = ct[["ligne", "paire", "date", "jour"]].copy()
    sortie["trajet"] = f.loc[test, "trajet"]
    for cible, modele in modeles_au(f, lignes, debut, cibles).items():
        y = f[f"cible_{cible}"].to_numpy()
        previsions = prevoir(modele, f[test], ct["paire"])
        facteurs = dict(modele["facteurs"])
        if ex is not None:
            passe = compte & (jour < j0 - r.HORIZON - r.EMBARGO) & ~np.isnan(y)
            correction, facteurs["elargi"] = _elargi(
                f[passe], ex[passe], lignes.loc[passe, "paire"], y[passe], jour[passe],
                f[test], ex[test],
            )  # fmt: skip
            previsions["elargi"] = previsions["har"] + correction
        sortie[f"{cible}:reel"] = y[test]
        for m, p in previsions.items():
            sortie[f"{cible}:{m}"] = p
            sortie[f"{cible}:{m}:facteur"] = facteurs[m]
        for m, (bas, haut) in modele["quantiles"].items():
            sortie[f"{cible}:{m}:bas"] = previsions[m] + bas
            sortie[f"{cible}:{m}:haut"] = previsions[m] + haut
        if avec_rang and cible == r.CIBLE_FORCE:
            toutes = prevoir(modele, f, lignes["paire"])
            for m in ("har", "ewma"):
                sortie[f"{m}:rang"] = rang(toutes[m], lignes)[test]
    return sortie


def glissant(
    f, lignes, ex=None, cibles=CIBLES, avec_rang=True, processus=r.PROCESSUS
) -> pd.DataFrame:
    """Réapprend chaque trimestre sur le passé seul, puis prévoit le trimestre suivant."""
    morceaux = Parallel(n_jobs=processus)(
        delayed(_trimestre)(f, lignes, a, b, cibles, ex, avec_rang)
        for a, b in confluence.trimestres(lignes)
    )
    return pd.concat([m for m in morceaux if m is not None], ignore_index=True)


def evaluer(
    previsions, cible=r.CIBLE_FORCE, modele="har", periode=r.CONTROLE, tirages=r.TIRAGES,
    references=REFERENCES,
) -> dict:  # fmt: skip
    """Gain contre chaque référence, avec intervalles par blocs de jours. Positif = mieux."""
    reel = previsions[f"{cible}:reel"]
    d = previsions[previsions["date"].between(*map(pd.Timestamp, periode)) & reel.notna()]
    jour = (d["jour"] - d["jour"].min()).to_numpy()
    w = hasard.poids(jour.max() + 1, tirages)
    y = d[f"{cible}:reel"].to_numpy()
    carre, qlike = {}, {}
    for m in (modele, *references):
        e = y - d[f"{cible}:{m}"].to_numpy()
        facteur = d[f"{cible}:{m}:facteur"].to_numpy()
        carre[m] = e**2
        qlike[m] = np.exp(2 * e) / facteur - (2 * e - np.log(facteur)) - 1
    bilan = {
        "n": len(d),
        "jours": len(np.unique(jour)),
        "erreur": {m: float(v.mean()) for m, v in carre.items()},
        "gain": {},
        "gain_ic": {},
        "gain_qlike": {},
        "gain_qlike_ic": {},
    }
    for ref in references:
        for nom, pertes in (("gain", carre), ("gain_qlike", qlike)):
            b = hasard.moyenne(pertes[ref] - pertes[modele], jour, w)
            bilan[nom][ref], bilan[f"{nom}_ic"][ref] = b["estime"], b["ic"]
    bilan["bat_les_references"] = all(ic[0] > 0 for ic in bilan["gain_ic"].values())
    if "habitude" in references:
        bilan["part_expliquee"] = 1 - bilan["erreur"][modele] / bilan["erreur"]["habitude"]
    if f"{cible}:{modele}:bas" in d:
        dedans = (y >= d[f"{cible}:{modele}:bas"]) & (y <= d[f"{cible}:{modele}:haut"])
        bilan["couverture"] = float(dedans.mean())
    if cible == r.CIBLE_FORCE and f"{modele}:rang" in d:
        bilan |= _lecture(d, modele, y, jour, w)
    return bilan


def _lecture(d, modele, y, jour, w) -> dict:
    """Ce que valent le cône de prix et les mots calme, normal, agité."""
    fini = d["trajet"].notna()
    rapport = (d["trajet"] / np.exp(d[f"{r.CIBLE_FORCE}:{modele}"]))[fini]
    niveau = d[f"{modele}:rang"].map(nommer_rang).to_numpy()
    ecart = y - d[f"{r.CIBLE_FORCE}:habitude"].to_numpy()
    par_rang = {}
    for nom in NOMS_RANG:
        ici = niveau == nom
        if not ici.any():
            continue
        b = hasard.moyenne(ecart[ici], jour[ici], w)
        par_rang[nom] = {
            "part": float(ici.mean()),
            "fois_l_habitude": float(np.exp(b["estime"])),
            "ic": [float(np.exp(v)) for v in b["ic"]],
            "ecart_type_median": float(np.exp(np.median(y[ici]))),
        }
    return {
        "trajet_dans_1": float((rapport <= 1).mean()),
        "trajet_dans_2": float((rapport <= 2).mean()),
        "par_rang": par_rang,
    }


def placebo(f, lignes, repetitions=r.PLACEBO_FORCE, processus=r.PROCESSUS) -> pd.DataFrame:
    """Gain contre l'habitude quand les amplitudes sont mélangées, puis tout réappris."""
    nom = f"cible_{r.CIBLE_FORCE}"

    def un(i):
        faux = f.assign(**{nom: confluence.melanger(lignes, f[nom].to_numpy(), r.GRAINE + i)})
        p = glissant(faux, lignes, cibles=(r.CIBLE_FORCE,), avec_rang=False, processus=1)
        return {"gain_contre_habitude": evaluer(p, tirages=200)["gain"]["habitude"]}

    return pd.DataFrame(Parallel(n_jobs=processus)(delayed(un)(i) for i in range(repetitions)))
