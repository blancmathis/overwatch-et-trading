import gzip
import hashlib
import json
import re
import sqlite3
from contextlib import closing

import carnet
import carnet_direct as direct
import carnet_textes as textes
import openpyxl
import pandas as pd
import pytest
import requests
from backtests import CAPITAL, COUT, RACINE
from bases_fabriquees import (
    BASES,
    FERME_AJUSTE,
    JAMAIS_REMPLI,
    MAINTENANT,
    OUVERT_AJUSTE,
    cours,
    fabriquer,
)
from tendance_figures import TendanceA


def tout(bases, c=None, films=None):
    marche = {cle: base is not None for cle, base in bases.items()}
    return direct.preparer(bases, c or cours(), True, marche, MAINTENANT, films)


def preparer(tmp_path, nom, c=None):
    """Le bot A seul, comme avant les bots E et F."""
    base = direct.lire_base(fabriquer(tmp_path / f"{nom}.db", BASES[nom]))
    return tout({"A": base}, c)["bots"][0]


@pytest.fixture
def trois(tmp_path):
    """A simple, E et F avec des ordres multiples, au vrai format de Freqtrade."""
    return {
        "A": direct.lire_base(fabriquer(tmp_path / "A.db", BASES["stop"])),
        "E": direct.lire_base(fabriquer(tmp_path / "E.db", [], [FERME_AJUSTE])),
        "F": direct.lire_base(fabriquer(tmp_path / "F.db", [], [OUVERT_AJUSTE, JAMAIS_REMPLI])),
    }


# Calculs à la main : quantité × (sortie × 0,9965 − entrée × 1,0035).
GAIN_BTC = 0.02 * (46000 * 0.9965 - 40000 * 1.0035)  # 113,98
PERTE_ETH = 0.4 * (1900 * 0.9965 - 2000 * 1.0035)  # −45,46
PERTE_STOP = 0.4 * (1600 * 0.9965 - 2000 * 1.0035)  # −165,04
LATENT_BTC = 0.02 * (50000 * 0.9965 - 40000 * 1.0035)  # 193,70


@pytest.mark.parametrize(
    ("nom", "fermes", "ouverts", "realise", "latent"),
    [
        ("vide", 0, 0, 0, 0),
        ("ouverte", 0, 1, 0, LATENT_BTC),
        ("fermes", 2, 0, GAIN_BTC + PERTE_ETH, 0),
        ("stop", 2, 1, GAIN_BTC + PERTE_STOP, LATENT_BTC),
    ],
)
def test_quatre_bases(tmp_path, nom, fermes, ouverts, realise, latent):
    d = preparer(tmp_path, nom)
    assert (len(d["trades"]), len(d["positions"])) == (fermes, ouverts)
    assert d["realise"] == pytest.approx(realise, abs=0.011)
    assert d["latent"] == pytest.approx(latent, abs=0.011)
    assert d["valeur"] == pytest.approx(CAPITAL + realise + latent, abs=0.021)
    assert d["depart"] == "2026-10-30T23:47:55.510276Z"


def test_details_des_trades(tmp_path):
    gagnant, stop = preparer(tmp_path, "stop")["trades"]
    assert gagnant["duree"] == 20  # jours du calendrier, malgré les secondes de décalage
    assert gagnant["raison_entree"] == "Cours au-dessus de sa moyenne de 200 jours"
    assert gagnant["raison_sortie"] == "Cours passé sous sa moyenne de 200 jours"
    assert gagnant["frais"] == pytest.approx(0.02 * 86000 * COUT, abs=0.01)
    assert stop["raison_sortie"] == "Arrêt de sécurité, 20 % sous le prix d'achat moyen"
    assert stop["phrase"].endswith("L'arrêt de sécurité a déclenché la vente.")


def test_raison_du_vide_et_decisions(tmp_path):
    def noms(bot):
        return [d["nom"] for d in bot["decisions"]]

    dessous = preparer(tmp_path, "vide", cours(btc=40000))
    assert "BTC et ETH sont sous leur moyenne" in dessous["pourquoi"]
    assert noms(dessous) == ["Attendre", "Attendre"]
    (tmp_path / "vide.db").unlink()
    dessus = preparer(tmp_path, "vide")
    assert noms(dessus) == ["Acheter", "Attendre"]
    assert "BTC est au-dessus : achat attendu" in dessus["pourquoi"]
    assert noms(preparer(tmp_path, "ouverte"))[0] == "Garder"
    (tmp_path / "ouverte.db").unlink()
    assert noms(preparer(tmp_path, "ouverte", cours(btc=40000)))[0] == "Vendre"


