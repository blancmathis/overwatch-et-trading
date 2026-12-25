"""Valeur de chaque indice contre la normale. Règles : PROTOCOLE.md, parties 4 à 7."""

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy import stats

from etude import hasard
from etude import reglages as r
from etude.panneau import Panneau

MESURES = ("hausse", "rendement")
PERIODES = {
    "apprentissage": r.APPRENTISSAGE,
    "controle": r.CONTROLE,
    "controle_1": r.CONTROLES[0],
    "controle_2": r.CONTROLES[1],
}


def _bornes(periode: tuple[str, str]) -> tuple[int, int]:
    origine = pd.Timestamp("2017-01-01")
    return tuple((pd.Timestamp(d) - origine).days for d in periode)


class Periode:
    """Une période : la normale de chaque case (paire, régime) et son bruit jour par jour."""

    def __init__(self, panneau: Panneau, periode: tuple[str, str], tirages: int = r.TIRAGES):
        debut, fin = _bornes(periode)
        lignes = panneau.lignes
        marge = max(r.HORIZONS)  # la fenêtre la plus longue doit finir dans la période
        garde = lignes["comptee"] & lignes["jour"].between(debut, fin - marge)
        garde &= lignes[f"rendement_{marge}"].notna()
        self.garde = garde.to_numpy()
        self.jour = lignes["jour"].to_numpy() - debut
        self.n_jours = fin - marge - debut + 1
        cases = lignes["paire"] + "|" + lignes["regime"]
        self.case = pd.factorize(cases)[0]
        self.regime = lignes["regime"].to_numpy()
        self.date = lignes["date"].to_numpy()
        self.w = hasard.poids(self.n_jours, tirages)
        self.mesures = {}
        for mesure in MESURES:
            for h in r.HORIZONS:
                y = lignes[f"{mesure}_{h}"].to_numpy(dtype=float)
                self.mesures[mesure, h] = self._normale(y)

    def _normale(self, y: np.ndarray):
        g, n_cases = self.garde, self.case.max() + 1
        effectif = np.bincount(self.case[g], minlength=n_cases)
        somme = np.bincount(self.case[g], y[g], minlength=n_cases)
        normale = somme / np.maximum(effectif, 1)
        ecart = (y[g] - normale[self.case[g]]) / effectif[self.case[g]]
        bruit = np.bincount(
            self.jour[g] * n_cases + self.case[g], ecart, minlength=self.n_jours * n_cases
        ).reshape(self.n_jours, n_cases)
        return y, normale, bruit

    def tester(self, e: np.ndarray, mesure: str, h: int) -> dict:
        """e : numéros des lignes où l'indice se confirme (déjà dans la période)."""
        y, normale, bruit = self.mesures[mesure, h]
        attendu = normale[self.case[e]]
        ecart = float((y[e] - attendu).mean())
        part = np.bincount(self.case[e], minlength=len(normale)) / len(e)
        influence = hasard.par_jour(self.jour[e], (y[e] - attendu - ecart) / len(e), self.n_jours)
        influence -= bruit @ part
        blocs = len(np.unique(self.jour[e] // r.BLOC))
        b = hasard.bilan(ecart, influence, self.w, blocs)
        return {
            "n": len(e),
            "observe": float(y[e].mean()),
            "normale": float(attendu.mean()),
            "ecart": ecart,
            "erreur": b["erreur"],
            "ic_bas": b["ic"][0],
            "ic_haut": b["ic"][1],
            "p": b["p"],
        }


def periodes_au(arrete) -> dict[str, tuple[str, str]]:
    """Coupe le passé connu avant `arrete` dans les proportions du protocole (partie 12)."""

    def jours(periode):
        a, b = _bornes(periode)
        return b - a + 1

    debut = pd.Timestamp(r.APPRENTISSAGE[0])
    connus = (pd.Timestamp(arrete) - debut).days
    total = jours((r.APPRENTISSAGE[0], r.CONTROLE[1]))
    n1 = round(connus * jours(r.APPRENTISSAGE) / total)
    n2 = n1 + round(connus * jours(r.CONTROLES[0]) / total)

    def dates(a, b):  # du jour a au jour b - 1
        return tuple(str((debut + pd.Timedelta(days=d)).date()) for d in (a, b - 1))

    return {
        "apprentissage": dates(0, n1),
        "controle": dates(n1, connus),
        "controle_1": dates(n1, n2),
        "controle_2": dates(n2, connus),
    }


def dater(panneaux, arretes, tirages=r.TIRAGES, processus=r.PROCESSUS) -> pd.DataFrame:
    """Verdicts tels qu'ils étaient connus au matin de chaque date d'arrêté."""

    def un(arrete):
        periodes = periodes_au(arrete)
        tests = [mesurer(p, tirages=tirages, periodes=periodes) for p in panneaux]
        return juger(pd.concat(tests, ignore_index=True)).assign(arrete=str(arrete)[:10])

    return pd.concat(Parallel(n_jobs=processus)(delayed(un)(a) for a in arretes), ignore_index=True)


def mesurer(
    panneau: Panneau, tirages=r.TIRAGES, sans=(), decalage=0, horizons=r.HORIZONS, periodes=None
):
    """Tous les tests d'une unité, sur chaque période. Une ligne par test.

    sans : paires retirées. decalage : déplace le calendrier des indices, pour le placebo.
    """
    if sans:
        lignes = panneau.lignes.copy()
        lignes["comptee"] &= ~lignes["paire"].isin(sans)
        panneau = Panneau(panneau.unite, lignes, panneau.evenements)
    sorties = []
    for nom, bornes in (periodes or PERIODES).items():
        periode = Periode(panneau, bornes, tirages)
        ev = panneau.evenements[["type", "sens", "ligne"]]
        if decalage:
            ev = _decaler(panneau, periode, ev, decalage)
        ev = ev[periode.garde[ev["ligne"]]]
        for (type_, sens), g in ev.groupby(["type", "sens"]):
            toutes = g["ligne"].to_numpy()
            for regime in ("tous", *r.REGIMES):
                e = toutes if regime == "tous" else toutes[periode.regime[toutes] == regime]
                if len(e) < 2:
                    continue
                mois = len(np.unique(periode.date[e].astype("datetime64[M]")))
                for mesure in MESURES:
                    for h in horizons:
                        sorties.append(
                            {
                                "unite": panneau.unite,
                                "type": type_,
                                "sens": sens,
                                "regime": regime,
                                "mesure": mesure,
                                "horizon": h,
                                "periode": nom,
                                "mois": mois,
                                **periode.tester(e, mesure, h),
                            }
                        )
    return pd.DataFrame(sorties)


def _decaler(panneau: Panneau, periode: Periode, ev: pd.DataFrame, decalage: int) -> pd.DataFrame:
    """Placebo : même calendrier d'indices, déplacé en boucle dans la période."""
    lignes = panneau.lignes
    heure = lignes["date"].dt.hour.to_numpy()
    paire = pd.factorize(lignes["paire"])[0]
    cle = pd.Series(
        np.flatnonzero(periode.garde),
        index=pd.MultiIndex.from_arrays([a[periode.garde] for a in (paire, periode.jour, heure)]),
    )
    ev = ev[(periode.jour[ev["ligne"]] >= 0) & (periode.jour[ev["ligne"]] < periode.n_jours)]
    e = ev["ligne"].to_numpy()
    voulu = pd.MultiIndex.from_arrays(
        [paire[e], (periode.jour[e] + decalage) % periode.n_jours, heure[e]]
    )
    ev = ev.assign(ligne=cle.reindex(voulu).to_numpy()).dropna()
    return ev.astype({"ligne": int})


def juger(tests: pd.DataFrame) -> pd.DataFrame:
    """Applique les verdicts du protocole. Une ligne par unité, type et régime."""
    cle = ["unite", "type", "sens", "regime"]
    a = tests[tests["periode"] == "apprentissage"].copy()
    a = a[(a["n"] >= r.N_MIN[0]) & (a["mois"] >= r.MOIS_MIN[0])]
    a["q"] = stats.false_discovery_control(a["p"]) if len(a) else []
    principal = tests[(tests["mesure"] == "hausse") & (tests["horizon"] == r.HORIZON)]
    bilan = principal[cle].drop_duplicates().set_index(cle)
    a = a[(a["mesure"] == "hausse") & (a["horizon"] == r.HORIZON)].set_index(cle)
    bilan = bilan.join(a[["n", "observe", "normale", "ecart", "p", "q"]].add_suffix("_app"))
    for nom in ("controle", "controle_1", "controle_2"):
        c = principal[principal["periode"] == nom].set_index(cle)
        colonnes = ["ecart"] if nom != "controle" else list(c.columns.drop(["mesure", "horizon"]))
        bilan = bilan.join(c[colonnes].add_suffix(f"_{nom}"))
    signe = np.sign(bilan["ecart_app"])
    assez = (
        bilan["q_app"].notna()
        & (bilan["n_controle"] >= r.N_MIN[1])
        & (bilan["mois_controle"] >= r.MOIS_MIN[1])
    )
    candidat = assez & (bilan["q_app"] <= r.Q_CANDIDAT)
    accord = signe == np.sign(bilan["ecart_controle"])
    unilateral = np.where(accord, bilan["p_controle"] / 2, 1 - bilan["p_controle"] / 2)
    bilan["q_controle"] = np.nan
    if candidat.any():
        bilan.loc[candidat, "q_controle"] = stats.false_discovery_control(unilateral[candidat])
    confirme = (
        candidat
        & accord
        & (bilan["ecart_controle"].abs() >= r.ECART_MIN)
        & (bilan["q_controle"] <= r.Q_CONFIRME)
        & (signe == np.sign(bilan["ecart_controle_1"]))
        & (signe == np.sign(bilan["ecart_controle_2"]))
    )
    sens = bilan.index.get_level_values("sens")
    contraire = confirme & (sens != 0) & (signe != sens)
    bilan["candidat"] = candidat
    bilan["verdict"] = np.select(
        [~assez, contraire, confirme], ["trop_peu", "trompeur", "utile"], "neutre"
    )
    bilan["effet_detectable"] = 2.8 * bilan["erreur_controle"]  # puissance 80 %, test simple
    return bilan.reset_index()


def au_format(verdicts: pd.DataFrame) -> dict:
    """Bloc `preuves` de analyse/SCHEMA.md. Les chiffres viennent des contrôles."""

    def nombre(x):
        return None if pd.isna(x) else round(float(x), 4)

    return {
        f"{v.type}|{v.regime}": {
            "horizon_jours": r.HORIZON,
            "n": 0 if pd.isna(v.n_controle) else int(v.n_controle),
            "hausse_pct": nombre(v.observe_controle),
            "normale_pct": nombre(v.normale_controle),
            "ecart": nombre(v.ecart_controle),
            # Trop peu de cas : un intervalle serait trompeur.
            "ic": None
            if v.verdict == "trop_peu"
            else [nombre(v.ic_bas_controle), nombre(v.ic_haut_controle)],
            "verdict": v.verdict,
        }
        for v in verdicts.itertuples()
    }


def placebo(panneau: Panneau, repetitions=r.DECALAGES, processus=r.PROCESSUS) -> pd.DataFrame:
    """Rejoue toute la procédure avec des indices déplacés au hasard dans le calendrier."""
    alea = np.random.default_rng(r.GRAINE)
    longueur = _bornes(r.CONTROLES[0])[1] - _bornes(r.CONTROLES[0])[0]
    decalages = alea.integers(2 * r.BLOC, longueur - 2 * r.BLOC, repetitions)

    def un(d):
        tests = mesurer(panneau, tirages=500, decalage=int(d))
        v = juger(tests)
        testes = tests[(tests["periode"] == "apprentissage") & (tests["n"] >= r.N_MIN[0])]
        return {
            "decalage": int(d),
            "part_p_sous_5pct": float((testes["p"] < 0.05).mean()),
            "candidats": int(v["candidat"].sum()),
            "confirmes": int(v["verdict"].isin(["utile", "trompeur"]).sum()),
        }

    return pd.DataFrame(Parallel(n_jobs=processus)(delayed(un)(d) for d in decalages))
