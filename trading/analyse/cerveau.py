"""Le cerveau : ce que le bot pense de chaque jour d'un film, en phrases courtes et vraies.

    film = analyse.film(eth, "ETH/USDT", "1d", "2023-12-25", reference=btc)
    completer(film, avis, eth, btc)      # film au schéma 2 de analyse/SCHEMA.md

Le score, la taille et les décisions viennent de analyse/regles.py, comme dans les stratégies.
Chaque phrase du jour t sort d'une mesure connue à la clôture de t.
"""

import numpy as np
import pandas as pd

from . import elan, regles, unites
from .base import REGISTRE, Donnees, Obs, nombre, prix
from .film import contexte_de, observer
from .niveaux import MARGE_CASSURE
from .regles import POIDS, SORTIE, TOTAL, pct, signe

# Étape du raisonnement -> familles d'indices qui y pèsent.
ETAPES = {
    "tendance": ("tendance",),
    "structure": ("structure",),
    "niveaux": ("niveau", "ligne"),
    "figures": ("figure",),
    "bougies": ("bougie",),
    "elan": ("elan",),
    "volume": ("volume",),
    "unites": ("unites", "relatif"),
}
# Une unité plus courte que le jour n'a pas les mêmes mots.
QUESTION_UNITES = "Les durées plus longues vont-elles dans le même sens ?"
DIRE_UNITES = (
    "le dernier accord entre les durées est à la hausse",
    "le dernier accord entre les durées est à la baisse",
)
QUESTIONS = {
    "tendance": "Où va la tendance ?",
    "structure": "Les creux et les sommets montent-ils ?",
    "niveaux": "Où sont les prix qui comptent ?",
    "figures": "Une figure se dessine-t-elle ?",
    "bougies": "Que disent les dernières bougies ?",
    "elan": "Le mouvement a-t-il de l'élan ?",
    "volume": "Le volume confirme-t-il ?",
    "unites": "La semaine et le jour sont-ils d'accord ?",
    "preuves": "Ces indices ont-ils fait leurs preuves ?",
    "confluence": "Les indices vont-ils dans le même sens ?",
    "decision": "Alors, que faire ?",
}
# Ce que dit une famille quand elle penche : (vers la hausse, vers la baisse).
DIRES = {
    "tendance": ("la tendance monte", "la tendance baisse"),
    "structure": ("la structure penche pour la hausse", "la structure penche pour la baisse"),
    "niveau": (
        "les niveaux de prix penchent pour la hausse",
        "les niveaux de prix penchent pour la baisse",
    ),
    "ligne": ("les droites penchent pour la hausse", "les droites penchent pour la baisse"),
    "figure": ("les figures annoncent une hausse", "les figures annoncent une baisse"),
    "unites": (
        "le dernier accord entre semaine et jour est à la hausse",
        "le dernier accord entre semaine et jour est à la baisse",
    ),
    "elan": ("l'élan est à la hausse", "l'élan est à la baisse"),
    "volume": ("le volume soutient la hausse", "le volume soutient la baisse"),
    "bougie": ("les bougies montent", "les bougies baissent"),
    "relatif": ("la force face au BTC est à la hausse", "la force face au BTC est à la baisse"),
}
SENS_ACTION = {"acheter": 1, "garder": 1, "alleger": -1, "vendre": -1, "attendre": 0}
# Ce que fait le vrai bot, et ce que les règles auraient fait avant son départ.
VERBES = {
    "acheter": ("le bot achète", "le bot aurait acheté"),
    "renforcer": ("le bot renforce", "le bot aurait renforcé"),
    "alleger": ("le bot vend une partie", "le bot aurait vendu une partie"),
    "garder": ("le bot garde", "le bot aurait gardé"),
    "vendre": ("le bot vend tout", "le bot aurait tout vendu"),
    "attendre": ("le bot attend", "le bot aurait attendu"),
}
ECART_DIT = 0.05  # part en dessous de laquelle rejeu et réel disent la même chose
# La volatilité passée, à ne pas confondre avec le mouvement attendu (calme, normal, agité).
TAILLES = {
    "faible": "petite",
    "normale": "normale",
    "forte": "grande",
    "extrême": "très grande",
}
DESACCORD_MIN = 0.5 / TOTAL  # poids en dessous duquel une voix contraire ne mérite pas un « mais »
HORIZON = 10
MOYENNE_DUREES = 20  # périodes de la moyenne de unites.direction
ETUDIEES = (pd.Timedelta("1D"), pd.Timedelta("4h"))  # durées testées par etude/


