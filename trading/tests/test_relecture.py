"""Un test par constat de la relecture (T-015), rouge avant sa correction."""

import inspect
import json
import re
import shutil
import sqlite3
import subprocess
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import carnet_direct as direct
import films
import numpy as np
import pandas as pd
import pytest
from backtests import COUT, PAIRES, PERIODES
from bases_fabriquees import MAINTENANT, cours, fabriquer, trade
from freqtrade.persistence import LocalTrade, Order

import interface
from analyse import regles
from analyse.base import REGISTRE

RACINE = Path(__file__).parents[1]
BOUGIES = {
    p: pd.read_csv(RACINE / f"tests/donnees_analyse/{p[:3]}_1d.csv.gz", parse_dates=["date"])
    for p in PAIRES
}
BTC = BOUGIES["BTC/USDT"]
MESURES = {p: regles.mesurer(df, None if p[0] == "B" else BTC) for p, df in BOUGIES.items()}


# --- G1 : le stop est celui de Freqtrade -------------------------------------------------


def stops_de_freqtrade(ordres: pd.DataFrame) -> dict:
    """Le stop après chaque ordre, calculé par Freqtrade à partir des ordres du CSV."""
    stops = {}
    for _, siens in ordres.groupby("trade"):
        premier = siens.iloc[0]
        t = LocalTrade(
            pair=premier["paire"], exchange="binance", is_open=True, leverage=1.0,
            stake_amount=premier["montant_usdt"], amount=premier["quantite"],
            open_rate=premier["prix"], open_date=premier["date"], fee_open=COUT, fee_close=COUT,
        )  # fmt: skip
        t.adjust_stop_loss(t.open_rate, -regles.STOP, initial=True)
        for n, o in enumerate(siens.itertuples()):
            cote = "buy" if o.action == "acheter" else "sell"
            t.orders.append(
                Order(
                    ft_order_side=cote, side=cote, ft_pair=o.paire, ft_is_open=False,
                    order_id=str(n), status="closed", price=o.prix, average=o.prix,
                    amount=o.quantite, filled=o.quantite, order_filled_date=o.date,
                )
            )  # fmt: skip
            if o.action != "vendre":
                t.recalc_trade_from_orders()
                stops[o.date] = t.stop_loss
    return stops


@pytest.mark.parametrize("paire", PAIRES)
@pytest.mark.parametrize("periode", PERIODES)
@pytest.mark.parametrize("bot", ["E", "F"])
def test_g1_le_stop_suit_le_prix_moyen(bot, periode, paire):
    ordres = pd.read_csv(RACINE / f"resultats_nuit/ordres_{bot}_{periode}.csv")
    ordres = ordres[ordres["paire"] == paire].assign(
        date=lambda x: pd.to_datetime(x["date"], utc=True)
    )
    attendus = stops_de_freqtrade(ordres)
    debut = pd.Timestamp(PERIODES[periode][0], tz="UTC")
    rejeu = regles.rejouer(bot, MESURES[paire], BOUGIES[paire], debut)
    obtenus = {f["date"]: f["stop"] for f in rejeu if f["date"] in attendus and f["stop"]}
    assert len(obtenus) > 10
    assert obtenus == pytest.approx({d: attendus[d] for d in obtenus}, rel=1e-3)


def test_g1_le_stop_remonte_est_traduit(tmp_path):
    """Après un renfort, Freqtrade appelle la même vente « trailing_stop_loss »."""
    vendu = trade("ETH/USDT", "2026-12-01", 2000, 0.4, "2026-12-06", 1600, "trailing_stop_loss")
    base = direct.lire_base(fabriquer(tmp_path / "E.db", [vendu]))
    d = direct.preparer({"E": base}, cours(), True, {"E": True}, MAINTENANT)
    [t] = d["bots"][1]["trades"]
    assert t["raison_sortie"] == "Arrêt de sécurité, 20 % sous le prix d'achat moyen"
    assert t["phrase"].endswith("L'arrêt de sécurité a déclenché la vente.")


# --- Les films, avec de faux bots partis le 30 octobre 2026 (UTC) --------------------------

ACHAT_A = [("2026-11-02", "buy", 45000, 0.022, "Tendance"), ("2026-11-20", "sell", 46000, 0.022, "Tendance")]  # fmt: skip


