"""Assemble toutes les paires : bougies comptées, résultats futurs, régimes et évènements."""

import importlib
import inspect
import json
from dataclasses import dataclass
from types import ModuleType

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from etude import reglages as r

CLES = ["date", "type", "famille", "sens", "force", "statut", "regime"]


@dataclass
class Panneau:
    """lignes : une par paire et par bougie comptée. evenements : colonne ligne -> lignes."""

    unite: str
    lignes: pd.DataFrame
    evenements: pd.DataFrame


def charger_detecteur(nom: str) -> ModuleType:
    module = importlib.import_module(nom)
    for fonction in ("evenements", "contexte"):
        if not hasattr(module, fonction):
            raise TypeError(f"{nom} n'a pas de fonction {fonction}(df)")
    return module


def lire_evenements(module, df: pd.DataFrame, reference=None) -> pd.DataFrame:
    """Évènements du détecteur, dates sans fuseau. La référence (BTC) s'arrête avec la paire."""
    options = {}
    if reference is not None and "reference" in inspect.signature(module.evenements).parameters:
        options["reference"] = reference[reference["date"] <= df["date"].iloc[-1]]
    ev = module.evenements(df, **options)[CLES]
    return ev.assign(date=pd.to_datetime(ev["date"]).dt.tz_localize(None))


def charger_bougies(unite: str) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    univers = json.loads((r.DOSSIER / "univers.json").read_text())["paires"]
    bougies = {s: pd.read_parquet(r.DONNEES / f"{s}-{unite}.parquet") for s in univers}
    return bougies, {s: p["entree"] for s, p in univers.items()}


def segments(df: pd.DataFrame) -> list[pd.DataFrame]:
    """Coupe la série à chaque trou de plus de 3 jours. Rien ne traverse une coupure."""
    numero = (df["date"].diff() > pd.Timedelta(days=r.TROU_MAX_JOURS)).cumsum()
    return [g.reset_index(drop=True) for _, g in df.groupby(numero)]


def resultats(seg: pd.DataFrame, barres: int, fin_etude: pd.Timestamp) -> pd.DataFrame:
    """Achat à l'ouverture suivante, valeur h jours après le signal.

    Série morte avant l'horizon : dernière clôture. Données de l'étude finies : vide.
    """
    n = len(seg)
    ouverture = seg["open"].to_numpy()
    cloture = seg["close"].to_numpy()
    encore_cotee = seg["date"].iloc[-1] >= fin_etude
    achat = np.append(ouverture[1:], np.nan)
    colonnes = {}
    for h in r.HORIZONS:
        sortie = np.arange(n) + h * barres
        rendement = cloture[np.minimum(sortie, n - 1)] / achat - 1
        if encore_cotee:
            rendement[sortie > n - 1] = np.nan
        colonnes[f"rendement_{h}"] = np.minimum(rendement, r.PLAFOND)
        colonnes[f"hausse_{h}"] = np.where(np.isnan(rendement), np.nan, rendement > 0)
    return pd.DataFrame(colonnes)


def _paire(symbole, df, entree, detecteur, unite, fin_etude, reference):
    module = charger_detecteur(detecteur) if isinstance(detecteur, str) else detecteur
    barres = r.UNITES[unite]
    lignes, evenements = [], []
    for numero, seg in enumerate(segments(df)):
        if len(seg) <= r.CHAUFFE_JOURS * barres:
            continue
        ctx = module.contexte(seg)
        bloc = pd.concat([seg, resultats(seg, barres, fin_etude)], axis=1)
        bloc["regime"] = ctx["regime"].to_numpy()
        bloc["paire"], bloc["segment"] = symbole, numero
        bloc["rang"] = np.arange(len(seg))
        bloc["comptee"] = (bloc["rang"] >= r.CHAUFFE_JOURS * barres) & (bloc["date"] >= entree)
        ev = lire_evenements(module, seg, reference)
        ev = ev[ev["statut"] == "confirmee"].copy()
        ev["paire"], ev["segment"] = symbole, numero
        lignes.append(bloc)
        evenements.append(ev)
    return lignes, evenements


def construire(bougies, entrees, detecteur, unite="1d", processus=r.PROCESSUS) -> Panneau:
    """detecteur : nom de module (calcul en parallèle) ou objet avec evenements et contexte."""
    fin_etude = max(df["date"].iloc[-1] for df in bougies.values())
    btc = bougies.get("BTCUSDT")
    sorties = Parallel(n_jobs=processus if isinstance(detecteur, str) else 1)(
        delayed(_paire)(s, df, pd.Timestamp(entrees[s]), detecteur, unite, fin_etude, btc)
        for s, df in bougies.items()
    )
    lignes = pd.concat([x for a, _ in sorties for x in a], ignore_index=True)
    ev = pd.concat([x for _, b in sorties for x in b], ignore_index=True)
    # Un type qui annonce parfois la hausse et parfois la baisse devient deux types.
    double = ev.groupby("type")["sens"].transform("nunique") > 1
    suffixe = ev["sens"].map({1: ":hausse", -1: ":baisse", 0: ":neutre"})
    ev.loc[double, "type"] += suffixe[double]
    ev = ev.sort_values("force", ascending=False).drop_duplicates(["paire", "date", "type"])
    lignes["ligne"] = lignes.index
    ev = ev.drop(columns="regime").merge(
        lignes[["paire", "date", "ligne", "regime", "comptee"]], on=["paire", "date"]
    )
    lignes["jour"] = (lignes["date"].dt.normalize() - pd.Timestamp("2017-01-01")).dt.days
    ev = ev.sort_values(["ligne", "type"], ignore_index=True)
    return Panneau(unite, lignes, ev)


def verifier_sans_futur(module, df: pd.DataFrame, coupes, reference=None) -> None:
    """Coupe l'historique : le passé doit rester identique. Lève une erreur sinon."""
    tout, contexte = lire_evenements(module, df, reference), module.contexte(df)["regime"]
    for c in coupes:
        avant = lire_evenements(module, df.iloc[:c], reference)
        attendu = tout[tout["date"] <= df["date"].iloc[c - 1]]
        tri = ["date", "type", "sens", "statut", "force"]
        a = avant.sort_values(tri, ignore_index=True)
        b = attendu.sort_values(tri, ignore_index=True)
        if not a.astype(str).equals(b.astype(str)):
            raise AssertionError(f"évènements modifiés par le futur, coupe à {c}")
        if not module.contexte(df.iloc[:c])["regime"].equals(contexte.iloc[:c]):
            raise AssertionError(f"contexte modifié par le futur, coupe à {c}")
