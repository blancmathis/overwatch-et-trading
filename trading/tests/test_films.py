"""scripts/films.py sans réseau : un faux Binance sert les bougies de tests/donnees_analyse."""

import gzip
import json
from datetime import UTC, datetime
from pathlib import Path

import films
import pandas as pd
import pytest
import requests

DONNEES = Path(__file__).parent / "donnees_analyse"
MAINTENANT = datetime(2026, 12, 25, 5, tzinfo=UTC)


class FauxBinance:
    """Pages de 1 000 bougies au plus, la dernière non clôturée. `trou` retire un jour."""

    def __init__(self, trou=None):
        self.lignes = {}
        for nom in ("BTC", "ETH"):
            df = pd.read_csv(DONNEES / f"{nom}_1d.csv.gz", parse_dates=["date"])
            df = df[df["date"] != trou]
            debut = [int(d.timestamp() * 1000) for d in df["date"]]
            valeurs = df[["open", "high", "low", "close", "volume"]].astype(str).to_numpy().tolist()
            jour = 86_400_000
            self.lignes[f"{nom}USDT"] = [
                [t, *v, t + jour - 1] for t, v in zip(debut, valeurs, strict=True)
            ] + [[debut[-1] + jour, "1", "1", "1", "1", "1", debut[-1] + 2 * jour - 1]]

    def __call__(self, url, params, timeout):
        lignes = [b for b in self.lignes[params["symbol"]] if b[0] >= params["startTime"]]
        reponse = requests.Response()
        reponse.status_code = 200
        reponse._content = json.dumps(lignes[: params["limit"]]).encode()
        return reponse


@pytest.fixture
def binance(monkeypatch):
    monkeypatch.setattr(films.requests, "get", FauxBinance())
    monkeypatch.setattr(films, "lire_avis", lambda: None)


def lire(chemin):
    return json.loads(gzip.decompress(chemin.read_bytes()))


def test_bougies_cloturees_seulement(binance):
    b = films.telecharger("BTC/USDT", MAINTENANT)
    assert b[0][0] == "2017-08-17" and b[-1][0] == "2026-12-24"
    assert b[-1][4] == 49212.94
    assert len(b) == 3417


def test_refuse_un_historique_a_trous(monkeypatch):
    monkeypatch.setattr(films.requests, "get", FauxBinance(pd.Timestamp("2022-03-01", tz="UTC")))
    with pytest.raises(ValueError, match="incomplètes"):
        films.telecharger("ETH/USDT", MAINTENANT)


def test_deux_films_puis_repli_hors_ligne(binance, monkeypatch, tmp_path):
    class Horloge(datetime):
        @classmethod
        def now(cls, tz=None):
            return MAINTENANT

    monkeypatch.setattr(films, "datetime", Horloge)
    sortie = films.main(tmp_path)
    frais = lire(sortie)
    assert [f["paire"] for f in frais] == ["BTC/USDT", "ETH/USDT"]
    for f in frais:
        assert f["schema"] == 2
        assert f["jours"][0]["date"] == "2023-12-25" and f["jours"][-1]["date"] == "2026-12-24"
        assert f["donnees"]["fraiches"] and f["donnees"]["derniere_bougie"] == "2026-12-24"

    def coupe(*args, **options):
        raise requests.ConnectionError

    monkeypatch.setattr(films.requests, "get", coupe)
    repli = lire(films.main(tmp_path))
    assert [f["jours"] for f in repli] == [f["jours"] for f in frais]
    assert not repli[0]["donnees"]["fraiches"]
    assert repli[0]["donnees"]["telechargees_le"] == MAINTENANT.isoformat()
    with pytest.raises(SystemExit):
        films.main(tmp_path / "vide")
