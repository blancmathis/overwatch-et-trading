"""La page « À toi d'abord » : rien du bot avant l'étape 3, rien du futur avant l'étape 4."""

import hashlib
import http.client
import json
import random
import re
import threading

import numpy as np
import pandas as pd
import pytest
import requests
import test_cerveau

from analyse import cerveau
from essais import cours, lecture, parcours
from essais.carnet import Carnet
from essais.parcours import Parcours
from essais.serveur import Serveur

MAINTENANT = int(pd.Timestamp("2026-12-25T10:07:30Z").timestamp() * 1000)
REPONSE = {
    "tendance": "monte",
    "niveaux": [100.0],
    "figures": ["triangle", "bougie_hausse"],
    "elan": "haut",
    "volume": "normal",
    "direction": "monte",
    "action": "acheter",
    "faux": 90.0,
    "note": "une idée",
}
OUVERT = {"id", "mode", "paire", "unite", "etape", "reponse", "bougies", "en_cours"}


class Bourse:
    """Des cours fabriqués, sans réseau. Elle note chaque demande."""

    def __init__(self):
        self.heure, self.demandes, self.panne, self.graine = MAINTENANT, [], False, 0
        self.change_apres = None

    def bougie(self, unite, k):
        pas = cours.pas_ms(unite)
        futur = self.change_apres is not None and k * pas > self.change_apres
        vague = 1 + 0.2 * np.sin(k / 37) + 0.05 * np.sin(k / 5.3) + 0.012 * np.sin(k * k % 97)
        c = 100 * vague * (3 if futur else 1)
        o = c * (1 + 0.01 * np.sin(k * 7.7))
        haut, bas = max(o, c) * 1.006, min(o, c) * 0.994
        volume = 1000 * (1.5 + np.sin(k * 1.9))
        return [k * pas, *(float(x) for x in (o, haut, bas, c, volume)), (k + 1) * pas - 1]

    def lire(self, paire, unite, limite, debut=None, fin=None):
        self.demandes.append({"unite": unite, "debut": debut, "fin": fin})
        if self.panne:
            raise cours.PasDeReseau("Les cours de Binance ne répondent pas.")
        pas = cours.pas_ms(unite)
        dernier = min(fin if fin is not None else self.heure, self.heure) // pas
        premier = dernier - limite + 1 if debut is None else -(-debut // pas)
        fin_page = min(dernier, premier + limite - 1)
        return [self.bougie(unite, k) for k in range(premier, fin_page + 1)]


class Client:
    def __init__(self, dossier):
        self.bourse = Bourse()
        self.parcours = Parcours(
            Carnet(dossier / "essais.db"),
            lire=self.bourse.lire,
            heure=lambda: self.bourse.heure,
            hasard=random.Random(3),
        )
        self.serveur = Serveur(self.parcours, port=0, site=dossier / "site")
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def demander(self, methode, chemin, corps=None, **entetes):
        lien = http.client.HTTPConnection("127.0.0.1", self.serveur.server_port, timeout=20)
        entetes = {k.replace("_", "-"): v for k, v in entetes.items()}
        if methode == "POST":
            entetes = {"Content-Type": "application/json"} | entetes
            corps = corps if isinstance(corps, str) else json.dumps(corps or {})
        lien.request(methode, chemin, corps, entetes)
        rendu = lien.getresponse()
        texte = rendu.read().decode()
        lien.close()
        entetes_rendus = "\n".join(f"{k}: {v}" for k, v in rendu.getheaders() if k != "Date")
        return rendu.status, texte, entetes_rendus

    def json(self, methode, chemin, corps=None, attendu=200):
        code, texte, _ = self.demander(methode, chemin, corps)
        assert code == attendu, texte
        return json.loads(texte)

    def ouvrir(self, mode="surprise", paire="ETH/USDT", unite="15m"):
        return self.json("POST", "/api/essais", {"mode": mode, "paire": paire, "unite": unite}, 201)


@pytest.fixture
def client(tmp_path):
    client = Client(tmp_path)
    yield client
    client.serveur.shutdown()
    client.serveur.server_close()


def bougies(nom):
    return pd.read_csv(test_cerveau.DONNEES / f"{nom}.csv.gz", parse_dates=["date"])


def nombres(valeur):
    if isinstance(valeur, dict):
        return [x for v in valeur.values() for x in nombres(v)]
    if isinstance(valeur, list):
        return [x for v in valeur for x in nombres(v)]
    return [valeur] if isinstance(valeur, int | float) and not isinstance(valeur, bool) else []


def sans_date(texte, entetes=""):
    """Ni heure en millisecondes ou en secondes, ni date écrite."""
    assert not [n for n in nombres(json.loads(texte)) if abs(n) > 1e8], texte[:300]
    # Les prix à virgule sont retirés d'abord : 2023.51 n'est pas une année.
    mots = re.sub(r"-?\d+\.\d+(e-?\d+)?", "", texte)
    assert not re.search(r"20[12]\d-\d\d|\d\d/\d\d/20|\b20[12]\d\b", mots + entetes)
    assert not re.search(
        r"janvier|février|\bmars\b|avril|\bmai\b|juin|juillet|août|septembre|octobre|novembre|décembre",
        texte,
    )


# --- La règle dure : pas de fuite -------------------------------------------------------


@pytest.mark.parametrize(
    "fuite", [1704067200000, 1704067200, "2024-01-01", "le 3 mars", 2024, "01/02/2024"]
)
def test_le_controle_des_dates_voit_une_fuite(fuite):
    sans_date(json.dumps({"prix": [2024.51, 1999.2]}))
    with pytest.raises(AssertionError):
        sans_date(json.dumps({"x": fuite}))


@pytest.mark.parametrize("unite", list(cours.UNITES))
def test_une_surprise_ne_dit_rien_du_futur_ni_du_bot_avant_l_heure(client, unite, monkeypatch):
    instant = {}
    analyser = lecture.analyser
    monkeypatch.setattr(lecture, "analyser", lambda *_: pytest.fail("analyse avant l'étape 3"))
    code, texte, entetes = client.demander(
        "POST", "/api/essais", {"mode": "surprise", "paire": "ETH/USDT", "unite": unite}
    )
    ouvert = json.loads(texte)
    assert code == 201
    assert set(ouvert) == OUVERT
    assert ouvert["en_cours"] is None
    sans_date(texte, entetes)
    cle = ouvert["id"]
    instant = client.parcours.carnet.un(cle)["instant"]
    chemin = f"/api/essais/{cle}"

    # Étapes 1 et 2 : ni l'essai repris, ni la réponse, ni le carnet, ni un refus ne parlent trop.
    for methode, adresse, corps, attendu, cles in [
        ("GET", chemin, None, 200, OUVERT),
        ("POST", chemin + "/analyse", {}, 409, {"erreur"}),
        ("POST", chemin + "/suite", {}, 409, {"erreur"}),
        ("POST", chemin + "/reponse", REPONSE, 200, {"id", "etape", "reponse"}),
        ("GET", chemin, None, 200, OUVERT),
        ("POST", chemin + "/suite", {}, 409, {"erreur"}),
    ]:
        code, texte, entetes = client.demander(methode, adresse, corps)
        assert (code, set(json.loads(texte))) == (attendu, cles)
        sans_date(texte, entetes)
    ligne = client.json("GET", "/api/carnet")["essais"][0]
    assert ligne["instant"] is ligne["bot"] is ligne["resultat"] is None

    # Étape 3 : l'analyse, toujours sans date ni bougie d'après.
    monkeypatch.setattr(lecture, "analyser", analyser)
    code, texte, entetes = client.demander("POST", chemin + "/analyse", {})
    assert (code, set(json.loads(texte))) == (200, {"id", "etape", "analyse"})
    sans_date(texte, entetes)
    code, texte, entetes = client.demander("GET", chemin)
    assert set(json.loads(texte)) == OUVERT | {"analyse"}
    sans_date(texte, entetes)
    ligne = client.json("GET", "/api/carnet")["essais"][0]
    assert ligne["bot"]
    assert ligne["instant"] is ligne["resultat"] is None

    # Le serveur lui-même n'a jamais demandé la suite.
    assert all(d["debut"] is None and d["fin"] == instant for d in client.bourse.demandes)

    # Étape 4 : la suite, la date, le résultat.
    fini = client.json("POST", chemin + "/suite")
    assert fini["temps"][-1] == instant
    assert len(fini["suite"]["bougies"]) == parcours.SUITE
    assert fini["suite"]["temps"][0] == instant + cours.pas_ms(unite)
    assert fini["resultat"]["issue"] in ("monte", "baisse", "pas_bouge")
    assert client.json("GET", chemin)["resultat"] == fini["resultat"]
    assert client.json("GET", "/api/carnet")["essais"][0]["resultat"] == fini["resultat"]


def test_changer_le_futur_ne_change_rien_avant_l_etape_4(client):
    """Mêmes réponses, au caractère près, quand toutes les bougies d'après l'instant triplent."""
    cle = client.ouvrir()["id"]
    chemin = f"/api/essais/{cle}"
    avant = client.demander("GET", chemin)
    client.bourse.change_apres = client.parcours.carnet.un(cle)["instant"]
    assert client.demander("GET", chemin) == avant
    client.json("POST", chemin + "/reponse", REPONSE)
    essai = client.parcours.carnet.un(cle)
    change = client.parcours._lire_le_bot(essai)
    client.bourse.change_apres = None
    assert client.parcours._lire_le_bot(essai) == change


def test_le_direct_ne_dit_rien_du_bot_avant_l_etape_3(client, monkeypatch):
    monkeypatch.setattr(lecture, "analyser", lambda *_: pytest.fail("analyse avant l'étape 3"))
    vu = client.json("GET", "/api/cours?paire=BTC/USDT&unite=15m")
    assert set(vu) == {"bougies", "temps", "en_cours"}
    ouvert = client.ouvrir("direct", "BTC/USDT")
    assert set(ouvert) == OUVERT | {"temps"}
    chemin = f"/api/essais/{ouvert['id']}"
    assert set(client.json("POST", chemin + "/reponse", REPONSE)) == {"id", "etape", "reponse"}
    assert set(client.json("GET", chemin)) == OUVERT | {"temps"}


def test_la_page_ne_contient_aucune_analyse(client):
    code, page, entetes = client.demander("GET", "/")
    assert code == 200
    assert "À toi d’abord" in page
    assert "connect-src 'self'" in entetes
    assert not re.search(r"/\*__|__FILMS__|src=.http|href=.https", page)


# --- La réponse est figée ---------------------------------------------------------------


def test_la_reponse_ne_change_plus(client):
    chemin = f"/api/essais/{client.ouvrir()['id']}"
    client.json("POST", chemin + "/reponse", REPONSE)
    refus = client.json("POST", chemin + "/reponse", REPONSE | {"direction": "baisse"}, 409)
    assert "ne change plus" in refus["erreur"]
    premiere = client.json("POST", chemin + "/analyse")
    client.json("POST", chemin + "/reponse", REPONSE | {"direction": "baisse"}, 409)
    assert client.json("GET", chemin)["reponse"]["direction"] == "monte"
    assert client.json("POST", chemin + "/analyse") == premiere


@pytest.mark.parametrize(
    "faux",
    [
        {"direction": None},
        {"direction": "nsp"},
        {"tendance": "autre"},
        {"niveaux": ["1"]},
        {"niveaux": [-1]},
        {"niveaux": [1.0] * 9},
        {"figures": ["inconnue"]},
        {"faux": True},
    ],
)
def test_une_reponse_mal_ecrite_est_refusee(client, faux):
    chemin = f"/api/essais/{client.ouvrir()['id']}"
    assert client.json("POST", chemin + "/reponse", REPONSE | faux, 400)["erreur"]
    assert client.json("GET", chemin)["etape"] == "ouvert"


def test_je_ne_sais_pas_est_toujours_permis():
    seule = lecture.valider({"direction": "pas_clair"})
    assert {k: v for k, v in seule.items() if v not in (None, "nsp", "")} == {
        "direction": "pas_clair"
    }


# --- Le direct --------------------------------------------------------------------------


def test_le_direct_separe_la_bougie_en_cours_et_attend_dix_bougies(client):
    ouvert = client.ouvrir("direct", "BTC/USDT")
    essai = client.parcours.carnet.un(ouvert["id"])
    pas = cours.pas_ms("15m")
    assert essai["instant"] == MAINTENANT // pas * pas - pas
    assert ouvert["en_cours"] == client.bourse.bougie("15m", MAINTENANT // pas)[1:6]
    chemin = f"/api/essais/{ouvert['id']}"
    client.json("POST", chemin + "/reponse", REPONSE)
    client.json("POST", chemin + "/analyse")
    lues = [d["fin"] for d in client.bourse.demandes[1:]]
    assert set(lues) == {essai["instant"]}  # la bougie en cours n'entre pas dans l'analyse

    tot = client.json("POST", chemin + "/suite")
    assert tot["resultat"] is None
    assert tot["suite"]["bougies"] == []
    assert tot["suite"]["en_cours"]
    assert tot["pret_a"] == essai["instant"] + 11 * pas

    client.bourse.heure = tot["pret_a"] - 1
    assert client.json("GET", "/api/carnet")["essais"][0]["resultat"] is None
    client.bourse.heure = tot["pret_a"] + 1
    fini = client.json("GET", "/api/carnet")["essais"][0]["resultat"]
    assert fini["arrivee"] == client.bourse.bougie("15m", essai["instant"] // pas + 10)[4]


# --- Le résultat et le carnet -----------------------------------------------------------


@pytest.mark.parametrize(
    ("arrivee", "issue", "monte", "baisse"),
    [
        (102.0, "monte", "juste", "faux"),
        (98.0, "baisse", "faux", "juste"),
        (101.9, "pas_bouge", "nul", "nul"),
        (98.1, "pas_bouge", "nul", "nul"),
    ],
)
def test_la_regle_du_resultat_est_fixe(arrivee, issue, monte, baisse):
    assert (lecture.HORIZON, lecture.SEUIL_ATR, lecture.MINIMUM) == (10, 1.0, 30)
    r = lecture.resultat(100.0, 2.0, arrivee, "monte", "baisse")
    assert (r["issue"], r["toi"], r["bot"]) == (issue, monte, baisse)
    assert lecture.resultat(100.0, 2.0, arrivee, "pas_clair", "partage")["toi"] == "sans_avis"


def test_sous_trente_essais_le_carnet_ne_juge_pas():
    juste = lecture.resultat(100.0, 1.0, 105.0, "monte", "partage")
    rate = lecture.resultat(100.0, 1.0, 95.0, "monte", "baisse")
    abstention = lecture.resultat(100.0, 1.0, 95.0, "pas_clair", "baisse")
    peu = lecture.bilan([juste] * 29 + [abstention] * 40)
    assert not peu["assez"]
    assert peu["juges"] == 29
    assert "trop peu pour juger" in peu["verdict"]
    assez = lecture.bilan([juste] * 20 + [rate] * 10)
    assert assez["assez"]
    assert (assez["justes"], assez["toujours_hausse"]) == (20, 20)
    assert (assez["bot_justes"], assez["bot_juges"]) == (10, 10)
    assert "comme « toujours hausse »" in assez["verdict"]


# --- Le serveur -------------------------------------------------------------------------


def test_le_serveur_n_ecoute_que_ce_mac_et_verifie_l_adresse(client):
    assert client.serveur.server_address[0] == "127.0.0.1"
    port = client.serveur.server_port
    assert client.demander("GET", "/api/carnet", Host=f"localhost:{port}")[0] == 200
    for hote in ("pirate.example", f"pirate.example:{port}", "127.0.0.1"):
        assert client.demander("GET", "/api/carnet", Host=hote)[0] == 403
    corps = {"mode": "direct", "paire": "BTC/USDT", "unite": "1h"}
    assert client.demander("POST", "/api/essais", corps, Origin="http://pirate.example")[0] == 403
    assert client.demander("POST", "/api/essais", corps, Content_Type="text/plain")[0] == 415
    assert client.demander("POST", "/api/essais", "x" * 70_000)[0] == 413
    assert client.demander("POST", "/api/essais", "{")[0] == 400
    assert client.json("GET", "/api/carnet")["essais"] == []


def test_seules_les_pages_du_carnet_sont_servies(client, tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("carnet")
    (site / "cours-direct.json").write_text("{}")
    assert client.demander("GET", "/index.html")[1] == "carnet"
    for chemin in ("/cours-direct.json", "/../essais.db", "/%2e%2e/essais.db", "/essais.db"):
        assert client.demander("GET", chemin)[0] == 404


def test_une_panne_de_reseau_se_dit_clairement_et_ne_fait_pas_avancer(client):
    cle = client.ouvrir()["id"]
    chemin = f"/api/essais/{cle}"
    client.bourse.panne = True
    assert (
        "Binance" in client.json("GET", "/api/cours?paire=BTC/USDT&unite=1h", None, 502)["erreur"]
    )
    client.json("POST", chemin + "/reponse", REPONSE)  # la réponse ne dépend pas du réseau
    client.json("POST", chemin + "/analyse", None, 502)
    assert client.parcours.carnet.un(cle)["lecture"] is None
    client.bourse.panne = False
    client.json("POST", chemin + "/analyse")
    client.bourse.panne = True
    client.json("POST", chemin + "/suite", None, 502)
    assert client.parcours.carnet.un(cle)["suite_vue"] is None


def test_le_message_de_panne_ne_cite_pas_l_adresse(monkeypatch):
    def casse(*_, **__):
        raise requests.ConnectionError("https://data-api.binance.vision/?endTime=1600000000000")

    monkeypatch.setattr(requests, "get", casse)
    with pytest.raises(cours.PasDeReseau) as panne:
        cours.lire("BTC/USDT", "1h", 10, fin=1600000000000)
    assert "16000" not in str(panne.value)
    assert "connexion" in str(panne.value)


def test_les_longues_lectures_se_font_par_pages_sans_trou(monkeypatch):
    bourse, tailles = Bourse(), []

    def page(paire, unite, limite, debut, fin):
        tailles.append(limite)
        return bourse.lire(paire, unite, limite, debut, fin)

    monkeypatch.setattr(cours, "_appel", page)
    lignes = cours.lire("BTC/USDT", "1h", 2300)
    assert tailles == [1000, 1000, 300]
    assert np.all(np.diff([b[0] for b in lignes]) == cours.pas_ms("1h"))


# --- Les mots du bot --------------------------------------------------------------------

JOUR = re.compile(r"\b(jours?|journée|hier|aujourd'hui|demain|veille)\b|\d j\b")
# Ces phrases parlent du jour pour de bon : la règle des vrais bots, et la courbe au-dessus.
VRAIS_JOURS = re.compile(
    r"Les vrais bots ne décident que sur la bougie d'un jour\."
    r"|(La semaine \w+, l|L)e jour \w+, cette courbe \w+\."
    r"|La semaine et le jour passent à la (hausse|baisse)|Semaine, jour et 4 h : même sens"
    r"|Pas assez d'historique ici pour lire le jour ou la semaine\."
)


@pytest.mark.parametrize("unite", ["1m", "15m", "1h", "4h"])
def test_une_courte_duree_ne_parle_jamais_de_jours(unite):
    df = bougies("ETH_4h")
    df["date"] = pd.date_range("2024-01-01", periods=len(df), freq=cours.UNITES[unite], tz="UTC")
    reponse, vus = lecture.valider(REPONSE | {"niveaux": [2000.0]}), set()
    for fin in range(1600, len(df) + 1, 70):
        ici = df.iloc[max(0, fin - 2000) : fin].reset_index(drop=True)
        texte = json.dumps(lecture.analyser(ici, "ETH/USDT", ici, reponse, 300), ensure_ascii=False)
        sans_date(texte)
        vus |= {m.group() for m in JOUR.finditer(VRAIS_JOURS.sub("", texte))}
    assert not vus


def test_les_chances_ne_sortent_que_sur_la_bougie_d_un_jour(client):
    class Etude:
        demandes = []

        def preuves(self, jour, unite):
            self.demandes.append(("preuves", unite))
            return {"arrete": jour, "preuves": {}}

        def jour(self, *_):
            self.demandes.append("jour")
            return {
                "modele": {"trimestre": "2025-04-01", "perime": False},
                "prevision": {"proba_hausse": 0.53, "normale": 0.54, "bat_la_normale": False},
                "mouvement": {"ecart_type": {"pct": 10.0, "annee_pct": 9.0}},
            }

    client.parcours.avis = Etude()
    chances = {}
    for unite in cours.UNITES:
        chemin = f"/api/essais/{client.ouvrir(unite=unite)['id']}"
        client.json("POST", chemin + "/reponse", REPONSE)
        _, texte, _ = client.demander("POST", chemin + "/analyse")
        sans_date(texte)
        chances[unite] = json.loads(texte)["analyse"]["chances"]
    assert Etude.demandes == [("preuves", "4h"), ("preuves", "1d"), "jour"]
    assert chances.pop("1d")["hausse"] == 0.53
    assert set(chances.values()) == {None}


EMPREINTES = {
    "BTC/USDT": "0531b229f48ddcc9c0697c2008a013cdcb6831623149b65b150f921c47ee1203",
    "ETH/USDT": "7e98e8d59e29001c0af39370ce179e136057fb51f88a893902279d3b52119468",
}


@pytest.mark.parametrize("paire", EMPREINTES)
def test_les_films_en_jour_sont_ceux_d_avant_au_caractere_pres(paire):
    """Empreintes prises sur c067f63, avant d'adapter les phrases aux courtes durées."""
    df = bougies("BTC_1d" if paire == "BTC/USDT" else "ETH_1d")
    film = test_cerveau.film(
        df, paire, debut="2019-01-01", avis=test_cerveau.FauxAvis(), depart="2019-01-01"
    )
    film.pop("genere_le")
    contenu = json.dumps(film, sort_keys=True, ensure_ascii=False)
    assert len(film["jours"]) == 2915
    assert hashlib.sha256(contenu.encode()).hexdigest() == EMPREINTES[paire]


# --- La comparaison ---------------------------------------------------------------------


def test_la_lecture_du_bot_est_celle_du_film():
    """Même score, même avis et mêmes étapes que la page « Dans sa tête » au même jour."""
    df = bougies("BTC_1d")
    film = test_cerveau.film(df, "BTC/USDT", debut="2026-01-01")
    lu = cerveau.lire_derniere(df, "BTC/USDT")
    jour = film["jours"][-1]["lecture"]
    assert lu["score"] == pytest.approx(jour["score"], abs=1e-4)
    assert lu["avis"] == jour["avis"]


def test_la_comparaison_retrouve_une_ligne_posee_sur_une_zone():
    df = bougies("ETH_1d").iloc[:3000].reset_index(drop=True)
    seul = lecture.analyser(df, "ETH/USDT", None, lecture.valider({"direction": "monte"}), 300)
    assert {p["accord"] for p in seul["points"] if p["cle"] != "direction"} == {None}
    zone = next(i for i in seul["indices"] if i["type"] == "support" and i["office"])
    milieu = float(np.mean([y for _, y in zone["dessin"][0]["points"]]))
    ma_reponse = {"direction": "baisse", "niveaux": [milieu, 1.0], "faux": 1.0}
    lu = lecture.analyser(df, "ETH/USDT", None, lecture.valider(ma_reponse), 300)
    points = {p["cle"]: p for p in lu["points"]}
    assert points["niveaux"]["accord"]
    assert "1 sur 2" in points["niveaux"]["toi"]
    assert zone["id"] not in {x.get("id") for x in lu["bot_seul"]}
    assert zone["id"] in {x.get("id") for x in seul["bot_seul"]}
    assert len(lu["toi_seul"]) == 1
    assert points["faux"]["accord"] is False
    assert "au-dessus de le cours" not in points["faux"]["detail"]
