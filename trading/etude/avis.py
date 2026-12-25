"""L'avis de l'étude pour une paire et un jour, tel qu'il était possible ce jour-là.

    from etude import avis
    a = avis.charger()                                   # etude/sorties/avis.joblib
    fiche = a.jour("ETH/USDT", "2026-11-20", eth, btc)   # une fiche, ou None
    fiches = a.jours("ETH/USDT", eth, btc)               # {date: fiche}, pour rejouer le passé
    preuves = a.preuves("2026-11-20", "1d")              # {"arrete": ..., "preuves": {...}}

eth, btc : bougies jour clôturées (date, open, high, low, close, volume), depuis leur début.
Au jour t, tout vient de modèles et de preuves arrêtés avant t. Règles : PROTOCOLE.md, partie 12.
"""

import json

import joblib
import numpy as np
import pandas as pd
from joblib import Parallel, delayed

import analyse
from etude import confluence, force, panneau, preuve
from etude import reglages as r

FICHIER = r.SORTIES / "avis.joblib"
PAS_JUGE = {"bat_la_normale": False, "jours": 0}


def _periode_jugee(debut) -> tuple[str, str] | None:
    """Part « contrôle » du passé connu, limitée aux prévisions dont le résultat est connu."""
    depart = max(
        pd.Timestamp(preuve.periodes_au(debut)["controle"][0]), pd.Timestamp(r.PREMIER_TEST)
    )
    # Fenêtre finie à la clôture de la veille au plus tard.
    fin = pd.Timestamp(debut) - pd.Timedelta(days=r.HORIZON + 1)
    if (fin - depart).days + 1 < r.JOURS_JUGES_MIN:
        return None
    return str(depart.date()), str(fin.date())


def juger_sens(previsions: pd.DataFrame, debut) -> dict:
    """La confluence battait-elle la normale, d'après ce qui était connu à `debut` ?"""
    periode = _periode_jugee(debut)
    if periode is None:
        return PAS_JUGE
    e = confluence.evaluer(previsions, "regression", periode)
    return {
        "bat_la_normale": e["bat_la_normale"],
        "jours": e["jours"],
        "periode": list(periode),
        "gain": e["gain_contre_normale"],
        "ic": list(e["gain_contre_normale_ic"]),
    }


def juger_force(previsions: pd.DataFrame, debut, cible: str) -> dict:
    """Le HAR battait-il ses trois références ? Sinon, le cerveau utilise l'EWMA."""
    periode = _periode_jugee(debut)
    if periode is None:
        return {"bat_les_references": False, "source": "ewma", "jours": 0}
    e = force.evaluer(previsions, cible, periode=periode)
    return {
        "bat_les_references": e["bat_les_references"],
        "source": "har" if e["bat_les_references"] else "ewma",
        "jours": e["jours"],
        "periode": list(periode),
        "gain": e["gain"],
        "ic": {m: list(v) for m, v in e["gain_ic"].items()},
    }


def apprendre(x, familles, lignes, y, previsions, f, previsions_force, preuves) -> dict:
    """Un modèle et un jugement par trimestre. preuves : sortie de preuve.dater."""

    def un(debut, fin):
        return {
            "debut": str(debut.date()),
            "fin": str(fin.date()),
            "appris_avant": str((debut - pd.Timedelta(days=r.HORIZON + r.EMBARGO)).date()),
            "sens": confluence.modele_au(x, familles, lignes, y, debut),
            "force": force.modeles_au(f, lignes, debut),
            "jugement_sens": juger_sens(previsions, debut),
            "jugement_force": {c: juger_force(previsions_force, debut, c) for c in force.CIBLES},
        }

    trimestres = Parallel(n_jobs=r.PROCESSUS)(
        delayed(un)(a, b) for a, b in confluence.trimestres(lignes)
    )
    return {"trimestres": trimestres, "preuves": preuves}


