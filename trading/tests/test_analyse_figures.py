"""Un exemple fabriqué positif et un négatif par figure, puis le format de sortie."""

import json

import detection
import numpy as np
import pandas as pd
import pytest
from test_analyse_futur import lire

import analyse
from analyse.base import FAMILLES, REGISTRE, Donnees, zigzag
from analyse.film import observer


def serie(cours, meche=1.0, volume=None):
    c = np.asarray(cours, dtype=float)
    o = np.concatenate([[c[0]], c[:-1]])
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=len(c), freq="1D", tz="UTC"),
            "open": o,
            "high": np.maximum(o, c) + meche,
            "low": np.minimum(o, c) - meche,
            "close": c,
            "volume": np.full(len(c), 100.0) if volume is None else volume,
        }
    )


def relier(*points, elan=True):
    """Segments droits. `elan` ajoute avant un mouvement contraire, pour un vrai premier pivot."""
    x, y = zip(*points, strict=True)
    cours = np.interp(np.arange(x[-1] + 1), x, y)
    avant = y[0] - 60 * np.sign(y[1] - y[0]) * -1
    return np.concatenate([np.linspace(avant, y[0], 20)[:-1], cours]) if elan else cours


def calme(n=30, base=500.0):
    return base + np.tile([0, 2, 0, -2], n)[:n]


def types(cours, **options):
    return {o.type: o for o in observer(Donnees(serie(cours, **options)))}