def completer(
    film: dict, avis, bougies: pd.DataFrame, btc: pd.DataFrame, depart=None, reels=None
) -> dict:
    """Ajoute lecture, raisonnement, prévision, mouvement, scénarios, décisions et preuves datées.

    avis : etude.avis.charger(), ou None ; sans lui, pas de prévision ni de preuves.
    bougies, btc : bougies jour clôturées, depuis le début de l'historique.
    depart : jour où le rejeu des trois bots part en liquide ; par défaut, le premier jour du film.
    reels : par bot, puis par date, ce que la base du vrai bot dit (scripts/etat_reel.py). Ces jours
    montrent le vrai bot ; les autres montrent le rejeu, ce que ses règles auraient fait.
    """
    paire = film["paire"]
    reference = None if paire.startswith("BTC/") else btc
    lecteur = _Lecteur(paire, bougies.reset_index(drop=True), reference)
    premier, dernier = film["jours"][0]["date"], film["jours"][-1]["date"]
    depart = pd.Timestamp(depart or premier, tz="UTC")
    rejeux = {
        bot: {
            f["date"].strftime("%Y-%m-%d"): f
            for f in regles.rejouer(bot, lecteur.jours, lecteur.df, depart)
        }
        for bot in regles.BOTS
    }
    fiches = avis.jours(paire, bougies, btc, premier, dernier) if avis else {}
    datees = _preuves_datees(avis, premier, dernier)
    film["schema"] = 2
    film.pop("preuves", None)
    film["preuves_datees"] = datees
    for jour in film["jours"]:
        date = jour["date"]
        connues = next((p for p in reversed(datees) if p["arrete"] <= date), None)
        jour |= lecteur.jour(
            date,
            jour["contexte"],
            fiches.get(date),
            connues,
            {b: r[date] for b, r in rejeux.items()},
            {b: r[date] for b, r in (reels or {}).items() if date in r},
        )
    return film


def lire_derniere(df: pd.DataFrame, paire: str, reference=None, preuves=None) -> dict:
    """La lecture de la dernière bougie, pour toute durée : mêmes mesures et même score.

    Rien n'est rejoué ici : l'action dit ce que ferait la règle du score (bot F) sans position.
    preuves : ce que rend etude.avis.Avis.preuves(date, unite), ou None.
    """
    lecteur = _Lecteur(paire, df.reset_index(drop=True), reference)
    t = lecteur.d.n - 1
    m, zones = lecteur.lignes[t], lecteur.zones(t)
    contexte = contexte_de(lecteur.d).iloc[t].to_dict()
    decision = lecteur.sans_position(m)
    etapes = lecteur.raisonnement(t, contexte, zones, preuves, decision)
    return {
        "score": round(m["score"], 4),
        "avis": regles.avis(m["score"]),
        "phrase": lecteur.dire(m),
        "familles": {f: float(m[f]) for f in POIDS},
        "etapes": etapes,
        "decision": decision,
        "scenarios": lecteur.scenarios(t, zones),
        "zones": zones,
        "pesees": lecteur.pesees[t],
        "formation": lecteur.formation[t],
        "donnees": lecteur.d,
        "moyenne_200": lecteur.m200,
    }


def _preuves_datees(avis, premier: str, dernier: str) -> list[dict]:
    """Les preuves en vigueur au premier jour, puis chaque arrêté suivant."""
    if avis is None:
        return []
    connus = [a for a in avis.arretes if a <= dernier]
    avant = [a for a in connus if a <= premier]
    return [
        {"arrete": a, "preuves": avis.preuves(a, "1d")["preuves"]}
        for a in avant[-1:] + [a for a in connus if a > premier]
    ]


# --- Mots -------------------------------------------------------------------------------


def phrase(texte: str) -> str:
    return texte[0].upper() + texte[1:] + "."


def enumerer(noms: list[str], maximum: int = 2) -> str:
    """« A, B et 2 autres » : les plus forts d'abord."""
    reste = len(noms) - maximum
    if reste > 0:
        return ", ".join(noms[:maximum]) + f" et {reste} autre{'s' if reste > 1 else ''}"
    return " et ".join([", ".join(noms[:-1]), noms[-1]]) if len(noms) > 1 else noms[0]


def dire_age(bougies: int, en_jours: bool = True) -> str:
    if en_jours:
        return "aujourd'hui" if bougies == 0 else "hier" if bougies == 1 else f"il y a {bougies} j"
    if bougies == 0:
        return "sur la dernière bougie"
    return f"il y a {bougies} bougie{'s' if bougies > 1 else ''}"


