"""La lecture du bot, mise en face de celle du joueur, et la règle fixe du résultat.

Tout se calcule sur des bougies finies, coupées à l'instant choisi. Aucune date n'en sort : les
traits sont donnés en rang de bougie.
"""

import re

import numpy as np

from analyse import cerveau
from analyse.base import REGISTRE, nombre, prix

# --- Règles fixées avant le premier essai. Ne pas les régler d'après le carnet. ---------
HORIZON = 10  # bougies entre l'instant choisi et le résultat
SEUIL_ATR = 1.0  # en dessous d'une taille de bougie normale (ATR 14), le cours n'a pas bougé
MINIMUM = 30  # essais jugés avant de comparer
PROCHE_ATR = 1.0  # deux prix à moins d'une bougie normale désignent le même endroit
PENCHE = 0.2  # force d'une famille (de -1 à 1) à partir de laquelle elle a un sens
VOLUME_FORT, VOLUME_FAIBLE = 1.5, 0.7  # fois la moyenne de 20 bougies
TRAITS_MAX = {"ligne": 3, "figure": 2}  # dessinés d'office ; le reste s'éclaire au toucher

NSP = "nsp"
CHOIX = {
    "tendance": ("monte", "baisse", "plate", NSP),
    "elan": ("haut", "bas", "neutre", NSP),
    "volume": ("fort", "normal", "faible", NSP),
    "direction": ("monte", "baisse", "pas_clair"),
    "action": ("acheter", "attendre", "vendre", NSP),
}
# Choix de la page -> (son nom, les types du moteur, le sens demandé pour une bougie).
FIGURES = {
    "double_creux": ("Double creux", r"(double|triple)_creux", 0),
    "double_sommet": ("Double sommet", r"(double|triple)_sommet", 0),
    "tete_epaules": ("Tête et épaules", r"tete_epaules", 0),
    "triangle": ("Triangle ou biseau", r"triangle|biseau", 0),
    "couloir": ("Couloir à plat", r"rectangle", 0),
    "drapeau": ("Drapeau", r"drapeau|fanion", 0),
    "tasse": ("Tasse avec anse", r"tasse", 0),
    "bougie_hausse": ("Bougie de hausse", None, 1),
    "bougie_baisse": ("Bougie de baisse", None, -1),
}
DIT = {
    "tendance": {"monte": "Elle monte", "baisse": "Elle baisse", "plate": "Elle est plate"},
    "elan": {"haut": "Vers le haut", "bas": "Vers le bas", "neutre": "Pas vraiment"},
    "volume": {
        "fort": "Plus fort que d'habitude",
        "normal": "Comme d'habitude",
        "faible": "Plus faible que d'habitude",
    },
    "direction": {"monte": "Ça monte", "baisse": "Ça baisse", "pas_clair": "Pas clair"},
    "action": {"acheter": "Acheter", "attendre": "Attendre", "vendre": "Vendre"},
}
SENS = {"monte": 1, "baisse": -1, "pas_clair": 0}


class ReponseInvalide(ValueError):
    pass


def valider(brut) -> dict:
    """La réponse propre et complète. Une question sautée devient « je ne sais pas »."""
    if not isinstance(brut, dict):
        raise ReponseInvalide("Réponse illisible.")
    propre = {}
    for cle, choix in CHOIX.items():
        valeur = brut.get(cle, NSP)
        if valeur not in choix:
            raise ReponseInvalide(
                "Choisis d'abord : ça monte, ça baisse ou pas clair."
                if cle == "direction"
                else f"Réponse inconnue pour « {cle} »."
            )
        propre[cle] = valeur
    propre["niveaux"] = _liste(brut.get("niveaux"), 8, _prix)
    propre["figures"] = _liste(brut.get("figures"), len(FIGURES) + 1, _figure)
    propre["faux"] = None if brut.get("faux") is None else _prix(brut["faux"])
    propre["note"] = str(brut.get("note") or "").strip()[:1000]
    return propre


def _liste(brut, maximum: int, lire):
    """None : « je ne sais pas ». Une liste vide : « je n'en vois pas »."""
    if brut is None or brut == NSP:
        return None
    if not isinstance(brut, list) or len(brut) > maximum:
        raise ReponseInvalide("Trop de réponses à une question.")
    return list(dict.fromkeys(lire(x) for x in brut))


def _prix(x) -> float:
    if isinstance(x, bool) or not isinstance(x, int | float) or not 0 < x < 1e9:
        raise ReponseInvalide("Ce prix n'est pas valable.")
    return float(x)


def _figure(x) -> str:
    if x not in FIGURES:
        raise ReponseInvalide("Figure inconnue.")
    return x