ANGLE = np.linspace(-1, 1, 81)
MAT = [*calme(), *np.linspace(515, 620, 8)]
# nom : (série où la figure est là, série voisine où elle ne l'est pas)
FIGURES = {
    "double_creux": (
        relier((0, 620), (40, 500), (55, 560), (70, 502), (95, 590)),
        relier((0, 620), (40, 500), (55, 560), (70, 530), (95, 590)),
    ),
    "triple_creux": (
        relier((0, 620), (40, 500), (50, 550), (60, 503), (70, 548), (80, 498), (105, 590)),
        relier((0, 620), (40, 500), (50, 550), (60, 503), (70, 548), (80, 522), (105, 590)),
    ),
    "tete_epaules_inversee": (
        relier((0, 660), (30, 540), (42, 580), (58, 500), (74, 582), (88, 542), (112, 640)),
        relier((0, 660), (30, 540), (42, 580), (58, 538), (74, 582), (88, 542), (112, 640)),
    ),
    "triangle_ascendant": (
        relier(
            (0, 500), (20, 600), (40, 520), (55, 600), (70, 545), (82, 600), (90, 575), (104, 660)
        ),
        relier(
            (0, 500), (20, 600), (40, 550), (55, 600), (70, 510), (82, 600), (90, 500), (104, 660)
        ),
    ),
    "triangle_symetrique": (
        relier(
            (0, 400), (20, 600), (36, 500), (50, 585), (62, 515), (73, 570), (82, 530), (100, 640)
        ),
        relier(
            (0, 400), (20, 600), (36, 500), (50, 600), (62, 500), (73, 600), (82, 500), (100, 640)
        ),
    ),
    "triangle_symetrique_haussier": (
        relier(
            (0, 400), (20, 600), (36, 500), (50, 585), (62, 515), (73, 570), (82, 530), (100, 640)
        ),
        relier(
            (0, 400), (20, 600), (36, 500), (50, 585), (62, 515), (73, 570), (82, 530), (100, 440)
        ),
    ),
    "rectangle": (
        relier(
            (0, 420), (20, 600), (35, 520), (50, 600), (65, 520), (80, 600), (92, 540), (110, 680)
        ),
        relier(
            (0, 420), (20, 600), (35, 520), (50, 640), (65, 560), (80, 680), (92, 620), (110, 680)
        ),
    ),
    "rectangle_haussier": (
        relier(
            (0, 420), (20, 600), (35, 520), (50, 600), (65, 520), (80, 600), (92, 540), (110, 680)
        ),
        relier((0, 420), (20, 600), (35, 520), (50, 600), (65, 520), (80, 600), (110, 400)),
    ),
    "elargissement": (
        relier((0, 450), (15, 550), (28, 520), (43, 565), (60, 500), (80, 590), (115, 420)),
        relier((0, 450), (15, 550), (28, 500), (43, 550), (60, 500), (80, 550), (100, 480)),
    ),
    "biseau_descendant": (
        relier(
            (0, 600), (15, 520), (30, 440), (45, 490), (60, 410), (75, 440), (88, 392), (120, 520)
        ),
        relier(
            (0, 600), (15, 520), (30, 440), (45, 490), (60, 410), (75, 460), (88, 380), (120, 520)
        ),
    ),
    "canal_ascendant": (
        relier(
            (0, 520), (15, 480), (30, 560), (45, 510), (60, 590), (75, 540), (90, 620), (99, 590)
        ),
        relier(
            (0, 520), (15, 480), (30, 560), (45, 480), (60, 560), (75, 480), (90, 560), (99, 530)
        ),
    ),
    "sortie_canal_basse": (
        relier(
            (0, 520), (15, 480), (30, 560), (45, 510), (60, 590), (75, 540), (90, 620), (115, 480)
        ),
        relier(
            (0, 520), (15, 480), (30, 560), (45, 510), (60, 590), (75, 540), (90, 620), (99, 590)
        ),
    ),
    "drapeau_haussier": (
        [*MAT, *(np.linspace(612, 596, 10) + np.tile([0, 5], 5)), *np.linspace(610, 700, 12)],
        [*MAT, *np.linspace(610, 530, 10), *np.linspace(535, 700, 12)],
    ),
    "fanion_haussier": (
        [*MAT, 596, 616, 598, 614, 600, 612, 602, 610, 604, 608, *np.linspace(620, 700, 12)],
        [*MAT, *np.linspace(618, 740, 22)],
    ),
    "tasse_anse": (
        [
            *relier((0, 480), (30, 600)),
            *(500 + 100 * ANGLE**2),
            *np.linspace(596, 575, 6),
            *np.linspace(580, 700, 25),
        ],
        # Une pointe en V n'est pas une tasse.
        [
            *relier((0, 480), (30, 600)),
            *(500 + 100 * np.abs(ANGLE)),
            *np.linspace(596, 575, 6),
            *np.linspace(580, 700, 25),
        ],
    ),
    "droite_haussiere": (
        relier((0, 540), (15, 480), (25, 530), (35, 500), (45, 560), (55, 520), (75, 600)),
        relier((0, 540), (15, 480), (25, 530), (35, 480), (45, 560), (55, 540), (75, 600)),
    ),
    "cassure_ligne_baissiere": (
        relier(
            (0, 540), (15, 480), (25, 530), (35, 500), (45, 560), (55, 520), (70, 590), (90, 480)
        ),
        relier(
            (0, 540), (15, 480), (25, 530), (35, 500), (45, 560), (55, 520), (70, 590), (90, 600)
        ),
    ),
    "support": (
        relier((0, 600), (20, 500), (32, 560), (44, 501), (56, 555), (68, 499), (90, 600)),
        relier((0, 600), (20, 500), (32, 560), (44, 520), (56, 575), (68, 540), (90, 600)),
    ),
    "cassure_support": (
        relier(
            (0, 600), (20, 500), (32, 560), (44, 501), (56, 555), (68, 499), (82, 560), (105, 440)
        ),
        relier(
            (0, 600), (20, 500), (32, 560), (44, 501), (56, 555), (68, 499), (82, 560), (105, 510)
        ),
    ),
    "fausse_cassure_support": (
        [
            *relier(
                (0, 600),
                (20, 500),
                (32, 560),
                (44, 501),
                (56, 555),
                (68, 499),
                (82, 560),
                (94, 503),
            ),
            *[488, 505, 512, 520, 530],
        ],
        [
            *relier(
                (0, 600),
                (20, 500),
                (32, 560),
                (44, 501),
                (56, 555),
                (68, 499),
                (82, 560),
                (94, 503),
            ),
            *[488, 480, 470, 460, 450],
        ],
    ),
    "resistance_devient_support": (
        relier(
            (0, 400),
            (20, 500),
            (32, 440),
            (44, 499),
            (56, 445),
            (68, 501),
            (80, 450),
            (100, 550),
            (112, 504),
            (130, 600),
        ),
        relier(
            (0, 400),
            (20, 500),
            (32, 440),
            (44, 499),
            (56, 445),
            (68, 501),
            (80, 450),
            (100, 550),
            (112, 530),
            (130, 600),
        ),
    ),
    "structure_haussiere": (
        relier((0, 480), (15, 560), (25, 520), (40, 610), (50, 570), (65, 660)),
        relier((0, 480), (15, 560), (25, 520), (40, 560), (50, 500), (65, 540)),
    ),
    "changement_caractere_haussier": (
        relier((0, 700), (15, 600), (25, 650), (40, 550), (50, 600), (65, 500), (90, 640)),
        relier(
            (0, 700), (15, 600), (25, 650), (40, 550), (50, 600), (65, 500), (75, 560), (90, 450)
        ),
    ),
    "fibonacci_haussier": (
        relier((0, 540), (15, 500), (45, 650), (57, 580), (75, 660)),
        relier((0, 540), (15, 500), (45, 650), (75, 520)),
    ),
}
PAIRES = {
    "double_creux": "double_sommet",
    "triple_creux": "triple_sommet",
    "tete_epaules_inversee": "tete_epaules",
    "triangle_ascendant": "triangle_descendant",
    "triangle_symetrique_haussier": "triangle_symetrique_baissier",
    "rectangle_haussier": "rectangle_baissier",
    "biseau_descendant": "biseau_montant",
    "canal_ascendant": "canal_descendant",
    "sortie_canal_basse": "sortie_canal_haute",
    "drapeau_haussier": "drapeau_baissier",
    "fanion_haussier": "fanion_baissier",
    "tasse_anse": "tasse_anse_inversee",
    "droite_haussiere": "droite_baissiere",
    "cassure_ligne_baissiere": "cassure_ligne_haussiere",
    "support": "resistance",
    "cassure_support": "cassure_resistance",
    "fausse_cassure_support": "fausse_cassure_resistance",
    "resistance_devient_support": "support_devient_resistance",
    "structure_haussiere": "structure_baissiere",
    "changement_caractere_haussier": "changement_caractere_baissier",
    "fibonacci_haussier": "fibonacci_baissier",
}


