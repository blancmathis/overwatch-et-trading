"""Textes simples du carnet : versions, raisons, lexique et phrase de chaque trade.

Tout vient des trades et des cours. Aucune cause de marché n'est devinée.
"""

import sys

import pandas as pd
from backtests import RACINE

sys.path.append(str(RACINE))
from analyse import regles

SANS_COURS = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
TRADES_MIN = 30
BOTS = {  # les trois simulations en direct : nom, règle en mots simples
    "A": (
        "Suiveur de tendance",
        "Il achète au-dessus de la moyenne de 200 jours, il vend en dessous. Tout ou rien.",
    ),
    "E": (
        "Prudent",
        "La même règle que A, avec une mise plus petite quand le marché s'agite.",
    ),
    "F": (
        "Trader graphique",
        "Il suit le score du graphique : achat à +0,25, vente à 0. Rien n'est prouvé.",
    ),
}
VERSIONS = {
    "A": (
        "Tendance",
        (
            "Le bot achète quand le cours est au-dessus de sa moyenne de 200 jours. "
            "Il vend quand le cours passe en dessous."
        ),
    ),
    "B": (
        "A + état du marché",
        (
            "Comme A, mais le bot achète seulement si le marché monte nettement. "
            "Il vend aussi quand le marché baisse nettement."
        ),
    ),
    "C": (
        "B + bougies",
        (
            "Comme B, mais le bot attend en plus une bougie de hausse pour acheter. "
            "Une bougie de baisse suffit pour vendre."
        ),
    ),
    "D": (
        "C + figures",
        (
            "Comme C, mais le bot regarde aussi les figures, des formes que le cours "
            "dessine sur plusieurs semaines."
        ),
    ),
}

RAISONS = {
    "Tendance : cours au-dessus de la moyenne 200 j": "cours au-dessus de sa moyenne de 200 jours",
    "régime haussier": "marché en hausse",
    "régime stagnant": "marché sans direction",
    "avalement haussier": "bougie de hausse (avalement)",
    "marteau": "bougie de hausse (marteau)",
    "étoile du matin": "bougie de hausse (étoile du matin)",
    "double creux": "figure de hausse (double creux)",
    "cassure de range par le haut": "sortie d'une zone calme par le haut",
    "Tendance : cours sous la moyenne 200 j": "cours passé sous sa moyenne de 200 jours",
    "régime baissier": "marché en baisse",
    "alerte avalement baissier": "bougie de baisse (avalement)",
    "alerte étoile filante": "bougie de baisse (étoile filante)",
    "alerte étoile du soir": "bougie de baisse (étoile du soir)",
    "alerte double sommet": "figure de baisse (double sommet)",
    "alerte cassure de range par le bas": "sortie d'une zone calme par le bas",
    "Stop de sécurité -20 %": "arrêt de sécurité, 20 % sous le prix d'achat moyen",
    "Fin de la période de test": "fin de la période de test",
}

# Le régime du moteur, en mots simples.
COURBES = {
    "haussier": {"type": "haussière", "texte": "Le cours monte, et le mouvement est net."},
    "stagnant": {
        "type": "stagnante",
        "texte": "Le mouvement n'est pas assez net pour parler d'une direction.",
    },
    "baissier": {"type": "baissière", "texte": "Le cours baisse, et le mouvement est net."},
}
# Ce qu'une forme confirmée est devenue depuis.
SUITES = {"annulee": " Annulée depuis.", "atteinte": " Objectif atteint depuis."}
PARIS = "Europe/Paris"