@pytest.fixture(scope="module")
def vrais(tmp_path_factory):
    """Trois ans de films, comme le fait scripts/films.py. A a tradé le BTC, E rien, F illisible."""
    dossier = tmp_path_factory.mktemp("bases")
    bases = {
        "A": direct.lire_base(fabriquer(dossier / "A.db", [], [("BTC/USDT", ACHAT_A)])),
        "E": direct.lire_base(fabriquer(dossier / "E.db", [])),
        "F": ValueError("illisible"),
    }
    lignes = {
        p: df.assign(date=df["date"].dt.strftime("%Y-%m-%d"))[films.COLONNES].to_numpy().tolist()
        for p, df in BOUGIES.items()
    }
    bougies = {"date": "2026-12-25T04:00:00+00:00", "frais": True, "paires": lignes}
    options = (bases,) if "bases" in inspect.signature(films.construire).parameters else ()
    return films.construire(bougies, None, *options)


def jours(vrais, paire=0):
    return {j["date"]: j for j in vrais[paire]["jours"]}


def reponse(jour, etape):
    return next(e["reponse"] for e in jour["raisonnement"] if e["etape"] == etape)


def noyau(film, corps):
    """Exécute du JavaScript avec le noyau de la page. `F` est le film indexé."""
    if not shutil.which("node"):
        pytest.skip("node absent")
    script = (
        f"const N = require({json.dumps(str(RACINE / 'interface/noyau.js'))});"
        "const F = N.indexer(JSON.parse(require('node:fs').readFileSync(0, 'utf8')));"
        f"console.log(JSON.stringify((() => {{ {corps} }})()));"
    )
    r = subprocess.run(
        ["node", "-e", script], input=json.dumps(interface.alleger(film)),
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


# --- G2 : rejeu avant le vrai départ, état réel ensuite ------------------------------------


def test_g2_avant_le_depart_le_film_dit_aurait(vrais):
    for film in vrais:
        for date, jour in jours(vrais, vrais.index(film)).items():
            for bot, d in jour["decisions"].items():
                reel = bot in "AE" and date >= "2026-10-29"
                assert d["reel"] is reel, (date, bot)
                if not reel:
                    assert "le bot aurait" in d["raison"], (date, bot, d["raison"])
                    assert not re.search(r"le bot (achète|vend|garde|attend|allège)", d["raison"])


def test_g2_apres_le_depart_la_base_decide(vrais):
    j = jours(vrais)
    a = {date: j[date]["decisions"]["A"] for date in j if date >= "2026-10-29"}
    assert a["2026-11-01"]["part_tenue"] == 0
    assert a["2026-11-02"]["ordres"] == [
        {"action": "acheter", "prix": 45000.0, "raison": "Tendance"}
    ]
    assert a["2026-11-10"]["part_tenue"] == pytest.approx(1, abs=0.02)
    assert [o["action"] for o in a["2026-11-20"]["ordres"]] == ["vendre"]
    assert all(d["part_tenue"] == 0 for date, d in a.items() if date >= "2026-11-20")
    # E n'a rien acheté : le vrai bot ne garde rien, même quand le rejeu tient encore.
    e = [j[date]["decisions"]["E"] for date in a]
    assert all(d["part_tenue"] == 0 and d["action"] in ("attendre", "acheter") for d in e)
    ecarts = [d["rejeu"] for d in e if "rejeu" in d]
    assert any(r["part_investie"] > 0.5 for r in ecarts)


def test_g2_la_page_lit_les_departs_et_ne_dessine_que_les_vrais_ordres(vrais):
    film = vrais[0]
    assert film["donnees"]["departs_reels"]["A"].startswith("2026-10-30T23:47:55")
    assert film["donnees"]["bases_illisibles"] == ["F"]
    r = noyau(
        film, "return [F.depart, F.ordres, F.t.map(t => new Date(t).toISOString().slice(0, 10))];"
    )
    depart, ordres, dates = r
    assert [depart[b] and dates[depart[b]] for b in "AEF"] == ["2026-10-29", "2026-10-29", None]
    vrais_a = [(dates[o["i"]], o["action"]) for o in ordres["A"] if o["reel"]]
    assert vrais_a == [("2026-11-02", "acheter"), ("2026-11-20", "vendre")]
    assert not [o for o in ordres["A"] if not o["reel"] and dates[o["i"]] >= "2026-10-29"]
    page = interface.page(vrais)
    assert "Rejeu, argent fictif." in page and "Début réel" in page and "Aurait acheté" in page


# --- M1 et m8 : une zone compte jusqu'à sa vraie limite --------------------------------------


def test_m1_la_limite_dite_est_celle_du_moteur(vrais):
    """Chaque jour, une zone active n'a pas dépassé la limite affichée."""
    for film in vrais:
        faux = noyau(
            film,
            """
          let n = 0; const faux = [];
          for (let i = 0; i < F.n; i++) for (const o of N.actives(F, i)) {
            if (o.type !== "support" && o.type !== "resistance") continue;
            const l = N.limite(F, o, i); n++;
            if (o.sens * (F.c[i] - l) < -0.006) faux.push([i, o.id, F.c[i], l]);
          }
          return [n > 500, faux];""",
        )
        assert faux == [True, []]


def test_m1_eth_le_24_decembre(vrais):
    jour = jours(vrais, 1)["2026-12-24"]
    texte = reponse(jour, "niveaux")
    assert "le cours finit au-dessus de la zone, de 1 504 à 1 544" in texte.replace("\u202f", " ")
    assert "Elle compte encore jusqu'à 1 593" in texte.replace("\u202f", " ")
    zones = [
        o for o in vrais[1]["observations"]
        if o["id"] in jour["actives"] and o["type"] == "resistance"
    ]  # fmt: skip
    assert zones and all(
        o["invalidation"] > max(p for _, p in o["dessin"][0]["points"]) for o in zones
    )
    assert not any("maintenant" in o["constat"] for o in zones)


def test_m8_une_zone_active_est_toujours_dite(vrais):
    for k, film in enumerate(vrais):
        for date, jour in jours(vrais, k).items():
            if {i.split(":")[0] for i in jour["actives"]} & {"support", "resistance"}:
                assert "Aucun support" not in reponse(jour, "niveaux"), (film["paire"], date)


# --- M2 : modèle périmé et bougies hors ligne -----------------------------------------------


def test_m2_les_deux_pages_disent_ce_qui_est_vieux():
    donnees = {
        "fraiches": False, "telechargees_le": "2026-12-24T18:02:00+00:00",
        "prevision_perimee": True, "modele_jusqu_au": "2026-12-01",
    }  # fmt: skip
    lus = {
        c: {"date": "2026-12-24", "score": 0.1, "part_voulue": 0.5, "parts": {}, "bougies": [], "figures": [], "donnees": donnees}
        for c in ("BTC", "ETH")
    }  # fmt: skip
    d = direct.preparer({}, cours(), True, {}, MAINTENANT, lus)
    alertes = " ".join(d["alertes"])
    assert "Bougies hors ligne depuis le 24 décembre 2026 à 19:02" in alertes
    assert "il n'apprend plus depuis le 1er décembre 2026" in alertes
    page = interface.page([])
    assert "Bougies hors ligne depuis le" in page and "Modèle de prévision périmé" in page
    for lu in lus.values():
        lu["donnees"] = {**donnees, "fraiches": True, "prevision_perimee": False}
    assert direct.preparer({}, cours(), True, {}, MAINTENANT, lus)["alertes"] == []


def test_m2_la_commande_des_modeles(tmp_path, monkeypatch, capsys):
    import modeles

    reglages = tmp_path / "reglages.py"
    reglages.write_text('A = 1\nFIN_DONNEES = "2026-11"\n')
    monkeypatch.setattr(modeles, "REGLAGES", reglages)
    monkeypatch.setattr(modeles, "COMMANDE", ["false"])
    assert modeles.main(maintenant=datetime(2026, 12, 25, tzinfo=UTC)) == 0  # déjà à jour
    janvier = datetime(2027, 1, 3, tzinfo=UTC)
    assert modeles.main(voir=True, maintenant=janvier) == 0
    assert '"2026-11"' in reglages.read_text()
    assert modeles.main(maintenant=janvier) == 1  # échec : la date d'avant revient
    assert '"2026-11"' in reglages.read_text()
    monkeypatch.setattr(modeles, "COMMANDE", ["true"])
    assert modeles.main(maintenant=janvier) == 0
    assert reglages.read_text() == 'A = 1\nFIN_DONNEES = "2026-12"\n'


# --- M3 : « agité » se compare à la dernière année --------------------------------------------


def test_m3_agite_est_toujours_au_dessus_du_milieu():
    from etude import force

    lignes = pd.DataFrame({"paire": "BTC/USDT", "segment": 0}, index=range(1500))
    prevision = np.exp(np.random.default_rng(3).normal(size=1500).cumsum() / 20)
    noms = [force.nommer_rang(p) for p in force.rang(prevision, lignes)]
    milieu = force.milieu(prevision, lignes)
    agites = [prevision[i] >= milieu[i] for i, nom in enumerate(noms) if nom == "agité"]
    assert len(agites) > 100 and all(agites)


def test_m3_la_page_ne_dit_plus_agite_tous_les_jours():
    page = interface.page([])
    assert "Marché agité : " not in page and "Quand le marché s’agite, " in page
    assert "habitude_pct" not in page and "annee_pct" in page


# --- M4 : la part tenue de A -------------------------------------------------------------------


def test_m4_a_ne_tient_jamais_plus_de_cent_pour_cent(tmp_path):
    """A gagne beaucoup sur l'ETH, puis met la moitié de tout son capital sur le BTC."""
    gagne = ("ETH/USDT", [("2026-11-02", "buy", 1000, 0.99, "x"), ("2026-11-20", "sell", 4000, 0.99, "x")])  # fmt: skip
    achat = ("BTC/USDT", [("2026-12-10", "buy", 45000, 2470 / 45000, "x")])
    base = direct.lire_base(fabriquer(tmp_path / "A.db", [], [gagne, achat]))
    d = direct.preparer({"A": base}, cours(btc=45000), True, {"A": True}, MAINTENANT)
    texte = d["bots"][0]["decisions"][0]["texte"]
    tenue = int(re.search(r"[Tt]ient (\d+)", texte)[1])
    assert 95 <= tenue <= 100, texte


# --- M5 : un seul compte ------------------------------------------------------------------------


def test_m5_les_deux_etapes_comptent_pareil():
    from test_cerveau import ETH, FauxAvis, film

    vus = 0
    for jour in film(ETH, debut="2023-12-25", avis=FauxAvis())["jours"]:
        compte = re.search(r"Aucun des (\d+) indices", reponse(jour, "preuves"))
        camps = r"(\d+) indices? pour la hausse, (\d+) pour la baisse"
        hausse, baisse = map(int, re.search(camps, reponse(jour, "confluence")).groups())
        if compte:
            vus += 1
            assert hausse + baisse == int(compte[1]), jour["date"]
    assert vus > 300


# --- M6 : un nom dit un évènement, et son âge ------------------------------------------------------

ETATS = (
    "RSI au-dessus de 50", "RSI sous 50", "Moyennes rangées pour la hausse",
    "Moyennes rangées pour la baisse", "Cours au-dessus de la moyenne 200",
    "Cours sous la moyenne 200", "Toutes les unités montent", "Toutes les unités baissent",
)  # fmt: skip


def test_m6_aucun_nom_ne_dit_un_etat():
    assert not {t.nom for t in REGISTRE.values()} & set(ETATS)


def test_m6_un_indice_dit_toujours_son_age(vrais):
    vus = 0
    for k in range(2):
        for date, jour in jours(vrais, k).items():
            for etape in jour["raisonnement"]:
                for camp in re.findall(r"Pour la (?:hausse|baisse) : ([^.]*)\.", etape["reponse"]):
                    vus += 1
                    assert re.search(
                        r"\((?:il y a \d+ j|hier|aujourd'hui)\)( et \d+ autres?)?$", camp
                    ), (date, camp)
    assert vus > 1000


def test_m6_l_ordre_des_moyennes_dit_vrai(vrais):
    vus = 0
    for film in vrais:
        rang = {b[0]: i for i, b in enumerate(film["bougies"])}
        courbes = [film["courbes"][f"moyenne_{n}"] for n in (20, 50, 200)]
        for o in film["observations"]:
            if not o["type"].startswith("moyennes_alignees_"):
                continue
            m20, m50, m200 = (c[rang[o["vu_le"]]] for c in courbes)
            sens = 1 if m20 > m50 > m200 else -1 if m20 < m50 < m200 else 0
            range_ = {1: "hausse", -1: "baisse"}[sens]
            vus += 1
            if sens == o["sens"]:
                assert o["nom"] == f"Les moyennes se rangent pour la {range_}", o["vu_le"]
            else:  # la règle compte encore l'ancien ordre : le texte doit le dire
                assert o["nom"] == f"Moyennes : {range_} pas encore confirmée", o["vu_le"]
                assert f"passent dans l'ordre d'une {range_}" in o["constat"]
    assert vus > 20


def test_aucune_distance_de_zero_pour_cent(vrais):
    for k in range(2):
        for date, jour in jours(vrais, k).items():
            for etape in jour["raisonnement"][:3]:
                assert not re.search(r"\b0,0 % (plus|au-)", etape["reponse"]), (date, etape)


# --- M7 : une seule source pour les bougies et les figures ------------------------------------------


def test_m7_le_carnet_montre_les_formes_du_moteur(vrais):
    assert "detection" not in (RACINE / "scripts/carnet_direct.py").read_text().split('"""', 2)[2]
    for crypto, lu in direct.derniers_jours(vrais).items():
        film = next(f for f in vrais if f["paire"].startswith(crypto))
        for cle, famille, n in (("bougies", "bougie", 7), ("figures", "figure", 30)):
            debut = pd.Timestamp("2026-12-24") - pd.Timedelta(days=n - 1)
            attendus = sorted(
                (e["date"], o["nom"].split(" (")[0])
                for o in film["observations"] if o["famille"] == famille
                for e in o["etapes"] if e["statut"] == "confirmee" and pd.Timestamp(e["date"]) >= debut
            )  # fmt: skip
            assert sorted((f"{s['date']:%Y-%m-%d}", s["nom"]) for s in lu[cle]) == attendus


# --- Mineurs ---------------------------------------------------------------------------------------


def test_m1_mineur_le_jour_de_depart_se_compare_en_heure_de_paris(tmp_path):
    bases = {}
    for bot, depart in (("A", "2026-12-24 23:47:55"), ("E", "2026-12-25 00:14:00")):
        chemin = fabriquer(tmp_path / f"{bot}.db", [])
        with closing(sqlite3.connect(chemin)) as base, base:
            base.execute("UPDATE KeyValueStore SET datetime_value = ?", (depart,))
        bases[bot] = direct.lire_base(chemin)
    d = direct.preparer(bases, cours(), True, {"A": True, "E": True}, MAINTENANT)
    assert len(d["bots"]) == 3
    assert "pas commencé le même jour" not in " ".join(d["classement"]["notes"])


def test_m2_mineur_f_attend_la_bougie_du_btc():
    from freqtrade.exceptions import StrategyError
    from lecture_graphique import PrudentE

    eth = BOUGIES["ETH/USDT"]
    PrudentE._meme_cloture("ETH/USDT", eth, BTC)
    with pytest.raises(StrategyError, match="Attente"):
        PrudentE._meme_cloture("ETH/USDT", eth, BTC.iloc[:-1])


def test_m3_mineur_la_volatilite_a_un_seul_sens(vrais):
    """« Volatilité » parle des 14 derniers jours. « Agité » parle des 10 prochains."""
    for jour in jours(vrais).values():
        assert not re.search(
            r"[Vv]olatilité (faible|normale|forte|calme|agitée)", reponse(jour, "volume")
        )
    assert "Mouvement attendu : " in interface.page([])


def test_m4_mineur_un_camp_presque_vide_n_est_pas_rien(vrais):
    i = len(vrais[1]["bougies"]) - 1
    b = noyau(vrais[1], f"return N.balance(F, {i});")
    assert b["hausse"] == 0 and b["presque"] == {"hausse": True, "baisse": False}


def test_m5_mineur_une_phrase_claire_pour_le_prix_qui_annule():
    page = interface.page([])
    assert "Faux au-dessus" not in page and "Faux sous" not in page
    assert "Ne tient plus au-dessus de" in page


def test_m6_mineur_aucun_nom_coupe_sur_le_graphique():
    """Les collisions elles-mêmes se mesurent dans un navigateur : interface/controle.cjs, 2 bis."""
    assert "nomCourt" not in interface.page([]) and "obstacles(" in interface.page([])


def test_m7_mineur_textes(vrais):
    page = interface.page([])
    assert "quand elle retombe" not in page and "1er" in page
    for k in range(2):
        for jour in jours(vrais, k).values():
            assert not re.search(r"(hausse|baisse) de 0,0 %", reponse(jour, "bougies"))