def test_sans_base_ni_cours(tmp_path):
    rien = direct.lire_base(tmp_path / "rien.db")
    d = direct.preparer({"A": rien}, None, False, {"A": None}, MAINTENANT)
    assert [b["pourquoi"] for b in d["bots"]] == ["Pas encore lancé."] * 3
    assert all(b["valeur"] is None and not b["lance"] for b in d["bots"])
    assert d["classement"]["phrase"] == "Aucun bot n'est encore lancé."
    base = direct.lire_base(fabriquer(tmp_path / "ouverte.db", BASES["ouverte"]))
    a = direct.preparer({"A": base}, None, False, {"A": None}, MAINTENANT)["bots"][0]
    assert a["lance"] and a["valeur"] is None and a["positions"][0]["gain"] is None


def test_plusieurs_ordres_comme_freqtrade(tmp_path, trois):
    """Mise totale, prix moyens et gain juste, vérifiés contre le gain réalisé de Freqtrade."""
    _, e, f = tout(trois)["bots"]
    [ferme], [ouvert] = e["trades"], f["positions"]  # l'achat jamais rempli n'est pas une position
    assert ferme["mise"] == pytest.approx(0.010 * 40000 + 0.005 * 44000 + 0.004 * 42000)
    assert ferme["prix_entree"] == pytest.approx(788 / 0.019)
    assert ferme["prix_sortie"] == pytest.approx((0.006 * 48000 + 0.013 * 43000) / 0.019)
    a_la_main = (0.006 * 48000 + 0.013 * 43000) * 0.9965 - 788 * 1.0035
    assert ferme["gain"] == pytest.approx(a_la_main, abs=0.005)
    with closing(sqlite3.connect(tmp_path / "E.db")) as base:
        realise, clos, part = base.execute(
            "SELECT realized_profit, close_profit_abs, close_profit FROM trades"
        ).fetchone()
    assert ferme["gain"] == pytest.approx(realise, abs=0.005)
    assert ferme["gain_pct"] == pytest.approx(part, abs=1e-4)
    assert clos == pytest.approx(realise)
    assert ferme["nb_ordres"] == "3 achats, 2 ventes" and len(ferme["ordres"]) == 5
    assert ferme["raison_entree"] == "Cours au-dessus de sa moyenne de 200 jours ; part 40 %"

    assert ouvert["mise"] == 510 and ouvert["nb_ordres"] == "1 achat, 1 vente"
    latent = -510 * 1.0035 + 190 * 0.9965 + 0.20 * 1500 * 0.9965
    assert ouvert["gain"] == pytest.approx(latent, abs=0.005)
    assert f["valeur"] == pytest.approx(CAPITAL + latent, abs=0.011)
    # Part tenue : la valeur des ETH, sur la moitié du capital augmentée de ce gain.
    assert f["decisions"][1]["texte"].lower().endswith("manque.")


def test_classement_et_courbes(trois):
    d = tout(trois)
    a, e, f = d["bots"]
    assert [a["rang"], e["rang"], f["rang"]] == [1, 2, 3]
    assert d["classement"]["phrase"].startswith("Suiveur de tendance est en tête : +")
    assert any("trop peu pour juger" in n for n in d["classement"]["notes"])
    for bot in d["bots"]:
        moments = [m for m, _ in bot["courbe"]]
        assert bot["courbe"][0] == [bot["depart"].replace("Z", "") + "Z", CAPITAL]
        assert bot["courbe"][-1][1] == bot["valeur"] and moments == sorted(set(moments))
    # Le 18 novembre au soir, E tient 0,009 BTC à 45 000, après deux achats et une vente.
    soir = dict(e["courbe"])["2026-11-19T00:00:00Z"]
    flux = 288 * 0.9965 - 620 * 1.0035
    assert soir == pytest.approx(CAPITAL + flux + 0.009 * 45000 * 0.9965, abs=0.011)
    # Acheter et garder : même départ, mêmes frais.
    attendu = 1000 / (45000 * 1.0035) * 50000 * 0.9965 + 1000 / (1800 * 1.0035) * 1500 * 0.9965
    assert a["garder_pct"] == pytest.approx(attendu / CAPITAL - 1, abs=1e-4)
    assert d["garder"][-1][1] == pytest.approx(attendu, abs=0.01)