@pytest.mark.parametrize("nom", FIGURES)
def test_figure_reconnue_et_pas_sa_voisine(nom):
    oui, non = FIGURES[nom]
    trouves = types(oui)
    assert nom in trouves, sorted(trouves)
    assert trouves[nom].etape("confirmee") is not None
    refus = types(non)
    # Une figure à déclencheur peut se former sans être validée ; les autres doivent être absentes.
    assert nom not in refus or refus[nom].etape("confirmee") is None


@pytest.mark.parametrize("nom", PAIRES)
def test_miroir(nom):
    """Le cours retourné donne la figure opposée, aux mêmes dates."""
    envers = types(1200 - np.asarray(FIGURES[nom][0]))
    assert PAIRES[nom] in envers, sorted(envers)
    assert envers[PAIRES[nom]].etapes == types(FIGURES[nom][0])[nom].etapes


@pytest.mark.parametrize(
    ("nom", "fin"),
    [
        ("avalement_haussier", [(478, 479, 473, 474), (473, 484, 472, 483)]),
        ("marteau", [(478, 479, 470, 471), (470.5, 471.5, 460, 471)]),
        ("percee", [(480, 481, 467, 468), (467.5, 477, 466, 476)]),
        ("etoile_matin", [(480, 481, 465, 466), (466, 467, 463.5, 465), (464, 480, 463, 479)]),
    ],
)
def test_bougie_de_retournement_seulement_apres_une_baisse(nom, fin):
    def bougies(cours):
        debut = serie(cours, meche=1.0)
        suite = pd.DataFrame(fin, columns=["open", "high", "low", "close"], dtype=float)
        suite["volume"] = 100.0
        df = pd.concat([debut, suite], ignore_index=True)
        df["date"] = pd.date_range("2024-01-01", periods=len(df), freq="1D", tz="UTC")
        return {o.type for o in observer(Donnees(df)) if o.vu == len(df) - 1}

    baisse = [*calme(20, 520), *np.linspace(516, 479, 14)]
    hausse = [*calme(20, 440), *np.linspace(444, 479, 14)]
    assert nom in bougies(baisse)
    assert nom not in bougies(hausse)


def test_divergence():
    # Chute rapide, rebond, puis creux un peu plus bas mais lent.
    oui = [
        *calme(30, 600),
        *relier((0, 600), (12, 500), (22, 545), (48, 494), (62, 560), elan=False),
    ]
    non = [
        *calme(30, 600),
        *relier((0, 600), (26, 540), (36, 560), (48, 450), (62, 520), elan=False),
    ]
    assert "divergence_haussiere" in types(oui)
    assert "divergence_haussiere" not in types(non)