def _propre(df: pd.DataFrame) -> pd.DataFrame:
    """Accepte les bougies de Freqtrade : date avec fuseau, volume en monnaie de base."""
    df = df.reset_index(drop=True)
    dates = pd.to_datetime(df["date"], utc=True).dt.tz_localize(None).astype("datetime64[us]")
    df = df.assign(date=dates)
    if "volume_usdt" not in df:
        df["volume_usdt"] = df["volume"] * df["close"]
    return df


def _iso(jour) -> str:
    return pd.Timestamp(jour).strftime("%Y-%m-%d")


class Avis:
    def __init__(self, contenu: dict):
        self.trimestres = contenu["trimestres"]
        self._preuves = {
            (arrete, unite): g
            for (arrete, unite), g in contenu["preuves"].groupby(["arrete", "unite"])
        }
        self.arretes = sorted({a for a, _ in self._preuves})

    def preuves(self, jour, unite: str = "1d") -> dict | None:
        """Les dernières preuves arrêtées au matin de `jour` ou avant. Rien avant 2020."""
        connus = [a for a in self.arretes if a <= _iso(jour)]
        if not connus:
            return None
        bloc = preuve.au_format(self._preuves[connus[-1], unite])
        return {"arrete": connus[-1], "unite": unite, "preuves": bloc}

    def jour(self, paire: str, jour, bougies: pd.DataFrame, btc: pd.DataFrame) -> dict | None:
        """La fiche d'un seul jour. Les bougies d'après sont retirées avant tout calcul."""
        fiches = self.jours(paire, bougies, btc, jour, jour)
        return fiches.get(_iso(jour))

    def jours(self, paire, bougies, btc, debut=r.PREMIER_TEST, fin=None) -> dict[str, dict]:
        """Les fiches de debut à fin compris. Il faut 60 jours d'historique."""
        symbole = paire.replace("/", "")
        bougies, btc = _propre(bougies), _propre(btc)
        fin = bougies["date"].iloc[-1] if fin is None else pd.Timestamp(fin)
        debut = max(pd.Timestamp(debut), pd.Timestamp(r.PREMIER_TEST))
        series = {"BTCUSDT": btc, symbole: bougies}
        series = {s: d[d["date"] <= fin].reset_index(drop=True) for s, d in series.items()}
        if debut > fin or any(d.empty for d in series.values()):
            return {}
        entrees = dict.fromkeys(series, r.APPRENTISSAGE[0])
        p = panneau.construire(series, entrees, analyse)
        lignes = p.lignes
        x, _ = confluence.entrees(p)
        f = force.entrees(lignes)
        ici = (lignes["paire"] == symbole) & (lignes["rang"] >= r.CHAUFFE_JOURS)
        resultat = {}
        for i, t in enumerate(self.trimestres):
            apres = lignes["date"] >= t["debut"]
            # Après le dernier trimestre appris, le dernier modèle continue, marqué périmé.
            dernier = i == len(self.trimestres) - 1
            avant = pd.Series(True, lignes.index) if dernier else lignes["date"] < t["fin"]
            choix = ici & apres & avant & (lignes["date"] >= debut)
            if choix.any():
                resultat |= _fiches(t, lignes, x, f, choix)
        return resultat


def _fiches(t: dict, lignes, x, f, choix) -> dict[str, dict]:
    cas = lignes[choix]
    # Un indice jamais vu pour cette paire vaut 0 ; un indice inconnu du modèle est ignoré.
    xt = x[choix].reindex(columns=t["sens"]["colonnes"], fill_value=0.0)
    sens = confluence.expliquer(t["sens"], xt, cas)
    mouvement = _mouvements(t, lignes, f, choix)
    fiches = {}
    for ligne, s, m in zip(cas.itertuples(), sens, mouvement, strict=True):
        jour = _iso(ligne.date)
        fiches[jour] = {
            "date": jour,
            "paire": ligne.paire,
            "regime": ligne.regime,
            "modele": {
                "trimestre": t["debut"],
                "appris_avant": t["appris_avant"],
                "perime": jour >= t["fin"],
            },
            "prevision": s | {k: v for k, v in t["jugement_sens"].items() if k == "bat_la_normale"},
            "mouvement": m,
        }
    return fiches