@pytest.mark.parametrize(("depart", "achat"), [("24T23:48", 1500), ("24T10:00", 1800)])
def test_acheter_et_garder_part_du_prix_du_depart(depart, achat):
    """La clôture la plus proche du départ, sinon la comparaison compte un jour de trop."""
    c = cours(btc=45000)
    clotures = {p: direct.tableau_bougies(v)["close"] for p, v in c["paires"].items()}
    garder = direct._garder(f"2026-12-{depart}:00Z", clotures, c)
    attendu = 1000 * 0.9965 / 1.0035 * (1 + 1500 / achat)
    assert garder[-1][1] == pytest.approx(attendu, abs=0.01)


def test_departs_differents(trois):
    trois["F"]["depart"] = "2026-12-09T10:00:00Z"
    d = tout(trois)
    assert "pas commencé le même jour" in d["classement"]["notes"][0]
    assert d["bots"][2]["courbe"][0] == ["2026-12-09T10:00:00Z", CAPITAL]


def test_base_absente_ou_illisible(tmp_path, monkeypatch):
    """Un bot pas encore lancé, ou qui démarre à peine, ne cache pas les deux autres."""
    fabriquer(tmp_path / "simulation_A.db", BASES["fermes"])
    sqlite3.connect(tmp_path / "simulation_F.db").execute("CREATE TABLE autre (x)").close()
    (tmp_path / "cours-direct.json").write_text(json.dumps(cours()))
    monkeypatch.setattr(direct, "bot_en_marche", lambda agent: True)
    d = direct.lire(tmp_path, tmp_path, reseau=False)
    a, e, f = d["bots"]
    assert len(a["trades"]) == 2 and a["rang"] == 1
    assert (e["lance"], e["marche"], e["pourquoi"]) == (False, None, "Pas encore lancé.")
    assert f["illisible"] and f["valeur"] is None and "pas pu être lue" in f["pourquoi"]
    assert d["classement"]["phrase"].startswith("Suiveur de tendance est seul en course")
    assert not (tmp_path / "simulation_E.db").exists()
    carnet.generer(tmp_path, d)
    bots = openpyxl.load_workbook(tmp_path / "trades-bot.xlsx", data_only=True)["Bots"]
    assert [bots.cell(n, 2).value for n in (5, 6, 7)] == [
        "En marche", "Pas encore lancé", "Base illisible",
    ]  # fmt: skip


def film(crypto, date, score, part):
    return {
        "paire": f"{crypto}/USDT",
        "jours": [{"date": date, "lecture": {"score": score}, "part_voulue": part}],
    }


def test_decisions_de_e_et_f(trois):
    """Ce que le film veut, comparé à ce que la base tient vraiment."""
    jour = "2026-12-24"
    films = direct.derniers_jours([film("BTC", jour, 0.10, 0.6), film("ETH", jour, 0.4, 0.8)])
    _, e, f = tout(trois, films=films)["bots"]
    assert [d["nom"] for d in e["decisions"]] == ["Acheter", "Attendre"]
    assert e["decisions"][0]["texte"] == "Veut 60\u00a0%, tient 0\u00a0%"
    # F : +0,10 garde un achat, mais n'en ouvre pas un neuf.
    assert [d["nom"] for d in f["decisions"]] == ["Attendre", "Renforcer"]
    # Un film en retard ne décide rien.
    films["ETH"]["date"] = "2026-12-20"
    vieux = tout(trois, films=films)["bots"][2]["decisions"][1]
    assert (vieux["nom"], vieux["texte"][-11:]) == ("À venir", "20/12/2026.")
    # Sans film, seule la règle de la moyenne est connue.
    _, e, f = tout(trois)["bots"]
    assert [d["nom"] for d in e["decisions"]] == ["À venir", "Attendre"]
    assert [d["nom"] for d in f["decisions"]] == ["À venir", "À venir"]


