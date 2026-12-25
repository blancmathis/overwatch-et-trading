"""Les bougies publiques de Binance, sans clé. Une panne de réseau devient une phrase claire."""

import time

import pandas as pd
import requests
from carnet_direct import URL

PAIRES = ("BTC/USDT", "ETH/USDT")
UNITES = {
    "1m": pd.Timedelta("1min"),
    "15m": pd.Timedelta("15min"),
    "1h": pd.Timedelta("1h"),
    "4h": pd.Timedelta("4h"),
    "1d": pd.Timedelta("1D"),
}
PAGE = 1000  # bougies par appel
COLONNES = ["date", "open", "high", "low", "close", "volume"]


class PasDeReseau(Exception):
    """Message lisible tel quel. Il ne cite jamais l'adresse : elle contient une date."""


def pas_ms(unite: str) -> int:
    return int(UNITES[unite].total_seconds() * 1000)


def lire(paire: str, unite: str, limite: int, debut: int | None = None, fin: int | None = None):
    """Bougies [ouverture ms, o, h, l, c, volume, fermeture ms], de la plus ancienne à la plus récente.

    debut, fin : heures d'ouverture, comprises. Sans debut, les dernières avant fin.
    """
    lignes: list[list] = []
    while len(lignes) < limite:
        voulu = min(PAGE, limite - len(lignes))
        page = _appel(paire, unite, voulu, debut if not lignes else None, fin)
        lignes = page + lignes
        if len(page) < voulu or debut is not None:
            break
        fin = page[0][0] - 1
    return lignes


def _appel(paire, unite, limite, debut, fin) -> list[list]:
    bornes = {"startTime": debut, "endTime": fin}
    demande = {"symbol": paire.replace("/", ""), "interval": unite, "limit": limite}
    try:
        reponse = requests.get(
            URL, params=demande | {k: v for k, v in bornes.items() if v is not None}, timeout=15
        )
        reponse.raise_for_status()
        return [[int(b[0]), *map(float, b[1:6]), int(b[6])] for b in reponse.json()]
    except (requests.RequestException, ValueError, IndexError, TypeError) as erreur:
        raise PasDeReseau(
            "Les cours de Binance ne répondent pas. Vérifie ta connexion, puis réessaie."
        ) from erreur


def maintenant() -> int:
    return int(time.time() * 1000)


def separer(lignes: list[list], heure: int) -> tuple[list[list], list | None]:
    """Les bougies finies, et celle en cours s'il y en a une."""
    finies = [b for b in lignes if b[6] < heure]
    reste = lignes[len(finies) :]
    return finies, reste[0] if reste else None


def tableau(lignes: list[list]) -> pd.DataFrame:
    df = pd.DataFrame([b[:6] for b in lignes], columns=COLONNES)
    df["date"] = pd.to_datetime(df["date"], unit="ms", utc=True)
    return df
