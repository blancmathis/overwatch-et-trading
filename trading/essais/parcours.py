"""Le parcours en quatre étapes. Une réponse ne contient jamais ce qui vient à l'étape d'après.

Un essai avance dans un seul sens : ouvert, répondu, analysé, terminé. Le passé d'un moment surprise
est demandé à Binance jusqu'à l'instant choisi ; la suite n'est téléchargée qu'à l'étape 4.
"""

import random
import secrets
import threading

import pandas as pd

from analyse import cerveau

from . import cours, lecture

MONTREES = 300  # bougies finies affichées
LUES = {"1d": 5000}  # bougies lues par le bot ; 2000 pour les autres durées
SUITE = 30  # bougies révélées après l'instant
SURPRISE_DEPUIS = int(pd.Timestamp("2020-01-01", tz="UTC").timestamp() * 1000)
TIRAGES = 8  # une coupure de Binance laisse un trou : on tire un autre moment
FRAIS_MS = 2000


class Refus(Exception):
    """Une demande hors de l'ordre ou mal écrite, avec sa phrase et son code HTTP."""

    def __init__(self, code: int, texte: str):
        super().__init__(texte)
        self.code = code


class Parcours:
    """lire, heure : la source des cours et l'horloge, remplacées dans les tests."""

    def __init__(self, carnet, avis=None, lire=cours.lire, heure=cours.maintenant, hasard=random):
        self.carnet, self.avis = carnet, avis
        self.lire, self.heure, self.hasard = lire, heure, hasard
        self._direct: dict[tuple, tuple[int, dict]] = {}
        self._verrou = threading.Lock()

    # --- Étape 1 : regarder ---

    def direct(self, paire: str, unite: str) -> dict:
        """Les dernières bougies. Plusieurs onglets ne multiplient pas les appels."""
        self._connus(paire, unite)
        with self._verrou:
            garde = self._direct.get((paire, unite))
            if garde and 0 <= self.heure() - garde[0] < FRAIS_MS:
                return garde[1]
            finies, en_cours = self._dernieres(paire, unite)
            rendu = _bougies(finies, dates=True) | {"en_cours": en_cours and _ohlcv(en_cours)}
            self._direct[paire, unite] = (self.heure(), rendu)
            return rendu

    def ouvrir(self, mode: str, paire: str, unite: str) -> dict:
        self._connus(paire, unite)
        if mode not in ("direct", "surprise"):
            raise Refus(400, "Choisis le direct ou un moment surprise.")
        if mode == "direct":
            finies, en_cours = self._dernieres(paire, unite)
        else:
            finies, en_cours = self._tirer(paire, unite), None
        cle = secrets.token_urlsafe(12)
        self.carnet.creer(cle, self.heure(), mode, paire, unite, finies[-1][0], en_cours)
        return self._etat(self.carnet.un(cle), finies)

    def _dernieres(self, paire, unite) -> tuple[list, list | None]:
        lignes = self.lire(paire, unite, MONTREES + 1)
        finies, en_cours = cours.separer(lignes, self.heure())
        if len(finies) < MONTREES:
            raise cours.PasDeReseau("Binance n'a pas rendu assez de bougies. Réessaie.")
        return finies[-MONTREES:], en_cours

    def _tirer(self, paire, unite) -> list:
        pas = cours.pas_ms(unite)
        premier = -(-SURPRISE_DEPUIS // pas)
        dernier = self.heure() // pas - SUITE - 1
        for _ in range(TIRAGES):
            instant = self.hasard.randint(premier, dernier) * pas
            lignes = self.lire(paire, unite, MONTREES, fin=instant)
            if (
                len(lignes) == MONTREES
                and lignes[-1][0] == instant
                and instant - lignes[0][0] == (MONTREES - 1) * pas
            ):
                return lignes
        raise Refus(503, "Aucun moment complet trouvé. Réessaie.")

    # --- Reprendre un essai là où il en est ---

    def reprendre(self, cle: str) -> dict:
        essai = self._essai(cle)
        finies = self._fenetre(essai)
        rendu = self._etat(essai, finies)
        if essai["suite_vue"]:
            rendu |= self._suite(essai) | _dates(finies)
        return rendu

    def _fenetre(self, essai) -> list:
        return self.lire(essai["paire"], essai["unite"], MONTREES, fin=essai["instant"])

    def _etat(self, essai: dict, finies: list) -> dict:
        """Seul endroit qui compose un essai pour la page : chaque étape ouvre sa part."""
        direct = essai["mode"] == "direct"
        rendu = {
            "id": essai["id"],
            "mode": essai["mode"],
            "paire": essai["paire"],
            "unite": essai["unite"],
            "etape": etape(essai),
            "reponse": essai["reponse"],
            **_bougies(finies, dates=direct),
            "en_cours": essai["en_cours"] and _ohlcv(essai["en_cours"]),
        }
        if essai["lecture"]:
            rendu["analyse"] = essai["lecture"]
        return rendu

    # --- Étape 2 : répondre, une seule fois ---

    def repondre(self, cle: str, brut) -> dict:
        self._essai(cle)
        try:
            reponse = lecture.valider(brut)
        except lecture.ReponseInvalide as erreur:
            raise Refus(400, str(erreur)) from erreur
        if not self.carnet.figer(cle, reponse):
            raise Refus(409, "Ta réponse est déjà enregistrée. Elle ne change plus.")
        return {"id": cle, "etape": "repondu", "reponse": reponse}

    # --- Étape 3 : l'analyse du bot ---

    def analyser(self, cle: str) -> dict:
        essai = self._essai(cle)
        if not essai["reponse"]:
            raise Refus(409, "Donne d'abord ta réponse. Le bot parle après toi.")
        if not essai["lecture"]:
            self.carnet.garder_lecture(cle, self._lire_le_bot(essai))
            essai = self._essai(cle)
        return {"id": cle, "etape": etape(essai), "analyse": essai["lecture"]}

    def _lire_le_bot(self, essai: dict) -> dict:
        paire, unite, instant = essai["paire"], essai["unite"], essai["instant"]
        limite = LUES.get(unite, 2000)
        df = cours.tableau(self.lire(paire, unite, limite, fin=instant))
        btc = df
        if paire != "BTC/USDT":
            btc = cours.tableau(self.lire("BTC/USDT", unite, limite, fin=instant))
        preuves = fiche = None
        if self.avis and cours.UNITES[unite] in cerveau.ETUDIEES:
            jour = df["date"].iloc[-1].strftime("%Y-%m-%d")
            preuves = self.avis.preuves(jour, unite)
            fiche = self.avis.jour(paire, jour, df, btc) if unite == "1d" else None
        reference = None if btc is df else btc
        return lecture.analyser(df, paire, reference, essai["reponse"], MONTREES, preuves, fiche)

    # --- Étape 4 : la suite ---

    def suite(self, cle: str) -> dict:
        essai = self._essai(cle)
        if not essai["lecture"]:
            raise Refus(409, "Regarde d'abord l'analyse du bot. La suite vient après.")
        # Les cours d'abord : sans réseau, l'essai reste à l'étape 3.
        rendu = self._suite(essai)
        self.carnet.marquer_vue(cle, self.heure())
        return rendu | {"id": cle, "etape": "termine", **_dates(self._fenetre(essai))}

    def _suite(self, essai: dict) -> dict:
        pas = cours.pas_ms(essai["unite"])
        lignes = self.lire(essai["paire"], essai["unite"], SUITE, debut=essai["instant"] + pas)
        apres, en_cours = cours.separer(lignes, self.heure())
        suite = {
            "suite": _bougies(apres, dates=True) | {"en_cours": en_cours and _ohlcv(en_cours)},
            "horizon": lecture.HORIZON,
            "resultat": essai["resultat"] or self._juger(essai, apres),
        }
        if not suite["resultat"]:
            suite["pret_a"] = essai["instant"] + pas * (lecture.HORIZON + 1)
        return suite

    def _juger(self, essai: dict, apres: list) -> dict | None:
        if len(apres) < lecture.HORIZON:
            return None
        bot, arrivee = essai["lecture"], apres[lecture.HORIZON - 1][4]
        resultat = lecture.resultat(
            bot["prix"], bot["atr"], arrivee, essai["reponse"]["direction"], bot["avis"]
        )
        self.carnet.garder_resultat(essai["id"], resultat)
        return resultat

    # --- Le carnet ---

    def cahier(self) -> dict:
        essais, manque = self.carnet.tous(), False
        for essai in essais:
            if essai["mode"] == "direct" and essai["lecture"] and not essai["resultat"]:
                pas = cours.pas_ms(essai["unite"])
                if manque or self.heure() < essai["instant"] + pas * (lecture.HORIZON + 1):
                    continue
                try:
                    essai["resultat"] = self._suite(essai)["resultat"]
                except cours.PasDeReseau:
                    manque = True  # une seule attente, pas une par essai
        finis = [e["resultat"] for e in essais if e["resultat"]]
        return {
            "bilan": lecture.bilan(finis),
            "essais": [_ligne(e) for e in essais],
            "sans_reseau": manque,
        }

    # --- Contrôles ---

    def _essai(self, cle: str) -> dict:
        essai = self.carnet.un(cle)
        if not essai:
            raise Refus(404, "Cet essai n'existe pas.")
        return essai

    @staticmethod
    def _connus(paire: str, unite: str) -> None:
        if paire not in cours.PAIRES or unite not in cours.UNITES:
            raise Refus(400, "Ce marché ou cette durée n'existe pas ici.")


def etape(essai: dict) -> str:
    if not essai["reponse"]:
        return "ouvert"
    if not essai["lecture"]:
        return "repondu"
    return "termine" if essai["suite_vue"] else "analyse"


def _ligne(essai: dict) -> dict:
    """Une ligne du carnet. Un moment surprise ne donne sa date qu'après la suite."""
    datee = essai["mode"] == "direct" or essai["suite_vue"]
    bot, reponse = essai["lecture"], essai["reponse"]
    return {
        "id": essai["id"],
        "cree_le": essai["cree_le"],
        "mode": essai["mode"],
        "paire": essai["paire"],
        "unite": essai["unite"],
        "etape": etape(essai),
        "instant": essai["instant"] + cours.pas_ms(essai["unite"]) if datee else None,
        "direction": reponse and reponse["direction"],
        "note": reponse and reponse["note"],
        "bot": bot and bot["avis"],
        "resultat": essai["resultat"],
    }


def _ohlcv(bougie: list) -> list:
    return bougie[1:6]


def _dates(lignes: list) -> dict:
    return {"temps": [b[0] for b in lignes]}


def _bougies(lignes: list, dates: bool) -> dict:
    return {"bougies": [_ohlcv(b) for b in lignes]} | (_dates(lignes) if dates else {})