LEXIQUE = {
    "Mise": "Le montant que le bot place dans un trade. S'il achète en plusieurs fois, c'est la "
    "somme des achats.",
    "Trade": "Un achat suivi de sa vente. Prudent et Trader graphique peuvent acheter et vendre en "
    "plusieurs fois : cela reste un seul trade.",
    "Part tenue": "Ce qu'un bot a placé dans une crypto, sur la moitié de son argent. 0 % : rien. "
    "100 % : tout. Prudent et Trader graphique ont deux moitiés fixes, BTC et ETH. Suiveur de "
    "tendance partage tout son argent en deux à chaque achat.",
    "Score du graphique": "Le résumé des indices lus sur le graphique, de −1 (baisse) à +1 "
    "(hausse). Le détail est dans l'onglet « Dans sa tête ».",
    "USDT": "Une monnaie numérique qui suit le dollar américain. Ce n'est pas un euro.",
    "Frais": "0,35 % à l'achat et 0,35 % à la vente. C'est une hypothèse : 0,25 % pour la bourse, "
    "et 0,10 % parce que le prix obtenu est souvent un peu moins bon que le prix affiché.",
    "Pire baisse": "La plus forte chute de la valeur du portefeuille depuis son plus haut.",
    "Acheter et garder": "La comparaison simple : tout placer le premier jour, moitié BTC, "
    "moitié ETH, puis ne plus rien faire. Mêmes frais.",
    "Moyenne de 200 jours": "Le cours moyen des 200 derniers jours. Au-dessus, la tendance longue "
    "est à la hausse. En dessous, elle est à la baisse.",
    "Marché en hausse, en baisse, sans direction": "Le bot compare le cours à sa moyenne de "
    "50 jours, puis mesure si le mouvement est net. S'il ne l'est pas, le marché est sans "
    "direction.",
    "Bougie": "Le résumé d'une journée de cours : ouverture, plus haut, plus bas, clôture. "
    "Certaines formes sont lues comme un signe de hausse ou de baisse.",
    "Figure": "Une forme dessinée par le cours sur plusieurs semaines. Exemple : le double creux, "
    "deux points bas au même niveau.",
    "Zone calme": "Une période où le cours reste entre deux niveaux proches.",
    "Arrêt de sécurité": "Une vente automatique si le cours tombe 20 % sous le prix d'achat moyen. "
    "Un achat de renfort plus cher fait monter ce prix. Il ne redescend jamais.",
}


def raison(brute: str) -> str:
    """Raison en mots simples. Un libellé inconnu reste tel quel."""
    cause, _, detail = brute.partition(" ; ")
    texte = " + ".join(RAISONS.get(r, r) for r in cause.split(" + "))
    return texte[:1].upper() + texte[1:] + (f" ; {detail}" if detail else "")


def nombre(valeur: float, decimales: int = 2) -> str:
    """Écriture française : espace fine pour les milliers, virgule pour les décimales."""
    return f"{valeur:,.{decimales}f}".replace(",", "\u202f").replace(".", ",").replace("-", "−")


def _cours_de(crypto: str) -> str:
    return f"le cours de l'{crypto}" if crypto[0] in "AEIOU" else f"le cours du {crypto}"


def pourcent(valeur: float, decimales: int = 0, signe: bool = False) -> str:
    plus = "+" if signe and round(valeur * 100, decimales) > 0 else ""
    return f"{plus}{nombre(valeur * 100, decimales)}\u00a0%"


def et(mots: list[str]) -> str:
    return " et ".join([", ".join(mots[:-1]), mots[-1]] if len(mots) > 1 else mots)


def analyse_du_jour(jour: dict | None, marche: dict) -> bool:
    """Un film en retard ne décide rien : son score et ses parts datent d'une autre clôture."""
    return bool(jour) and jour["date"] == f"{marche['date']:%Y-%m-%d}"


NOMS_ACTIONS = {"acheter": "Acheter", "garder": "Garder", "alleger": "Alléger",
                "vendre": "Vendre", "attendre": "Attendre"}  # fmt: skip


def decision(
    bot: str, marche: dict, tenu: float, jour: dict | None = None, fait: bool = False
) -> dict:
    """Décision à la dernière clôture : les règles du bot, avec ce qu'il tenait vraiment.

    `tenu` : part tenue à cette clôture. `fait` : un ordre a été exécuté depuis.
    """
    lu = jour if analyse_du_jour(jour, marche) else {}
    score, voulue = lu.get("score"), lu.get("part_voulue")
    m = {
        "close": marche["cloture"],
        "moyenne_200": marche["moyenne"],
        "score": float("nan") if score is None else score,
        "part_voulue": float("nan") if voulue is None else voulue,
    }
    entree, sortie = regles.signaux(bot, m)
    if bot == "F":
        manque = score is None or voulue is None
    else:
        manque = bot == "E" and voulue is None and not sortie and bool(entree or tenu)
    if manque:
        texte = "L'analyse du graphique manque."
        if jour:
            texte = f"La dernière analyse date du {pd.Timestamp(jour['date']):%d/%m/%Y}."
        return {"crypto": marche["crypto"], "nom": "À venir", "texte": texte}
    # A est tout ou rien : sa part suit le cours, mais il ne l'ajuste jamais.
    action, cible = regles.decider(bot, m, bool(tenu) * 1.0 if bot == "A" else tenu)
    nom = "Renforcer" if action == "acheter" and tenu else NOMS_ACTIONS[action]
    texte = f"tient {pourcent(tenu)}"
    if action not in ("garder", "attendre"):
        texte = f"veut {pourcent(cible)}, {'tenait' if fait else 'tient'} {pourcent(tenu)}"
        if fait:
            texte += ". Ordre passé depuis"
    return {"crypto": marche["crypto"], "nom": nom, "texte": texte[0].upper() + texte[1:]}