# --- L'analyse --------------------------------------------------------------------------


def analyser(
    df, paire: str, reference, reponse: dict, montrees: int, preuves=None, fiche=None
) -> dict:
    """Ce que la page reçoit à l'étape 3. montrees : nombre de bougies finies déjà affichées.

    preuves, fiche : ce que rendent Avis.preuves et Avis.jour de etude/avis.py, ou None.
    """
    lu = cerveau.lire_derniere(df, paire, reference, preuves)
    d, decalage = lu["donnees"], len(df) - montrees
    cles = {f"{o.type}:{d.jour(o.debut)}:{d.jour(o.vu)}": _cle(d, o) for _, o in lu["pesees"]}
    # Sans le fichier de l'étude, mieux vaut se taire que dire « aucune preuve à cette date ».
    muette = preuves is None and d.pas in cerveau.ETUDIEES
    points, a_toi, au_bot = comparer(lu, reponse)
    cours, atr = float(d.c[-1]), float(d.atr[-1])
    return {
        "avis": lu["avis"],
        "score": lu["score"],
        "phrase": lu["phrase"],
        "action": lu["decision"]["action"],
        "prix": cours,
        "atr": atr,
        "points": points,
        "toi_seul": a_toi,
        "bot_seul": au_bot,
        "etapes": [
            {k: e[k] for k in ("etape", "question", "reponse", "sens")}
            | {"indices": [cles[x] for x in e["observations"] if x in cles]}
            for e in lu["etapes"]
            if not (muette and e["etape"] == "preuves")
        ],
        "chances": _chances(fiche),
        "scenarios": lu["scenarios"],
        "indices": _indices(lu, decalage),
        "moyenne_200": [None if np.isnan(x) else float(x) for x in lu["moyenne_200"][-montrees:]],
    }


def _chances(fiche: dict | None) -> dict | None:
    """Les chiffres de l'étude, sans aucune date. Ils n'existent que pour la bougie d'un jour."""
    if fiche is None:
        return None
    sens, force = fiche["prevision"], fiche["mouvement"]["ecart_type"]
    return {
        "hausse": sens["proba_hausse"],
        "normale": sens["normale"],
        "bat_la_normale": bool(sens.get("bat_la_normale")),
        "mouvement_pct": force["pct"],
        "habitude_pct": force.get("annee_pct"),
        "perime": bool(fiche["modele"]["perime"]),
    }


def _cle(d, o) -> str:
    """Sans date : elle trahirait un moment surprise."""
    return f"{o.type}:{d.n - 1 - o.debut}:{d.n - 1 - o.vu}"


def _indices(lu: dict, decalage: int) -> list[dict]:
    d, t = lu["donnees"], lu["donnees"].n - 1
    proches = {id(o) for s in (1, -1) for o in _zones(lu, s)[:2]}
    reste, sortie = dict(TRAITS_MAX), []
    for poids, o in lu["pesees"] + [(0.0, o) for o in lu["formation"][:1]]:
        fiche = REGISTRE[o.type]
        office = id(o) in proches
        if fiche.famille in reste and reste[fiche.famille] > 0:
            office, reste[fiche.famille] = True, reste[fiche.famille] - 1
        sortie.append(
            {
                "id": _cle(d, o),
                "type": o.type,
                "nom": o.nom,
                "famille": fiche.famille,
                "sens": fiche.sens,
                "poids": round(poids, 4),
                "constat": o.constat,
                "office": office,
                "debut": o.debut - decalage,
                "vu": o.vu - decalage,
                "dessin": [
                    {
                        "forme": x.forme,
                        "role": x.role,
                        "points": [[int(i) - decalage, float(y)] for i, y in x.points],
                    }
                    for x in o.dessins
                    if x.depuis <= t
                ],
            }
        )
    return sortie


def _zones(lu: dict, sens: int) -> list:
    """Supports (1) ou résistances (-1) suivis, du plus proche au plus loin."""
    nom, cours = ("support" if sens == 1 else "resistance"), lu["donnees"].c[-1]
    trouvees = [o for _, o in lu["pesees"] if o.type == nom]
    return sorted(trouvees, key=lambda o: min(abs(y - cours) for _, y in o.dessins[0].points))


# --- Point par point --------------------------------------------------------------------