def nommer(o: Obs, t: int, en_jours: bool = True) -> str:
    """Le nom sans « (hausse) », et toujours l'âge : un signal dit ce qui est arrivé ce jour-là."""
    nom = o.nom.removesuffix(" (hausse)").removesuffix(" (baisse)")
    return f"{nom} ({dire_age(t - o.etape('confirmee'), en_jours)})"


def camps(
    t: int, pesees: list[tuple[float, Obs]], sauf: tuple[str, ...] = (), en_jours: bool = True
) -> str:
    """Les signaux de chaque camp, nommés. Vide s'il n'y en a pas."""
    noms: dict[int, dict[str, str]] = {1: {}, -1: {}}
    for p, o in pesees:
        if o.type not in sauf:
            # Le plus fort de son type.
            noms[1 if p > 0 else -1].setdefault(o.type, nommer(o, t, en_jours))
    morceaux = []
    ordre = (1, -1) if sum(p for p, _ in pesees) >= 0 else (-1, 1)
    for s in ordre:
        if noms[s]:
            morceaux.append(
                f"Pour la {'hausse' if s == 1 else 'baisse'} : {enumerer(list(noms[s].values()))}."
            )
    return " ".join(morceaux)


def unir(*morceaux: str | None) -> str:
    return " ".join(m for m in morceaux if m)


def ecart_pct(x: float) -> str:
    """« 0,4 % » près de zéro, « 12 % » plus loin."""
    x = abs(100 * x)
    return f"{nombre(x)} %" if x < 9.95 else f"{x:.0f} %"


def dire_score(score: float) -> str:
    sens = "la hausse" if score > 0 else "la baisse"
    a = abs(score)
    if a < 0.05:
        return "Le graphique ne penche d'aucun côté."
    if a < regles.ENTREE:
        return f"Le graphique est partagé, avec un léger penchant vers {sens}."
    return f"Le graphique penche {'nettement ' if a >= 0.40 else ''}vers {sens}."


def desaccord(m: dict, en_jours: bool = True) -> str | None:
    """« La tendance baisse, mais les bougies montent. » Les deux voix les plus fortes."""
    apports = {f: POIDS[f] * m[f] / TOTAL for f in POIDS}
    haut, bas = max(apports, key=apports.get), min(apports, key=apports.get)
    if apports[haut] < DESACCORD_MIN or apports[bas] > -DESACCORD_MIN:
        return None
    dires = DIRES if en_jours else DIRES | {"unites": DIRE_UNITES}
    hausse, baisse = dires[haut][0], dires[bas][1]
    # Sous une moyenne longue contraire, seule la tendance récente a tourné.
    if haut == "tendance" and m["close"] < m["moyenne_200"]:
        hausse = "la tendance récente monte"
    if bas == "tendance" and m["close"] > m["moyenne_200"]:
        baisse = "la tendance récente baisse"
    premier, second = (hausse, baisse) if m["score"] >= 0 else (baisse, hausse)
    return phrase(f"{premier}, mais {second}")


# --- Un jour ----------------------------------------------------------------------------