def pourquoi(
    bot: str, lance: bool, fermes: int, ouverts: int, marches: list[dict], films: dict
) -> str:
    """Pourquoi le bot n'a pas de position, ou combien il en a. Vide de toute cause de marché."""
    if not lance:
        return "Pas encore lancé."
    if ouverts:
        pluriel = "s" if ouverts > 1 else ""
        return f"Il a {ouverts} position{pluriel} ouverte{pluriel}."
    debut = "Aucune position ouverte" if fermes else "Aucun trade pour l'instant"
    if bot == "F":
        scores = [
            f"{c} {'+' if j['score'] > 0 else ''}{nombre(j['score'])}"
            for m in marches
            if analyse_du_jour(j := films.get(c := m["crypto"]), m) and j["score"] is not None
        ]
        lus = f"Score du graphique : {et(scores)}. " if scores else ""
        return f"{debut}. {lus}Il achète à partir de +{nombre(regles.ENTREE)}."
    if not marches:
        return f"{debut}. Les cours manquent : la raison ne peut pas être calculée."
    dessous = [m["crypto"] for m in marches if m["ecart"] <= 0]
    dessus = [m["crypto"] for m in marches if m["ecart"] > 0]
    phrases = [f"{debut}."]
    if dessous:
        verbe = "sont" if len(dessous) > 1 else "est"
        moyenne = "leur" if len(dessous) > 1 else "sa"
        phrases.append(f"{et(dessous)} {verbe} sous {moyenne} moyenne de 200 jours.")
        phrases.append("Il achète seulement au-dessus. Il garde donc son argent.")
    if dessus:
        verbe = "sont" if len(dessus) > 1 else "est"
        phrases.append(f"{et(dessus)} {verbe} au-dessus : achat attendu.")
    return " ".join(phrases)


def jour_francais(date) -> str:
    """« 1er janvier 2027 »."""
    d = pd.Timestamp(date)
    mois = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
    return f"{'1er' if d.day == 1 else d.day} {mois.split()[d.month - 1]} {d.year}"


def alertes_analyse(films: dict, marches: list[dict]) -> list[str]:
    """Ce qui rend la lecture du graphique vieille ou moins sûre. Le site et l'Excel l'affichent."""
    if not films:
        return ["La lecture du graphique manque. Les décisions de Prudent et de Trader aussi."]
    d, alertes = next(iter(films.values()))["donnees"], []
    if d.get("fraiches") is False:
        lues = pd.Timestamp(d["telechargees_le"]).tz_convert(PARIS)
        alertes.append(
            f"Bougies hors ligne depuis le {jour_francais(lues)} à {lues:%H:%M}. La lecture du "
            "graphique utilise les dernières gardées."
        )
    if any(not analyse_du_jour(films.get(m["crypto"]), m) for m in marches):
        vieille = min(j["date"] for j in films.values())
        alertes.append(f"La lecture du graphique s'arrête au {jour_francais(vieille)}.")
    if d.get("prevision_perimee"):
        alertes.append(
            f"Modèle de prévision périmé : il n'apprend plus depuis le "
            f"{jour_francais(d['modele_jusqu_au'])}. Les bots ne s'en servent pas."
        )
    return alertes


def classement(bots: list[dict]) -> dict:
    """La phrase de tête, et ce qui empêche encore de comparer les bots."""
    connus = [b for b in bots if b["valeur"] is not None]
    if not any(b["lance"] for b in bots):
        return {"phrase": "Aucun bot n'est encore lancé.", "notes": []}
    if not connus:
        return {"phrase": "Classement inconnu : le dernier cours manque.", "notes": []}
    premiers = [b for b in connus if b["rang"] == 1]
    gain = pourcent(premiers[0]["gain_pct"], 1, signe=True)
    noms = et([b["nom"] for b in premiers])
    if len(connus) == 1:
        phrase = f"{noms} est seul en course : {gain}."
    elif len(premiers) == len(connus):
        phrase = f"Égalité entre {noms} : {gain}."
    else:
        seul = len(premiers) == 1
        verbe = "est en tête" if seul else "sont en tête"
        if premiers[0]["gain_pct"] < 0:
            verbe = "perd le moins" if seul else "perdent le moins"
        phrase = f"{noms} {verbe} : {gain}."
    notes = []
    if len(connus) > 1:
        # En heure de Paris, comme les dates affichées à côté.
        if len({pd.Timestamp(b["depart"]).tz_convert(PARIS).date() for b in connus}) > 1:
            notes.append(
                "Les bots n'ont pas commencé le même jour. Le classement ne compare donc pas "
                "les mêmes journées."
            )
        if min(len(b["trades"]) for b in connus) < TRADES_MIN:
            notes.append(f"Moins de {TRADES_MIN} trades fermés par bot : trop peu pour juger.")
    return {"phrase": phrase, "notes": notes}


