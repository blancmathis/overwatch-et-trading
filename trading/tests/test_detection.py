import detection as det
import numpy as np
import pandas as pd
import pytest


def serie(clotures, meche=0.5):
    """Bougies fabriquées : ouverture = clôture précédente, petites mèches."""
    c = np.asarray(clotures, dtype=float)
    o = np.concatenate([[c[0]], c[:-1]])
    haut, bas = np.maximum(o, c) + meche, np.minimum(o, c) - meche
    return pd.DataFrame({"open": o, "high": haut, "low": bas, "close": c})


def lignes(points):
    """Relie des points (position, prix) par des segments droits."""
    x, y = zip(*points, strict=True)
    return np.interp(np.arange(x[-1] + 1), x, y)


def calme(n=20, base=100.0):
    """Bougies banales : corps 2, étendue 4. Sert de contexte à TA-Lib."""
    return [
        (base, base + 3, base - 1, base + 2) if i % 2 else (base + 2, base + 3, base - 1, base)
        for i in range(n)
    ]


def avec_contexte(*fin):
    return pd.DataFrame(calme() + list(fin), columns=["open", "high", "low", "close"], dtype=float)


DOUBLE_CREUX = lignes([(0, 130), (20, 100), (32, 120), (44, 101), (62, 130)])


@pytest.mark.parametrize(
    ("clotures", "attendu"),
    [
        (np.linspace(100, 300, 120), det.HAUSSIER),
        (np.linspace(300, 100, 120), det.BAISSIER),
        (100 + np.tile([0, 1, 0, -1], 30), det.STAGNANT),
    ],
)
def test_regime(clotures, attendu):
    assert det.regime(serie(clotures)).iloc[-1] == attendu


def test_regime_historique_trop_court_est_stagnant():
    assert (det.regime(serie(np.linspace(100, 200, 20))) == det.STAGNANT).all()


@pytest.mark.parametrize(
    ("nom", "fin"),
    [
        ("avalement_haussier", [(102, 103, 97, 98), (97, 105, 96, 104)]),
        ("avalement_baissier", [(98, 103, 97, 102), (103, 104, 95, 96)]),
        ("marteau", [(100, 101, 94, 95), (94.2, 95.1, 88, 95)]),
        ("etoile_filante", [(100, 106, 99, 105), (106, 113, 105.9, 106.8)]),
        ("etoile_matin", [(100, 101, 89, 90), (87, 88, 86, 87.5), (89, 99, 88.5, 98)]),
        ("etoile_soir", [(100, 111, 99, 110), (113, 114, 112, 112.5), (111, 111.5, 101, 102)]),
        ("doji", [(100, 103, 97, 100)]),
    ],
)
def test_bougie_reconnue(nom, fin):
    formes = det.bougies(avec_contexte(*fin))
    assert formes[nom].iloc[-1] == 1
    assert formes[nom].iloc[: -len(fin)].sum() == 0


def test_bougie_haussiere_confirmee_seulement_au_dessus_de_son_haut():
    avalement = [(102, 103, 97, 98), (97, 105, 96, 104)]
    for cloture, attendu in ((106, 1), (104.5, 0)):
        df = avec_contexte(*avalement, (104, 107, 103, cloture))
        confirmees = det.bougies_confirmees(df, det.bougies(df))
        assert confirmees["avalement_haussier"].iloc[-1] == attendu
        assert confirmees["avalement_haussier"].iloc[-2] == 0


def test_bougie_haussiere_perimee_apres_trois_bougies():
    attente = [(104, 104.6, 103, 104.2)] * 3
    df = avec_contexte((102, 103, 97, 98), (97, 105, 96, 104), *attente, (104, 111, 103, 110))
    formes = det.bougies(df)
    formes.loc[formes.index[22:], "avalement_haussier"] = 0
    assert det.bougies_confirmees(df, formes)["avalement_haussier"].iloc[-1] == 0


def test_double_creux_a_la_premiere_cloture_au_dessus_du_cou():
    df = serie(DOUBLE_CREUX)
    signal = det.figures(df)["double_creux"]
    premiere = int(np.argmax((df["close"] > df["high"].iloc[21:44].max()) & (df.index > 44)))
    assert list(signal[signal == 1].index) == [premiere]


def test_double_sommet_est_le_miroir():
    signal = det.figures(serie(230 - DOUBLE_CREUX))["double_sommet"]
    assert signal.sum() == 1
    assert signal.idxmax() > 47


def test_pas_de_double_creux_si_les_fonds_different():
    clotures = lignes([(0, 130), (20, 100), (32, 120), (44, 108), (62, 135)])
    assert det.figures(serie(clotures))["double_creux"].sum() == 0


def test_pivot_inconnu_avant_sa_confirmation():
    """Le cou est franchi 2 bougies après le 2e creux : le pivot n'est pas encore connu."""
    clotures = np.concatenate([DOUBLE_CREUX[:45], [112, 125, 126, 127, 128, 129]])
    assert det.figures(serie(clotures))["double_creux"].sum() == 0


def test_cassure_de_range_demande_deux_clotures():
    plat = list(100 + np.tile([0, 1, 0, -1], 15))
    confirmee = det.figures(serie(plat + [104, 105]))
    assert confirmee["cassure_haute"].iloc[-2:].tolist() == [0, 1]
    assert det.figures(serie(plat + [104, 100]))["cassure_haute"].sum() == 0
    assert det.figures(serie(plat + [96, 95]))["cassure_basse"].iloc[-1] == 1


def test_aucune_donnee_future():
    """Couper la série à n'importe quelle bougie ne change pas les valeurs passées."""
    hasard = np.random.default_rng(7)
    df = serie(100 * np.exp(np.cumsum(hasard.normal(0, 0.03, 400))), meche=1)

    def tout(d):
        formes = det.bougies(d)
        return pd.concat(
            [det.regime(d), formes, det.bougies_confirmees(d, formes), det.figures(d)], axis=1
        )

    complet = tout(df)
    assert det.figures(df).sum().min() > 0  # chaque figure apparaît au moins une fois
    for n in range(60, 400):
        pd.testing.assert_series_equal(
            tout(df.iloc[:n]).iloc[-1], complet.iloc[n - 1], check_names=False
        )