class _Lecteur:
    """Tout ce qui est mesuré une fois pour la série, puis raconté jour par jour."""

    def __init__(self, paire: str, df: pd.DataFrame, reference):
        self.df, self.crypto = df, paire.split("/")[0]
        self.d = d = Donnees(df, reference)
        observations = observer(d)
        lecture = regles.lire(d, observations)
        self.jours, self.pesees = lecture.jours, lecture.pesees
        self.lignes = self.jours.to_dict("records")
        self.en_jours = d.pas == pd.Timedelta("1D")
        self.position = {d.jour(t): t for t in range(d.n)}
        self.m200 = d.sma(200)
        self.histogramme = elan.macd(d)[2]
        self.directions = unites.directions(d)
        self.ratio = unites.ratio_reference(d)
        # Les figures en formation ne pèsent pas, mais le bot les surveille.
        self.formation: list[list[Obs]] = [[] for _ in range(d.n)]
        for o in observations:
            if REGISTRE[o.type].famille != "figure" or o.etapes[0][1] != "en_formation":
                continue
            suite = o.etapes[1][0] if len(o.etapes) > 1 else min(o.fin, d.n)
            for t in range(o.vu, suite):
                self.formation[t].append(o)
        for liste in self.formation:
            liste.sort(key=lambda o: (-o.force, o.type, o.debut))

    def camps(self, t, pesees, sauf: tuple[str, ...] = ()) -> str:
        return camps(t, pesees, sauf, self.en_jours)

    def dire(self, m: dict) -> str:
        return unir(dire_score(m["score"]), desaccord(m, self.en_jours))

    def cle(self, o: Obs) -> str:
        return f"{o.type}:{self.d.jour(o.debut)}:{self.d.jour(o.vu)}"

    def jour(self, date: str, contexte: dict, fiche, preuves, rejeux: dict, reels: dict) -> dict:
        t = self.position[date]
        m, pesees = self.lignes[t], self.pesees[t]
        zones = self.zones(t)
        scenarios = self.scenarios(t, zones)
        decisions = {bot: self.decision(bot, m, r, reels.get(bot)) for bot, r in rejeux.items()}
        familles = {f: round(m[f], 3) for f in POIDS if m[f] or self._presente(f, pesees)}
        return {
            "lecture": {
                "score": round(m["score"], 4),
                "avis": regles.avis(m["score"]),
                "phrase": self.dire(m),
                "familles": familles,
                "poids": {f: POIDS[f] for f in familles},
            },
            "part_voulue": round(float(m["part_voulue"]), 6),
            "raisonnement": self.raisonnement(t, contexte, zones, preuves, decisions["F"]),
            "pour": [self.cle(o) for p, o in pesees if p > 0],
            "contre": [self.cle(o) for p, o in pesees if p < 0],
            "prevision": _prevision(fiche),
            "mouvement": _mouvement(fiche, m),
            "scenarios": scenarios,
            "decisions": decisions,
            "decision": decisions["F"],
        }

    @staticmethod
    def _presente(famille: str, pesees) -> bool:
        return any(REGISTRE[o.type].famille == famille for _, o in pesees)

    def raisonnement(self, t, contexte, zones, preuves, decision) -> list[dict]:
        m, pesees = self.lignes[t], self.pesees[t]
        reponses = {
            "tendance": self.tendance,
            "structure": lambda t, p: self.structure(t, p, contexte),
            "niveaux": lambda t, p: self.niveaux(t, p, zones),
            "figures": self.figures,
            "bougies": self.bougies,
            "elan": self.elan,
            "volume": lambda t, p: self.volume(t, p, contexte),
            "unites": self.unites,
        }
        etapes = []
        for etape, familles in ETAPES.items():
            siennes = [(p, o) for p, o in pesees if REGISTRE[o.type].famille in familles]
            apport = sum(POIDS[f] * m[f] for f in familles) / TOTAL
            etapes.append(
                _etape(
                    etape, reponses[etape](t, siennes), apport, [self.cle(o) for _, o in siennes]
                )
            )
        texte, utiles = self.preuves(pesees, contexte["regime"], preuves)
        etapes.append(_etape("preuves", texte, 0, utiles))
        vers = [self.cle(o) for p, o in pesees if p * m["score"] > 0]
        etapes.append(_etape("confluence", self.confluence(m, pesees), m["score"], vers))
        if not self.en_jours:
            next(e for e in etapes if e["etape"] == "unites")["question"] = QUESTION_UNITES
        fin = _etape("decision", decision["raison"], 0, [])
        etapes.append(fin | {"sens": SENS_ACTION[decision["action"]]})
        return etapes

    def tendance(self, t, pesees) -> str:
        moyenne = self.m200[t]
        if np.isnan(moyenne):
            fait = (
                f"Moins de 200 {self.d.mot('jours', 'bougies')} d'historique : "
                "la moyenne longue n'existe pas encore."
            )
        else:
            ecart = self.d.c[t] / moyenne - 1
            loin = "juste" if abs(ecart) < 0.0005 else ecart_pct(ecart)
            fait = f"Le cours est {loin} {'au-dessus' if ecart >= 0 else 'au-dessous'}"
            fait += f" de sa moyenne 200 {self.d.mot('jours', 'bougies')}"
            avant = self.m200[t - 20]
            if np.isnan(avant):
                fait += "."
            else:
                pente = moyenne / avant - 1
                sens = "monte" if pente > 0.005 else "baisse" if pente < -0.005 else "reste plate"
                fait += f", qui {sens}."
        return unir(fait, self.camps(t, pesees) or "Pas de signal récent.")

    def structure(self, t, pesees, contexte) -> str:
        fait = {
            "creux et sommets montants": "Les creux et les sommets montent.",
            "creux et sommets descendants": "Les creux et les sommets descendent.",
        }.get(contexte["structure"], "Les creux et les sommets n'ont pas de direction claire.")
        return unir(
            fait, self.camps(t, pesees, sauf=("structure_haussiere", "structure_baissiere"))
        )

    def zones(self, t) -> dict[int, list[tuple[float, float, float]]]:
        """(bas, haut, limite) de chaque support (1) et résistance (-1), du plus proche au plus loin.

        Toutes celles que le moteur garde, même quand le cours a dépassé leur bord : une zone compte
        jusqu'à sa limite, le bord plus une demi-ATR (analyse/niveaux.py).
        """
        marge = MARGE_CASSURE * self.d.atr[t]
        trouvees = {1: [], -1: []}
        for _, o in self.pesees[t]:
            if o.type in ("support", "resistance"):
                (_, bas), (_, haut) = o.dessins[0].points
                limite = bas - marge if o.sens == 1 else haut + marge
                trouvees[o.sens].append((bas, haut, limite))
        return {
            1: sorted(trouvees[1], key=lambda z: -z[1]),
            -1: sorted(trouvees[-1], key=lambda z: z[0]),
        }

    def niveaux(self, t, pesees, zones) -> str:
        c, morceaux = self.d.c[t], []
        for s, nom in ((1, "support"), (-1, "résistance")):
            if zones[s]:
                bas, haut, limite = zones[s][0]
                loin = 1 - haut / c if s == 1 else bas / c - 1
                if loin > 0:
                    cote = "plus bas" if s == 1 else "plus haut"
                    if loin < 0.0005:  # « 0,0 % plus bas » ne dit rien
                        cote = f"juste {'au-dessous' if s == 1 else 'au-dessus'} du cours"
                    else:
                        cote = f"{ecart_pct(loin)} {cote}"
                    ou = f"{cote}, vers {prix(haut if s == 1 else bas)}"
                elif bas <= c <= haut:
                    ou = f"le cours est dans la zone, de {prix(bas)} à {prix(haut)}"
                else:
                    cote = "sous" if s == 1 else "au-dessus de"
                    ou = (
                        f"le cours finit {cote} la zone, de {prix(bas)} à {prix(haut)}. "
                        f"Elle compte encore jusqu'à {prix(limite)}"
                    )
                morceaux.append(f"{nom.capitalize()} : {ou}.")
        fait = unir(*morceaux) or "Aucun support ni résistance suivi en ce moment."
        return unir(fait, self.camps(t, pesees, sauf=("support", "resistance")))

    def figures(self, t, pesees) -> str:
        surveillee = None
        if self.formation[t]:
            o = self.formation[t][0]
            surveillee = f"En formation : {o.nom}"
            if o.sens and o.declencheur:
                cote = "au-dessus" if o.sens == 1 else "au-dessous"
                surveillee += f". Signal si le cours clôture {cote} de {prix(o.declencheur)}"
            surveillee += ". Tant qu'elle n'est pas confirmée, elle ne pèse pas."
        return unir(self.camps(t, pesees), surveillee) or "Aucune figure en ce moment."

    def bougies(self, t, pesees) -> str:
        ecart, mot = self.d.c[t] / self.d.c[t - 1] - 1 if t else 0.0, self.d.mot
        fait = f"{mot('Le jour', 'La bougie')} finit "
        if abs(ecart) < 0.0005:
            fait += f"presque au même prix que la {mot('veille', 'précédente')}."
        else:
            fait += f"{'en hausse' if ecart >= 0 else 'en baisse'} de {ecart_pct(ecart)}."
        rien = f"Pas de bougie parlante {mot('ces derniers jours', 'dans les dernières')}."
        return unir(fait, self.camps(t, pesees) or rien)

    def elan(self, t, pesees) -> str:
        rsi = self.d.rsi[t]
        if np.isnan(rsi):
            return f"Pas assez de {self.d.mot('jours', 'bougies')} pour mesurer l'élan."
        zone = (
            "très haut, le cours a beaucoup monté"
            if rsi >= 70
            else "très bas, le cours a beaucoup baissé"
            if rsi <= 30
            else "un peu plus d'achats que de ventes"
            if rsi >= 55
            else "un peu plus de ventes que d'achats"
            if rsi <= 45
            else "équilibré"
        )
        return unir(f"RSI à {rsi:.0f} : {zone}.", self.camps(t, pesees) or "Pas de signal récent.")

    def volume(self, t, pesees, contexte) -> str:
        moyen, unite = self.d.volume_moyen[t], self.d.mot("jours", "bougies")
        fait = None
        if moyen > 0:
            fait = f"Volume : {nombre(self.d.v[t] / moyen)} fois la moyenne de 20 {unite}."
        if contexte["volatilite"]:
            fait = unir(
                fait,
                f"Taille des bougies depuis 14 {unite} : {TAILLES[contexte['volatilite']]}.",
            )
        return unir(fait, self.camps(t, pesees) or "Le volume n'annonce rien.")

    def unites(self, t, pesees) -> str:
        if not self.en_jours:
            return unir(self.durees(t), self.force_btc(t), self.camps(t, pesees))
        semaine, jour = (int(self.directions[k][t]) for k in ("semaine", "jour"))
        if semaine == jour:
            pluriel = {1: "montent", -1: "baissent", 0: "hésitent"}[jour]
            fait = f"La semaine et le jour {pluriel}."
        else:
            mots = {1: "monte", -1: "baisse", 0: "hésite"}
            fait = f"La semaine {mots[semaine]}, mais le jour {mots[jour]}."
        return unir(fait, self.force_btc(t), self.camps(t, pesees))

    def durees(self, t) -> str:
        """Sous le jour : ce que font la semaine et le jour, s'ils ont assez de bougies finies."""
        mots, faits = {1: "monte", -1: "baisse", 0: "hésite"}, []
        cloture = self.d.date[t] + self.d.pas
        for nom, article, duree in (("semaine", "la", unites.SEMAINE), ("jour", "le", unites.JOUR)):
            finies = (cloture - self.d.date[0]) // duree
            if finies > MOYENNE_DUREES + 3:
                faits.append(f"{article} {nom} {mots[int(self.directions[nom][t])]}")
        if not faits:
            return "Pas assez d'historique ici pour lire le jour ou la semaine."
        faits.append(f"cette courbe {mots[int(list(self.directions.values())[-1][t])]}")
        return phrase(", ".join(faits))

    def force_btc(self, t) -> str | None:
        if self.ratio is None or t < 20 or not np.isfinite(self.ratio[t - 20]):
            return None
        ecart, debut = self.ratio[t] / self.ratio[t - 20] - 1, self.d.mot("jours", "bougies")
        debut = f"Sur 20 {debut}, l'{self.crypto} fait"
        if abs(ecart) < 0.005:
            return f"{debut} comme le BTC."
        return f"{debut} {ecart_pct(ecart)} {'mieux' if ecart > 0 else 'moins bien'} que le BTC."

    def preuves(self, pesees, regime: str, preuves) -> tuple[str, list[str]]:
        if not pesees:
            return "Aucun indice qui compte, donc rien à vérifier.", []
        if self.d.pas not in ETUDIEES:
            return "L'étude n'a pas testé cette durée de bougie : aucune preuve ici.", []
        if preuves is None:
            return "Aucune preuve n'était encore calculée à cette date.", []
        n = len(pesees)  # le même compte que l'étape « confluence »
        utiles = [
            o
            for _, o in pesees
            if any(
                preuves["preuves"].get(f"{o.type}|{cle}", {}).get("verdict") == "utile"
                for cle in (regime, "tous")
            )
        ]
        if not utiles:
            combien = (
                "Le seul indice qui compte n'a pas"
                if n == 1
                else f"Aucun des {n} indices qui comptent n'a"
            )
            return f"{combien} prouvé qu'il fait mieux que le hasard. La lecture reste un pari.", []
        noms = enumerer(list(dict.fromkeys(o.nom for o in utiles)))
        return f"Mieux que le hasard dans le passé : {noms}.", [self.cle(o) for o in utiles]

    def confluence(self, m, pesees) -> str:
        n = {s: sum(p * s > 0 for p, _ in pesees) for s in (1, -1)}
        compte = f"{n[1]} indice{'s' if n[1] > 1 else ''} pour la hausse, {n[-1]} pour la baisse."
        return unir(
            f"Score {signe(m['score'])}, entre -1 et +1.",
            self.dire(m),
            compte,
        )

    # --- Suite possible ---

    def scenarios(self, t, zones) -> list[dict]:
        """Le prochain prix qui changerait la lecture, de chaque côté, et le but suivant."""
        c, m200, sortie = self.d.c[t], self.m200[t], []
        for s in (1, -1):
            role = "résistance" if s == 1 else "support"
            # La zone cède à sa limite, pas à son bord.
            candidats = [(limite, role, None) for *_, limite in zones[-s]]
            if not np.isnan(m200):
                candidats.append((m200, f"moyenne 200 {self.d.mot('jours', 'bougies')}", None))
            for o in self.formation[t]:
                if o.sens == s and o.declencheur:
                    but = o.objectif if o.objectif and o.objectif > 0 else None
                    candidats.append((o.declencheur, f"figure : {o.nom}", but))
            candidats = [x for x in candidats if s * (x[0] - c) > 0]
            if not candidats:
                continue
            niveau, nom, but = min(candidats, key=lambda x: abs(x[0] - c))
            if but is not None and s * (but - niveau) > 0:
                suite = f"la figure vise {prix(but)}"
            else:
                # Le bord de la zone suivante, à une journée de cours au moins si possible.
                proches = [bas if s == 1 else haut for bas, haut, _ in zones[-s]] + [m200]
                suivants = sorted((y for y in proches if s * (y - niveau) > 0), key=lambda y: s * y)
                assez_loin = [y for y in suivants if abs(y - niveau) > self.d.atr[t]]
                but = next(iter(assez_loin or suivants), None)
                loin = "plus haut" if s == 1 else "plus bas"
                suite = (
                    f"prochain repère vers {prix(but)}" if but else f"pas de repère suivi {loin}"
                )
            cote = "au-dessus" if s == 1 else "au-dessous"
            sortie.append(
                {
                    "sens": s,
                    "si": f"clôture {cote} de {prix(niveau)} ({nom})",
                    "alors": suite,
                    "niveau": _rond(niveau),
                    "objectif": _rond(but),
                }
            )
        return sortie

    def decision(self, bot: str, m: dict, rejeu: dict, reel: dict | None = None) -> dict:
        """Ce que fait le bot à cette clôture. Dès son vrai départ, avec ce qu'il tient vraiment."""
        r = rejeu if reel is None else self._reelle(bot, m, reel)
        action, tenue = r["action"], r["part_tenue"]
        verbe = "renforcer" if action == "acheter" and tenue else action
        raison = (self._raison_f if bot == "F" else self._raison_moyenne)(m, verbe, reel is None)
        if bot != "A" and action not in ("attendre", "vendre"):
            raison = unir(raison, self._raison_taille(m, action, tenue, reel is None))
        if r["vendu_au_stop"]:
            est = "est" if reel else "aurait été"
            raison = (
                f"Stop touché ce jour : tout {est} vendu à {prix(r['vendu_au_stop'])}. {raison}"
            )
            # La vente a eu lieu : sans rachat décidé le soir même, c'est elle que le film montre.
            action = "vendre" if action == "attendre" else action
        sortie = {
            "action": action,
            "part_investie": round(r["part"], 3),
            "part_tenue": round(tenue, 3),
            "raison": raison,
            "change_avis_si": self._change_avis(bot, m, r),
            "reel": reel is not None,
        }
        if reel:
            sortie["ordres"] = reel["ordres"]
            autre = (rejeu["action"], round(rejeu["part"], 3))
            if autre[0] != r["action"] or abs(autre[1] - r["part"]) >= ECART_DIT:
                sortie["rejeu"] = {"action": autre[0], "part_investie": autre[1]}
        return sortie

    def sans_position(self, m: dict) -> dict:
        """La règle du bot F, s'il n'avait rien. Sa taille ne vaut que pour la bougie d'un jour."""
        score, seuil = m["score"], regles.ENTREE
        dit = f"Score {signe(score)}"
        if score >= seuil:
            action, raison = "acheter", f"{dit}, au moins {signe(seuil)} : sa règle dit d'acheter."
            if self.en_jours:
                raison += f" Il mettrait {pct(m['part_voulue'])} de sa poche."
        elif score > SORTIE:
            action = "attendre"
            raison = f"{dit}, il faut {signe(seuil)} pour acheter : sa règle dit d'attendre."
        else:
            action = "attendre"
            raison = f"{dit}, 0 ou moins : sa règle dit d'attendre, ou de vendre s'il en a."
        if not self.en_jours:
            raison += " Les vrais bots ne décident que sur la bougie d'un jour."
        return {"action": action, "raison": raison, "vendrait": bool(score <= SORTIE)}

    @staticmethod
    def _reelle(bot: str, m: dict, reel: dict) -> dict:
        """La règle du bot appliquée à ce qu'il tient dans sa base."""
        tenue = reel["part_tenue"]
        action, cible = regles.decider(bot, m, float(tenue > 0) if bot == "A" else tenue)
        return {
            "action": action,
            "part": tenue if action == "garder" else cible,
            "part_tenue": tenue,
            "stop": reel["stop"],
            "vendu_au_stop": reel["vendu_au_stop"],
        }

    @staticmethod
    def _raison_moyenne(m, action, rejeu: bool) -> str:
        fait = VERBES[action][rejeu]
        if np.isnan(m["moyenne_200"]):
            return f"La moyenne 200 jours n'existe pas encore : {fait}."
        moyenne = f"sa moyenne 200 jours ({prix(m['moyenne_200'])})"
        return {
            "acheter": f"Le cours est au-dessus de {moyenne} : {fait}.",
            "renforcer": f"Le cours reste au-dessus de {moyenne} : {fait}.",
            "alleger": f"Le cours reste au-dessus de {moyenne}, mais il s'agite trop : {fait}.",
            "garder": f"Le cours reste au-dessus de {moyenne} : {fait}.",
            "vendre": f"Le cours passe sous {moyenne} : {fait}.",
            "attendre": f"Le cours est sous {moyenne} : {fait}.",
        }[action]

    @staticmethod
    def _raison_f(m, action, rejeu: bool) -> str:
        score, fait = f"Score {signe(m['score'])}", VERBES[action][rejeu]
        return {
            "acheter": f"{score}, au moins {signe(regles.ENTREE)} : {fait}.",
            "renforcer": f"{score}, encore au-dessus de 0 : {fait}.",
            "alleger": f"{score}, encore au-dessus de 0, mais le cours s'agite trop : {fait}.",
            "garder": f"{score}, encore au-dessus de 0 : {fait}.",
            "vendre": f"{score} : l'avantage de la hausse a disparu, {fait}.",
            "attendre": f"{score}, il faut {signe(regles.ENTREE)} pour acheter : {fait}.",
        }[action]

    @staticmethod
    def _raison_taille(m, action, tenue, rejeu: bool) -> str:
        vol = f"Volatilité {pct(m['volatilite'])} par an"
        voulue = pct(m["part_voulue"])
        if action == "garder":
            return f"{vol} : part voulue {voulue}, part tenue {pct(tenue)}, écart trop petit pour bouger."
        if tenue:
            passe = "serait passée" if rejeu else "passe"
            return f"{vol} : la part {passe} de {pct(tenue)} à {voulue}."
        return f"{vol} : il {'aurait investi' if rejeu else 'investit'} {voulue} de sa poche."

    @staticmethod
    def _change_avis(bot, m, r) -> list[str]:
        investi = r["part"] > 0
        if bot == "F":
            but = f"{SORTIE:.0f} ou moins" if investi else f"au moins {signe(regles.ENTREE)}"
            conditions = [f"score à {but} (aujourd'hui {signe(m['score'])})"]
        elif np.isnan(m["moyenne_200"]):
            conditions = ["200 jours d'historique"]
        else:
            cote = "au-dessous" if investi else "au-dessus"
            conditions = [f"clôture {cote} de {prix(m['moyenne_200'])}, la moyenne 200 jours"]
        if investi:
            ou = (
                f"à {prix(r['stop'])}"
                if r["stop"]
                else f"{pct(regles.STOP)} sous le prix d'achat moyen"
            )
            conditions.append(f"cours {ou}, le stop de sécurité")
        if investi and bot != "A":
            conditions.append(f"part voulue et part tenue à {pct(regles.ECART_MIN)} d'écart")
        return conditions