def test_meme_moyenne_et_meme_regle_que_le_bot(tmp_path):
    for btc in (40000, 50000):
        df = direct.tableau_bougies(cours(btc=btc)["paires"]["BTC/USDT"]).assign(volume=1.0)
        bot = TendanceA({"stake_currency": "USDT"})
        ligne = bot.populate_entry_trend(bot.populate_indicators(df, {}), {}).iloc[-1]
        m = direct.analyser("BTC/USDT", cours(btc=btc)["paires"]["BTC/USDT"])
        assert m["moyenne"] == pytest.approx(ligne["moyenne_200"])
        achete = textes.decision("A", m, 0.0)["nom"] == "Acheter"
        assert achete == (ligne.get("enter_long") == 1)


def test_base_lue_sans_etre_modifiee(tmp_path):
    chemin = fabriquer(tmp_path / "stop.db", BASES["stop"])

    def empreintes():
        # -shm ne contient que les verrous de SQLite : tout lecteur y inscrit le sien.
        return {
            f.name: None
            if f.name.endswith("-shm")
            else (hashlib.sha256(f.read_bytes()).hexdigest(), f.stat().st_mtime_ns)
            for f in tmp_path.iterdir()
        }

    avant = empreintes()
    assert "stop.db-wal" in avant  # comme pendant que le bot tourne
    assert len(direct.lire_base(chemin)["trades"]) == 3
    assert empreintes() == avant

    # Bot arrêté proprement : tout est dans le fichier principal, et la lecture ne crée rien.
    with closing(sqlite3.connect(chemin)) as base:
        base.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for suffixe in ("-wal", "-shm"):
        chemin.with_name(chemin.name + suffixe).unlink()
    avant = empreintes()
    assert len(direct.lire_base(chemin)["trades"]) == 3
    assert empreintes() == avant and list(avant) == ["stop.db"]


def comparer_site_et_excel(tmp_path, d):
    """Mêmes trades et mêmes totaux dans la page, la feuille En direct et la feuille Bots."""
    carnet.generer(tmp_path, d)
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    page = json.loads(re.search(r'id="donnees">(.*?)</script>', html, re.DOTALL)[1])["direct"]
    excel = pd.read_excel(tmp_path / "trades-bot.xlsx", sheet_name="En direct", header=3)
    bots = openpyxl.load_workbook(tmp_path / "trades-bot.xlsx", data_only=True)["Bots"]
    total = 0
    for n, bot in enumerate(page["bots"], 5):
        if not bot["lance"]:
            assert bots.cell(n, 2).value == "Pas encore lancé" and bots.cell(n, 7).value is None
            continue
        attendu = bot["positions"] + bot["trades"]
        total += len(attendu)
        lignes = excel[excel["Bot"] == f"{bot['cle']} {bot['nom']}"].set_index("N°")
        assert sorted(lignes.index) == sorted(t["numero"] for t in attendu)
        for t in attendu:
            ligne = lignes.loc[t["numero"]]
            assert ligne["État"] == ("Ouvert" if t in bot["positions"] else "Fermé")
            assert ligne["Mise totale (USDT)"] == pytest.approx(t["mise"])
            assert ligne["Gain ou perte (USDT)"] == pytest.approx(t["gain"])
            assert (ligne["Raison d'entrée"], ligne["Ordres"]) == (
                t["raison_entree"], t["nb_ordres"],
            )  # fmt: skip
        assert lignes["Gain ou perte (USDT)"].sum() == pytest.approx(bot["valeur"] - CAPITAL)
        assert [bots.cell(n, c).value for c in (4, 5, 6, 7, 9, 10, 11)] == pytest.approx(
            [CAPITAL, bot["realise"], bot["latent"], bot["valeur"], bot["rang"]]
            + [len(bot["trades"]), len(bot["positions"])]
        )
    assert len(excel) == max(total, 1)
    if not total:
        assert excel["Bot"].tolist() == ["Aucun trade pour l'instant."]


@pytest.mark.parametrize("nom", BASES)
def test_meme_chiffres_dans_le_site_et_l_excel(tmp_path, nom):
    base = direct.lire_base(fabriquer(tmp_path / f"{nom}.db", BASES[nom]))
    comparer_site_et_excel(tmp_path, tout({"A": base}))