def _mouvements(t: dict, lignes, f, choix) -> list[dict]:
    """Écart-type et étendue attendus à 10 jours, en %, avec 8 cas sur 10 dans l'intervalle."""
    memes = lignes["paire"] == lignes.loc[choix, "paire"].iloc[0]
    n = int(choix.sum())
    sorties = [{"horizon_jours": r.HORIZON} for _ in range(n)]
    for cible, modele in t["force"].items():
        jugement = t["jugement_force"][cible]
        source = jugement["source"]
        toutes = force.prevoir(modele, f[memes], lignes.loc[memes, "paire"])
        ici = choix[memes].to_numpy()
        bas, haut = modele["quantiles"][source]
        p = toutes[source][ici]
        en_pct = _pct_etendue if cible == "etendue" else _pct_ecart
        for i in range(n):
            sorties[i][cible] = {
                "pct": en_pct(p[i]),
                "intervalle_pct": [en_pct(p[i] + bas), en_pct(p[i] + haut)],
                "habitude_pct": en_pct(toutes["habitude"][ici][i]),
                "ewma_pct": en_pct(toutes["ewma"][ici][i]),
                "source": source,
                "bat_les_references": jugement["bat_les_references"],
            }
        if cible == r.CIBLE_FORCE:
            places = force.rang(toutes[source], lignes[memes])[ici]
            milieux = force.milieu(toutes[source], lignes[memes])[ici]
            for i in range(n):
                sorties[i][cible]["annee_pct"] = (
                    None if np.isnan(milieux[i]) else en_pct(milieux[i])
                )
                sorties[i]["rang"] = None if np.isnan(places[i]) else float(places[i])
                sorties[i]["niveau"] = force.nommer_rang(places[i])
    return sorties


def _pct_ecart(v: float) -> float:
    return float(100 * np.exp(v))


def _pct_etendue(v: float) -> float:
    """Plus haut par rapport au plus bas."""
    return float(100 * np.expm1(np.exp(v)))


def enregistrer(contenu: dict) -> None:
    joblib.dump(contenu, FICHIER, compress=3)


def charger() -> Avis:
    if not FICHIER.exists():
        raise FileNotFoundError(f"{FICHIER} manque : lancer uv run python -m etude.tout")
    return Avis(joblib.load(FICHIER))


def bilan(contenu: dict) -> dict:
    """Résumé pour resultats.json : ce que disait chaque trimestre."""
    v = contenu["preuves"]
    prouves = v[v["verdict"].isin(["utile", "trompeur"])]
    return {
        "sens_bat_la_normale": [
            t["debut"] for t in contenu["trimestres"] if t["jugement_sens"]["bat_la_normale"]
        ],
        "force_bat_les_references": {
            c: [
                t["debut"]
                for t in contenu["trimestres"]
                if t["jugement_force"][c]["bat_les_references"]
            ]
            for c in force.CIBLES
        },
        "preuves_datees": {
            a: [f"{p.unite}|{p.type}|{p.regime}|{p.verdict}" for p in g.itertuples()]
            for a, g in prouves.groupby("arrete")
        },
    }


if __name__ == "__main__":
    # Exemple : la dernière fiche ETH de l'étude.
    prix = {s: pd.read_parquet(r.DONNEES / f"{s}USDT-1d.parquet") for s in ("ETH", "BTC")}
    fiche = charger().jour("ETH/USDT", prix["ETH"]["date"].iloc[-1], prix["ETH"], prix["BTC"])
    print(json.dumps(fiche, indent=1, ensure_ascii=False))