def compter_ordres(achats: int, ventes: int) -> str:
    """« 3 achats, 1 vente »."""
    comptes = ((achats, "achat"), (ventes, "vente"))
    return ", ".join(f"{n} {mot}{'s' if n > 1 else ''}" for n, mot in comptes if n)


def position_ouverte(
    crypto: str, achat: float, prix: float | None, achats: int = 1, ventes: int = 0
) -> str:
    if prix is None:
        return "Position ouverte. Le dernier cours manque."
    mouvement = (prix / achat - 1) * 100
    cours = _cours_de(crypto)
    if achats + ventes > 1:
        cote = "au-dessus" if mouvement >= 0 else "en dessous"
        return (
            f"Position ouverte. {cours[0].upper()}{cours[1:]} est "
            f"{nombre(abs(mouvement), 1)}\u00a0% {cote} de son prix d'achat moyen."
        )
    verbe = "monté" if mouvement >= 0 else "baissé"
    return (
        f"Position ouverte. {cours[0].upper()}{cours[1:]} a {verbe} de "
        f"{nombre(abs(mouvement), 1)}\u00a0% depuis l'achat."
    )


def trade_a_plusieurs_ordres(trade, achats: int, ventes: int) -> str:
    """Un trade ajusté en route : seuls les prix moyens ont un sens."""
    mouvement = (trade.prix_sortie / trade.prix_entree - 1) * 100
    cote = "au-dessus" if mouvement >= 0 else "en dessous"
    jours = trade.duree_jours
    phrase = (
        f"{compter_ordres(achats, ventes).replace(', ', ' et ')} en {jours} "
        f"jour{'s' if jours > 1 else ''}. Prix de vente moyen "
        f"{nombre(abs(mouvement), 1)}\u00a0% {cote} du prix d'achat moyen"
    )
    if mouvement >= 0 and trade.gain_net_usdt <= 0:
        phrase += ", mais les frais ont coûté plus que la hausse"
    phrase += "."
    if trade.raison_sortie.startswith("Stop"):
        phrase += " L'arrêt de sécurité a déclenché la vente."
    return phrase


def lignes_trades(trades: pd.DataFrame, clotures, cout: float) -> list[dict]:
    """Les trades fermés comme le site et l'Excel les affichent. Colonnes de `table_trades`."""
    return [
        {
            "numero": numero,
            "crypto": t.paire.split("/")[0],
            "date_entree": t.date_entree,
            "prix_entree": t.prix_entree,
            "mise": t.mise_usdt,
            "raison_entree": raison(t.raison_entree),
            "date_sortie": t.date_sortie,
            "prix_sortie": t.prix_sortie,
            "raison_sortie": raison(t.raison_sortie),
            "frais": round(t.quantite * (t.prix_entree + t.prix_sortie) * cout, 2),
            "gain": t.gain_net_usdt,
            "gain_pct": round(t.gain_net_pct / 100, 4),
            "duree": t.duree_jours,
            "phrase": ce_qui_s_est_passe(t, clotures.get(t.paire, SANS_COURS)),
        }
        for numero, t in enumerate(trades.itertuples(), 1)
    ]


def ce_qui_s_est_passe(trade, clotures: pd.Series) -> str:
    """Une ou deux phrases courtes tirées du trade et des clôtures quotidiennes de sa crypto."""
    cours = _cours_de(trade.paire.split("/")[0])
    mouvement = (trade.prix_sortie / trade.prix_entree - 1) * 100
    jours = trade.duree_jours
    duree = "dans la journée" if jours < 1 else f"en {jours} jour{'s' if jours > 1 else ''}"
    verbe = "monté" if mouvement >= 0 else "baissé"
    phrase = f"{cours} a {verbe} de {nombre(abs(mouvement), 1)}\u00a0% {duree}"

    if trade.gain_net_usdt > 0:
        phrase = f"{phrase}."
    elif mouvement >= 0:
        phrase = f"{phrase}, mais les frais ont coûté plus que la hausse."
    elif jours <= 7:
        phrase = f"faux départ : {phrase}."
    else:
        phrase = f"{phrase}."

    ouvert = (clotures.index >= trade.date_entree) & (clotures.index < trade.date_sortie)
    if ouvert.any():
        sommet = (clotures[ouvert].max() / trade.prix_entree - 1) * 100
        if sommet >= 5 and sommet - mouvement >= 5:
            phrase += f" Au plus haut, il avait pris {nombre(sommet, 1)}\u00a0%."
    if trade.raison_sortie.startswith("Stop"):
        phrase += " L'arrêt de sécurité a déclenché la vente."
    return phrase[0].upper() + phrase[1:]