def test_trois_bots_dans_le_site_et_l_excel(tmp_path, trois):
    comparer_site_et_excel(tmp_path, tout(trois))


def test_page_analyse_et_films_abimes(tmp_path, trois, capsys):
    """Une commande écrit tout. Un film abîmé garde l'ancienne page et ne bloque pas le carnet."""
    d, chemin = tout(trois), tmp_path / "films.json.gz"
    carnet.generer(tmp_path, d, carnet.lire_films(chemin))
    assert not (tmp_path / "analyse.html").exists()
    assert '"analyse":false' in (tmp_path / "index.html").read_text(encoding="utf-8")

    chemin.write_bytes(gzip.compress(json.dumps([film("BTC", "2026-12-24", 0.1, 0.5)]).encode()))
    carnet.generer(tmp_path, d, carnet.lire_films(chemin))
    analyse = (tmp_path / "analyse.html").read_bytes()
    assert b"default-src 'none'" in analyse
    assert '"analyse":true' in (tmp_path / "index.html").read_text(encoding="utf-8")

    chemin.write_bytes(chemin.read_bytes()[:-20])
    (tmp_path / "index.html").unlink()
    carnet.generer(tmp_path, d, carnet.lire_films(chemin))
    carnet.generer(tmp_path, d, [{"paire": "BTC/USDT", "observations": 3}])
    assert "Films illisibles" in (erreurs := capsys.readouterr().err)
    assert "Films inattendus" in erreurs
    assert (tmp_path / "analyse.html").read_bytes() == analyse
    assert (tmp_path / "index.html").exists()


def test_ecriture_atomique(tmp_path, monkeypatch):
    d = tout({"A": direct.lire_base(fabriquer(tmp_path / "vide.db", BASES["vide"]))})
    carnet.generer(tmp_path, d)
    avant = {f.name: f.read_bytes() for f in tmp_path.glob("[it]*")}

    def casse(*a):
        raise RuntimeError

    monkeypatch.setattr(carnet, "page", casse)
    with pytest.raises(RuntimeError):
        carnet.generer(tmp_path, d | {"capital": 1.0})
    assert {f.name: f.read_bytes() for f in tmp_path.glob("[it]*")} == avant
    assert not list(tmp_path.glob(".*.tmp"))


class Reponse:
    def __init__(self, bougies):
        self.bougies = bougies

    def raise_for_status(self):
        pass

    def json(self):
        return self.bougies


def binance(jours=300, trou=None):
    """Réponse au format Binance : des jours clôturés, puis la bougie du 25 décembre en cours."""
    dates = pd.date_range(end="2026-12-25", periods=jours + 1)
    ms = [int(d.timestamp() * 1000) for d in dates]
    bougies = [[m, "100", "110", "90", "105", "1", m + 86399999] for m in ms]
    bougies[-1][4] = "999"
    return [b for i, b in enumerate(bougies) if i != trou]


def test_bougie_du_jour_seulement_pour_le_prix(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: Reponse(binance()))
    c, frais = direct.lire_cours(tmp_path / "cours.json", MAINTENANT)
    btc = c["paires"]["BTC/USDT"]
    assert frais and btc["prix"] == 999 and len(btc["bougies"]) == 300
    assert max(b[3] for b in btc["bougies"]) == 105
    assert direct.analyser("BTC/USDT", btc)["date"] == pd.Timestamp("2026-12-24")


@pytest.mark.parametrize("panne", ["réseau", "trou", "trop court"])
def test_panne_garde_les_derniers_cours(tmp_path, monkeypatch, panne):
    def get(*a, **k):
        if panne == "réseau":
            raise requests.ConnectionError
        return Reponse(binance(trou=50) if panne == "trou" else binance(jours=150))

    monkeypatch.setattr(requests, "get", get)
    cache = tmp_path / "cours.json"
    assert direct.lire_cours(cache, MAINTENANT) == (None, False)
    anciens = cours() | {"date": "2026-12-24T10:00:00+00:00"}
    cache.write_text(json.dumps(anciens))
    assert direct.lire_cours(cache, MAINTENANT) == (anciens, False)


def test_capital_egal_a_la_configuration():
    config = json.loads((RACINE / "user_data" / "config.json").read_text())
    assert (config["dry_run_wallet"], config["fee"]) == (CAPITAL, COUT)
