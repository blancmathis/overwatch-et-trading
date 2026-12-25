import re

import carnet
import carnet_direct
import carnet_lecture
import carnet_textes as textes
import openpyxl
import pandas as pd
import pytest
from backtests import CAPITAL, COUT, RESULTATS
from bases_fabriquees import MAINTENANT, cours

CAS = [(v, p) for p in ("etude", "finale") for v in "ABCD"]


@pytest.fixture(scope="module")
def sortie(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("site")
    direct = carnet_direct.preparer({}, cours(), True, {}, MAINTENANT)
    return dossier, {(c["version"], c["periode"]): c for c in carnet.generer(dossier, direct)}


def tableau(periode):
    """Lignes de resultats/tableau_*.md : première lettre → cellules."""
    lignes = (RESULTATS / f"tableau_{periode}.md").read_text(encoding="utf-8").splitlines()
    cellules = [
        [c.strip() for c in ligne.strip("|").split("|")] for ligne in lignes if "USDT" in ligne
    ]
    return {c[0]: c[1:] for c in cellules}


def en_tableau(gain, baisse):
    return [f"{gain:+.0f} USDT ({gain / CAPITAL:+.1%})", f"-{baisse:.1%}"]


@pytest.mark.parametrize(("version", "periode"), CAS)
def test_totaux_egaux_aux_tableaux(sortie, version, periode):
    dossier, cas = sortie
    c = cas[version, periode]
    attendu = next(v for nom, v in tableau(periode).items() if nom.startswith(f"{version} "))
    gagnants = sum(t["gain"] > 0 for t in c["trades"]) / len(c["trades"])
    assert [*en_tableau(c["gain"], c["baisse"]), str(len(c["trades"])), f"{gagnants:.0%}"] == (
        attendu[:4]
    )
    assert (
        en_tableau(c["reference_gain"], c["reference_baisse"])
        == (tableau(periode)["Acheter et garder"][:2])
    )

    trades = pd.read_excel(dossier / "trades-bot.xlsx", sheet_name="Trades", header=2)
    trades = trades[(trades["Version"] == version) & (trades["Période"] == c["nom_periode"])]
    assert len(trades) == len(c["trades"])
    assert trades["Gain ou perte (USDT)"].sum() == pytest.approx(c["gain"])
    assert pd.api.types.is_datetime64_any_dtype(trades["Date d'entrée"])


@pytest.mark.parametrize("source", carnet_lecture.lire_csv(), ids=lambda c: c.version + c.periode)
def test_gain_egal_mouvement_moins_frais(source):
    t = source.trades
    frais = t["quantite"] * (t["prix_entree"] + t["prix_sortie"]) * COUT
    brut = t["quantite"] * (t["prix_sortie"] - t["prix_entree"])
    assert (brut - frais - t["gain_net_usdt"]).abs().max() < 0.01
    for colonne in ("raison_entree", "raison_sortie"):
        assert set(" + ".join(t[colonne]).split(" + ")) <= set(textes.RAISONS)


def test_page_autonome(sortie):
    html = (sortie[0] / "index.html").read_text(encoding="utf-8")
    assert "__EXCEL__" not in html and "__DONNEES__" not in html
    assert "default-src 'none'" in html
    # Un seul lien, local : la page « À toi d'abord ». La page elle-même ne charge rien.
    assert set(re.findall(r"https?://[^\s\"']+", html)) == {
        "http://www.w3.org/2000/svg",
        "http://127.0.0.1:5650/",
    }


def test_resume_en_formules(sortie):
    resume = openpyxl.load_workbook(sortie[0] / "trades-bot.xlsx")["Résumé"]
    assert all(str(resume.cell(ligne, 9).value).startswith("=SUMIFS(") for ligne in range(5, 13))


@pytest.mark.parametrize(
    ("sortie_a", "gain", "jours", "clotures", "phrase"),
    [
        (110.0, 9.3, 3, [101, 104, 108], "Le cours du BTC a monté de 10,0\u00a0% en 3 jours."),
        (
            100.5, -0.2, 1, [100],
            "Le cours du BTC a monté de 0,5\u00a0% en 1 jour, "  # noqa: ISC004
            "mais les frais ont coûté plus que la hausse.",
        ),
        (96.0, -4.7, 2, [99, 98], "Faux départ : le cours du BTC a baissé de 4,0\u00a0% en 2 jours."),
        (
            90.0, -10.7, 9, [100, 130, 120, 110, 105, 100, 99, 95, 92],
            "Le cours du BTC a baissé de 10,0\u00a0% en 9 jours. Au plus haut, il avait pris 30,0\u00a0%.",
        ),
    ],
)  # fmt: skip
def test_phrase_deduite_des_donnees(sortie_a, gain, jours, clotures, phrase):
    dates = pd.date_range("2024-01-01", periods=len(clotures))
    trade = pd.DataFrame(
        {
            "paire": ["BTC/USDT"],
            "date_entree": [dates[0]],
            "date_sortie": [dates[0] + pd.Timedelta(days=jours)],
            "prix_entree": [100.0],
            "prix_sortie": [sortie_a],
            "gain_net_usdt": [gain],
            "duree_jours": [jours],
            "raison_sortie": ["régime baissier"],
        }
    )
    assert textes.ce_qui_s_est_passe(next(trade.itertuples()), pd.Series(clotures, dates)) == phrase