def comparer(lu: dict, r: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """(points, ce que le joueur a vu et pas le bot, et l'inverse)."""
    d, textes = lu["donnees"], {e["etape"]: e["reponse"] for e in lu["etapes"]}
    a_toi: list[dict] = []
    au_bot: list[dict] = []

    def point(cle, nom, toi, bot, accord, detail=""):
        return {"cle": cle, "nom": nom, "toi": toi, "bot": bot, "accord": accord, "detail": detail}

    def choix(cle, nom, bot, detail):
        toi = r[cle]
        dit = "Je ne sais pas" if toi == NSP else DIT[cle][toi]
        return point(cle, nom, dit, DIT[cle][bot], None if toi == NSP else toi == bot, detail)

    famille = lu["familles"]["tendance"]
    tendance = "monte" if famille >= PENCHE else "baisse" if famille <= -PENCHE else "plate"
    points = [choix("tendance", "Tendance", tendance, textes["tendance"])]

    # Les prix qui comptent.
    zones = _zones(lu, 1) + _zones(lu, -1)
    marge, trouvees, communs = PROCHE_ATR * d.atr[-1], set(), 0
    for y in r["niveaux"] or []:
        ici = {id(o) for o in zones if _bords(o)[0] - marge <= y <= _bords(o)[1] + marge}
        trouvees |= ici
        communs += bool(ici)
        if not ici:
            a_toi.append({"texte": f"Ta ligne à {prix(y)}. Le bot n'y suit aucune zone."})
    proches = [o for s in (1, -1) for o in _zones(lu, s)[:2]]
    for o in proches:
        if id(o) not in trouvees:
            au_bot.append({"texte": _dire_zone(o), "id": _cle(d, o)})
    toi = r["niveaux"]
    if toi is None:
        dit, accord = "Je ne sais pas", None
    elif not toi:
        dit, accord = "Je n'en vois pas", not zones
    else:
        dit = ", ".join(prix(y) for y in sorted(toi, reverse=True))
        accord = communs > 0
        if len(toi) > 1 and zones:
            dit += f" ({communs} sur {len(toi)} chez le bot)"
    vues = " ; ".join(_dire_zone(o, False) for o in proches[:4]) or "Aucune zone suivie"
    points.append(point("niveaux", "Prix qui comptent", dit, vues, accord, textes["niveaux"]))

    # Figures et bougies : ce qui pèse, plus la figure que le bot surveille.
    vus = [o for _, o in lu["pesees"] if REGISTRE[o.type].famille in ("figure", "bougie")]
    vus += [o for o in lu["formation"][:1] if o not in vus]
    reconnus, dits = set(), []
    for cle in r["figures"] or []:
        nom, motif, sens = FIGURES[cle]
        dits.append(nom)
        siens = {
            id(o)
            for o in vus
            if (
                re.match(motif, o.type)
                if motif
                else REGISTRE[o.type].famille == "bougie" and o.sens == sens
            )
        }
        reconnus |= siens
        if not siens:
            a_toi.append({"texte": f"{nom}. Le bot n'en voit pas ici."})
    noms = list(dict.fromkeys(o.nom for o in vus))
    if r["figures"] is None:
        dit, accord = "Je ne sais pas", None
    elif not dits:
        dit, accord = "Je n'en vois pas", not vus
    else:
        dit, accord = ", ".join(dits), bool(reconnus)
    for o in [o for o in vus if id(o) not in reconnus][:3]:
        au_bot.append({"texte": f"{o.nom}. {o.constat}", "id": _cle(d, o)})
    detail = " ".join(textes[k] for k in ("figures", "bougies"))
    bot = cerveau.enumerer(noms, 3) if noms else "Rien de net"
    points.append(point("figures", "Figure ou bougie", dit, bot, accord, detail))

    rsi, moyen = d.rsi[-1], d.volume_moyen[-1]
    elan = "haut" if rsi >= 55 else "bas" if rsi <= 45 else "neutre"
    points.append(choix("elan", "Élan", elan, textes["elan"]))
    fois = d.v[-1] / moyen if moyen > 0 else 1.0
    volume = "fort" if fois >= VOLUME_FORT else "faible" if fois <= VOLUME_FAIBLE else "normal"
    points.append(choix("volume", "Volume", volume, textes["volume"]))

    # Le bot peut aussi tenir compte de ce que la page n'a pas demandé.
    deja = {"niveau", "figure", "bougie"}
    autres = [o for _, o in lu["pesees"] if REGISTRE[o.type].famille not in deja]
    for o in list({o.type: o for o in reversed(autres)}.values())[::-1][:3]:
        au_bot.append({"texte": f"{o.nom}. {o.constat}", "id": _cle(d, o)})

    sens = {"hausse": "monte", "baisse": "baisse", "partage": "pas_clair"}[lu["avis"]]
    points.append(choix("direction", "Direction", sens, lu["phrase"]))
    decision = lu["decision"]
    possibles = {decision["action"]} | ({"vendre"} if decision["vendrait"] else set())
    dit = "Je ne sais pas" if r["action"] == NSP else DIT["action"][r["action"]]
    bot = (
        "Attendre, ou vendre s'il en a"
        if decision["vendrait"]
        else DIT["action"][decision["action"]]
    )
    accord = None if r["action"] == NSP else r["action"] in possibles
    points.append(point("action", "Que faire", dit, bot, accord, decision["raison"]))
    points.append(point("faux", "Prix qui donne tort", *_faux(lu, r, marge)))
    return points, a_toi, au_bot


def _faux(lu: dict, r: dict, marge: float) -> tuple[str, str, bool | None, str]:
    """Le prix qui contredirait l'idée du joueur, face au premier prix que le bot surveille."""
    sens, cours = SENS[r["direction"]], lu["donnees"].c[-1]
    dit = "Je ne sais pas" if r["faux"] is None else prix(r["faux"])
    contraires = [s for s in lu["scenarios"] if not sens or s["sens"] == -sens]
    if not contraires:
        return dit, "Aucun prix suivi de ce côté", None, ""
    bot = " ; ".join(phrase_si(s) for s in contraires)
    if r["faux"] is None or not sens:
        return dit, bot, None, ""
    if sens * (cours - r["faux"]) <= 0:
        cote = "sous le" if sens == 1 else "au-dessus du"
        return dit, bot, False, f"Pour cette idée, le prix qui donne tort se place {cote} cours."
    ecart = abs(r["faux"] - contraires[0]["niveau"])
    if ecart <= marge:
        return dit, bot, True, "Vos deux prix sont à moins d'une bougie normale l'un de l'autre."
    loin = nombre(ecart / lu["donnees"].atr[-1])
    return dit, bot, False, f"Vos deux prix sont à {loin} bougies normales l'un de l'autre."


def phrase_si(scenario: dict) -> str:
    return cerveau.phrase(scenario["si"]).removesuffix(".")


def _bords(o) -> tuple[float, float]:
    hauteurs = [y for _, y in o.dessins[0].points]
    return min(hauteurs), max(hauteurs)


def _dire_zone(o, entier: bool = True) -> str:
    bas, haut = _bords(o)
    nom = "Support" if o.type == "support" else "Résistance"
    return f"{nom} de {prix(bas)} à {prix(haut)}{'.' if entier else ''}"


# --- Le résultat ------------------------------------------------------------------------


def resultat(depart: float, atr: float, arrivee: float, direction: str, avis: str) -> dict:
    """Ce qu'a fait le cours HORIZON bougies plus tard. Même règle pour le joueur et pour le bot."""
    ecart = arrivee - depart
    issue = "pas_bouge" if abs(ecart) < SEUIL_ATR * atr else "monte" if ecart > 0 else "baisse"
    bot = {"hausse": "monte", "baisse": "baisse", "partage": "pas_clair"}[avis]
    return {
        "arrivee": arrivee,
        "variation": ecart / depart,
        "en_atr": abs(ecart) / atr,
        "issue": issue,
        "toi": juger(direction, issue),
        "bot": juger(bot, issue),
    }


def juger(direction: str, issue: str) -> str:
    """« Pas clair » ne parie pas. Un cours qui n'a pas bougé ne donne raison à personne."""
    if direction == "pas_clair":
        return "sans_avis"
    if issue == "pas_bouge":
        return "nul"
    return "juste" if direction == issue else "faux"


def bilan(resultats: list[dict]) -> dict:
    """Sur les mêmes essais jugés : le joueur, puis « toujours hausse », puis le bot."""
    juges = [r for r in resultats if r["toi"] in ("juste", "faux")]
    du_bot = [r for r in juges if r["bot"] in ("juste", "faux")]
    n = len(juges)
    justes = sum(r["toi"] == "juste" for r in juges)
    hausse = sum(r["issue"] == "monte" for r in juges)
    if n < MINIMUM:
        verdict = f"{n} essai{'s' if n > 1 else ''} jugé{'s' if n > 1 else ''} sur {MINIMUM}. C'est trop peu pour juger."
    else:
        mot = "mieux que" if justes > hausse else "moins bien que" if justes < hausse else "comme"
        verdict = (
            f"Tu fais {mot} « toujours hausse » sur {n} essais. "
            "Un petit écart peut venir du hasard."
        )
    return {
        "termines": len(resultats),
        "juges": n,
        "minimum": MINIMUM,
        "assez": n >= MINIMUM,
        "justes": justes,
        "toujours_hausse": hausse,
        "bot_juges": len(du_bot),
        "bot_justes": sum(r["bot"] == "juste" for r in du_bot),
        "verdict": verdict,
    }
