"""Le contrôle le plus important : couper l'historique à t ne change rien de ce qui est connu à t."""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import analyse
from analyse.base import DETECTEURS, REGISTRE, SANS_FIN, Donnees, evenement
from analyse.bougies import FORMES, cle
from analyse.film import observer

DONNEES = Path(__file__).parent / "donnees_analyse"


def lire(nom):
    return pd.read_csv(DONNEES / f"{nom}.csv.gz", parse_dates=["date"])


def fabriquer(graine, n=1500, pas="1D", trous=False):
    """Marche au hasard à volatilité changeante ; `trous` ajoute des écarts d'ouverture."""
    hasard = np.random.default_rng(graine)
    volatilite = 0.03 * np.exp(0.7 * np.sin(np.arange(n) / 40))
    c = 100 * np.exp(np.cumsum(hasard.standard_t(4, n) * volatilite * 0.6))
    o = np.concatenate([[100.0], c[:-1]])
    if trous:
        o = o * np.exp(hasard.normal(0, 0.012, n))
    # Beaucoup de petites mèches : les formes rares de TA-Lib en ont besoin.
    meche = np.abs(hasard.normal(0, 0.012, (2, n))) * hasard.choice([0, 0.1, 1], (2, n))
    haut, bas = np.maximum(o, c) * (1 + meche[0]), np.minimum(o, c) * (1 - meche[1])
    volume = 1000 * np.exp(hasard.normal(0, 0.6, n)) * (1 + 20 * np.abs(np.log(c / o)))
    dates = pd.date_range("2020-01-01", periods=n, freq=pas, tz="UTC")
    return pd.DataFrame(
        {"date": dates, "open": o, "high": haut, "low": bas, "close": c, "volume": volume}
    )


def connu(o, t):
    """Ce qu'une observation laisse voir à la bougie t."""
    finie = o.fin <= t
    return (
        o.type,
        o.debut,
        o.vu,
        o.force,
        o.constat,
        o.declencheur,
        o.invalidation,
        o.objectif,
        tuple(e for e in o.etapes if e[0] <= t),
        tuple(x for x in o.dessins if x.depuis <= t),
        # La fin prévue peut bouger ; la fin passée, non.
        o.fin if finie else None,
    )


def comparer(df, coupes, detecteurs=None, **options):
    """Compare toute la partie connue, pas seulement la dernière bougie."""

    def lancer(d):
        if detecteurs is None:
            return observer(d)
        return [o for f in detecteurs for o in f(d)]

    entiere = lancer(Donnees(df, **options))
    contexte = analyse.contexte(df)
    for n in coupes:
        coupe = df.iloc[:n]
        attendu = [connu(o, n - 1) for o in entiere if o.vu < n]
        obtenu = [connu(o, n - 1) for o in lancer(Donnees(coupe, **options))]
        assert obtenu == attendu, f"coupe à {n}"
        pd.testing.assert_frame_equal(analyse.contexte(coupe), contexte.iloc[:n])
    return entiere


def coupes(n, graine=1):
    """Au hasard partout, plus une suite serrée : les fuites courtes ne passent pas entre deux.

    ANALYSE_TOUT=1 coupe à chaque bougie (environ 10 minutes) : à lancer si un détecteur change.
    """
    if os.environ.get("ANALYSE_TOUT"):
        return range(1, n + 1)
    hasard = np.random.default_rng(graine)
    return sorted({*hasard.integers(1, n, 30).tolist(), *range(n - 90, n - 50), 2, 15, 53, n})


SERIES = {
    "BTC jour": lambda: (lire("BTC_1d"), {}),
    "ETH jour avec BTC et 4 h": lambda: (
        lire("ETH_1d"),
        {"reference": lire("BTC_1d"), "inferieure": lire("ETH_4h")},
    ),
    "ETH 4 h": lambda: (lire("ETH_4h"), {}),
    "hasard": lambda: (fabriquer(3), {"reference": fabriquer(4)}),
    "hasard avec écarts": lambda: (fabriquer(5, 4000, trous=True), {}),
    "dates manquantes": lambda: (fabriquer(6).drop(index=[200, 201, 202, 700, 1300]), {}),
}


@pytest.mark.parametrize("nom", SERIES)
def test_rien_ne_depend_du_futur(nom):
    df, options = SERIES[nom]()
    df = df.reset_index(drop=True)
    comparer(df, coupes(len(df)), **options)