def _etape(etape: str, reponse: str, apport: float, observations: list[str]) -> dict:
    """poids signé par sens : la somme des étapes de lecture donne le score."""
    apport = round(float(apport), 4)
    return {
        "etape": etape,
        "question": QUESTIONS[etape],
        "reponse": reponse,
        "sens": int(np.sign(apport)),
        "poids": abs(apport),
        "observations": observations,
    }


def _rond(x: float | None) -> float | None:
    return None if x is None else float(f"{x:.6g}")


def _prevision(fiche: dict | None) -> dict | None:
    if fiche is None:
        return None
    p = fiche["prevision"]
    return {
        "horizon_jours": HORIZON,
        "proba_hausse": round(p["proba_hausse"], 3),
        "normale": round(p["normale"], 3),
        "intervalle": [round(x, 3) for x in p["intervalle"]],
        "confiance": "moyenne" if p["bat_la_normale"] else "faible",
        "bat_la_normale": bool(p["bat_la_normale"]),
    }


def _mouvement(fiche: dict | None, m: dict) -> dict | None:
    """Mouvement attendu à 10 jours. Avant 2020, sans modèle : la volatilité brute, sans rang."""
    if fiche is None:
        if np.isnan(m["volatilite"]):
            return None
        brut = 100 * m["volatilite"] * (HORIZON / regles.JOURS_AN) ** 0.5
        return {
            "horizon_jours": HORIZON,
            "pct": round(brut, 1),
            "intervalle_pct": None,
            "annee_pct": None,
            "niveau": None,
        }
    e = fiche["mouvement"]["ecart_type"]
    return {
        "horizon_jours": HORIZON,
        "pct": round(e["pct"], 1),
        "intervalle_pct": [round(x, 1) for x in e["intervalle_pct"]],
        # Le milieu de la dernière année, comme pour `niveau` : les deux ne se contredisent jamais.
        "annee_pct": None if e["annee_pct"] is None else round(e["annee_pct"], 1),
        "niveau": fiche["mouvement"]["niveau"],
    }
