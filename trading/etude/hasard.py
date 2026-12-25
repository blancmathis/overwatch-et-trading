"""Incertitude : rééchantillonnage par blocs de jours, toutes paires ensemble."""

import numpy as np
from scipy import stats

from etude import reglages as r


def poids(n_jours: int, tirages: int = r.TIRAGES, graine: int = r.GRAINE) -> np.ndarray:
    """Combien de fois chaque jour est tiré. Blocs glissants, calendrier refermé en boucle."""
    alea = np.random.default_rng(graine)
    n_blocs = int(np.ceil(n_jours / r.BLOC))
    debuts = alea.integers(0, n_jours, (tirages, n_blocs))
    w = np.zeros((tirages, n_jours), dtype=np.float32)
    lignes = np.arange(tirages)[:, None]
    for k in range(r.BLOC):
        np.add.at(w, (lignes, (debuts + k) % n_jours), 1)
    return w


def par_jour(jours: np.ndarray, valeurs: np.ndarray, n_jours: int) -> np.ndarray:
    return np.bincount(jours, valeurs, minlength=n_jours)


def bilan(estime: float, influence: np.ndarray, w: np.ndarray, blocs: int | None = None) -> dict:
    """Erreur type, intervalle à 95 % et valeur p d'une moyenne, depuis sa part de chaque jour.

    influence : contribution de chaque jour à l'erreur de l'estimation (somme nulle).
    """
    if blocs is None:
        blocs = len(influence) // r.BLOC
    erreur = float((w @ influence.astype(np.float32)).std())
    degres = max(blocs - 1, 1)
    marge = float(stats.t.ppf(0.975, degres)) * erreur
    p = float(2 * stats.t.sf(abs(estime) / erreur, degres)) if erreur > 0 else 1.0
    return {"estime": estime, "erreur": erreur, "ic": (estime - marge, estime + marge), "p": p}


def moyenne(valeurs: np.ndarray, jours: np.ndarray, w: np.ndarray) -> dict:
    """Bilan de la moyenne simple d'une valeur par ligne."""
    m = float(valeurs.mean())
    return bilan(m, par_jour(jours, (valeurs - m) / len(valeurs), w.shape[1]), w)