def test_le_controle_couvre_presque_tous_les_types():
    """Un type jamais produit ne serait pas contrôlé. Les seules absences admises sont nommées."""
    vus = set()
    for fabrique in SERIES.values():
        df, options = fabrique()
        vus |= {o.type for o in observer(Donnees(df.reset_index(drop=True), **options))}
    formes_rares = {cle(f, s) for f in FORMES for s in f.sens}
    absents = set(REGISTRE) - vus
    assert absents <= formes_rares, absents - formes_rares
    assert len(absents) <= 15, sorted(absents)


def test_le_controle_attrape_un_tricheur():
    """Preuve que le contrôle voit une fuite : ce détecteur regarde la bougie suivante."""

    def tricheur(d):
        for t in range(20, d.n - 1, 10):
            if d.c[t + 1] > d.c[t]:
                yield evenement(d, "plus_haut_20", t, 5, 0.5, "triche")

    def tricheur_du_texte(d):
        for t in range(20, d.n, 10):
            yield evenement(d, "plus_haut_20", t, 5, 0.5, f"plus haut futur {d.h[t:].max()}")

    df = fabriquer(8, 300)
    for faux in (tricheur, tricheur_du_texte):
        with pytest.raises(AssertionError):
            comparer(df, range(100, 200), detecteurs=[faux])
    comparer(df, range(100, 200), detecteurs=DETECTEURS)


def film_au_jour(film, jour):
    """Le film tel que l'interface a le droit de le montrer au jour donné."""
    vues = []
    for o in film["observations"]:
        if o["vu_le"] > jour:
            continue
        etapes = [e for e in o["etapes"] if e["date"] <= jour]
        finie = o["fin"] is not None and o["fin"] <= jour
        vues.append(
            o
            | {
                "etapes": etapes,
                "issue": etapes[-1]["statut"] if finie else "active",
                "fin": o["fin"] if finie else None,
                "dessin": [x for x in o["dessin"] if x["depuis"] <= jour],
            }
        )
    return vues, [j for j in film["jours"] if j["date"] <= jour]


@pytest.mark.parametrize(("nom", "debut"), [("ETH_1d", "2024-06-01"), ("ETH_4h", "2026-10-01")])
def test_film_et_evenements_coupes(nom, debut):
    df = lire(nom)
    reference = lire("BTC_1d") if nom == "ETH_1d" else None
    entier = analyse.film(df, "ETH/USDT", nom[-2:], debut, reference=reference)
    evenements = analyse.evenements(df, reference=reference)
    premiere = int(df["date"].searchsorted(pd.Timestamp(debut, tz="UTC")))
    for n in np.linspace(premiere + 1, len(df), 9).astype(int):
        coupe = df.iloc[:n]
        court = analyse.film(coupe, "ETH/USDT", nom[-2:], debut, reference=reference)
        jour = court["jours"][-1]["date"]
        assert film_au_jour(court, jour) == film_au_jour(entier, jour)
        k = len(court["jours"])
        for serie, valeurs in court["courbes"].items():
            fin = len(entier["courbes"][serie]) - (len(entier["jours"]) - k)
            assert valeurs[-k:] == entier["courbes"][serie][fin - k : fin], serie
        pd.testing.assert_frame_equal(
            analyse.evenements(coupe, reference=reference),
            evenements[evenements["date"] <= coupe["date"].iloc[-1]].reset_index(drop=True),
        )


def test_dates_coherentes():
    """Un trait n'apparaît pas avant l'observation et ne passe jamais par un jour futur."""
    for nom in ("BTC_1d", "ETH_4h"):
        d = Donnees(lire(nom))
        for o in observer(d):
            dates = [i for i, _ in o.etapes]
            assert o.debut <= o.vu == dates[0] and dates == sorted(dates)
            assert dates[-1] < d.n and dates[-1] <= o.fin
            assert o.fin >= SANS_FIN or o.fin <= d.n + 300
            assert 0 < o.force < 1
            for x in o.dessins:
                assert o.vu <= x.depuis < d.n, (o.type, x)
                assert all(0 <= i <= x.depuis for i, _ in x.points), (o.type, x)
                assert all(y > 0 for _, y in x.points), (o.type, x)