def test_cassure_avec_ou_sans_volume():
    cours = [*calme(40), 506, 508, 509]
    for volume, attendu in (
        (300.0, "cassure_volume_haussiere"),
        (50.0, "cassure_sans_volume_haussiere"),
    ):
        volumes = np.full(len(cours), 100.0)
        volumes[40] = volume
        trouves = {x for x in types(cours, volume=volumes) if x.startswith("cassure_")}
        assert attendu in trouves
        assert len({x for x in trouves if "volume" in x}) == 1


def test_pivot_connu_seulement_apres_le_retournement():
    """Le premier creux est le début de la série : aucune baisse avant, donc pas un pivot."""
    haut = np.array([10, 12, 15, 14, 13, 11, 12, 14], dtype=float)
    pivots = zigzag(haut, haut - 1, np.ones(8), 3)
    assert [(p.i, p.k, p.connu) for p in pivots] == [(2, 1, 4), (5, -1, 7)]


def test_semaine_en_cours_ignoree():
    """Une chute au milieu de la semaine ne change la semaine qu'à la clôture du dimanche."""
    from analyse.unites import directions

    cours = np.linspace(100, 300, 7 * 40)
    cours[-4:] = 50  # les quatre derniers jours, jeudi à dimanche
    df = serie(cours)
    assert df["date"].iloc[0].day_of_week == 0
    semaine = directions(Donnees(df))["semaine"]
    assert semaine[-2] == 1 and semaine[-1] == -1


def test_meme_regime_que_la_strategie():
    df = lire("BTC_1d")
    noms = {1: "haussier", 0: "stagnant", -1: "baissier"}
    assert analyse.contexte(df)["regime"].tolist() == detection.regime(df).map(noms).tolist()


@pytest.mark.parametrize("n", [1, 2, 3, 5, 12, 16, 25, 60, 260])
@pytest.mark.parametrize("cours", ["plat", "marche"])
def test_series_courtes_ou_plates(n, cours):
    valeurs = np.full(n, 100.0) if cours == "plat" else 100 + np.cumsum(np.tile([1, -2, 2], n)[:n])
    df = serie(valeurs, meche=0 if cours == "plat" else 0.5, volume=np.zeros(n))
    film = analyse.film(df, "X/USDT", "1d", "2024-01-01", reference=df, inferieure=df)
    json.dumps(film, allow_nan=False)
    assert len(film["jours"]) == n
    if cours == "plat":
        assert film["observations"] == []
    assert list(analyse.evenements(df).columns) == [
        "date",
        "type",
        "famille",
        "sens",
        "force",
        "statut",
        "regime",
    ]


def test_film_conforme_au_schema():
    btc = lire("BTC_1d")
    film = analyse.film(lire("ETH_1d"), "ETH/USDT", "1d", "2026-01-01", reference=btc)
    json.dumps(film, allow_nan=False)
    assert film["jours"][0]["date"] == "2026-01-01"
    bougies = [b[0] for b in film["bougies"]]
    connues = set(bougies)
    assert all(len(serie_) == len(bougies) for serie_ in film["courbes"].values())
    par_id = {o["id"]: o for o in film["observations"]}
    assert len(par_id) == len(film["observations"])
    statuts = {"en_formation", "confirmee", "atteinte", "annulee", "expiree"}
    formes = {"segment", "demi_droite", "zone", "point", "etiquette", "polyligne"}
    for o in film["observations"]:
        assert o["type"] in REGISTRE and o["famille"] in FAMILLES and o["sens"] in (-1, 0, 1)
        assert {e["statut"] for e in o["etapes"]} <= statuts
        assert o["issue"] in statuts | {"active"}
        assert o["dessin"] and {x["forme"] for x in o["dessin"]} <= formes
        assert all(p[0] in connues for x in o["dessin"] for p in x["points"])
        assert o["constat"].endswith(".")
    for jour in film["jours"]:
        assert jour["contexte"]["regime"] in ("haussier", "baissier", "stagnant")
        forces = [par_id[cle]["force"] for cle in jour["actives"]]
        assert forces == sorted(forces, reverse=True)
        assert jour["decision"] is None
    # Lisible : une vingtaine d'indices au plus, neuf jours sur dix.
    assert np.percentile([len(j["actives"]) for j in film["jours"]], 90) <= 20


def test_registre_complet():
    assert {t.famille for t in REGISTRE.values()} == set(FAMILLES)
    for t in REGISTRE.values():
        assert t.nom and t.explication.endswith(".") and t.sens in (-1, 0, 1)
