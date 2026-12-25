"""Écrit le classeur Excel : Bots et En direct, puis Trades et Résumé (tests), et Lisez-moi."""

from datetime import datetime
from typing import BinaryIO

import xlsxwriter
from backtests import CAPITAL
from carnet_textes import BOTS, LEXIQUE, VERSIONS

COLONNES = [  # clé du trade, titre, largeur, format
    ("numero", "N°", 6, "entier"),
    ("version", "Version", 9, "texte"),
    ("nom_periode", "Période", 10, "texte"),
    ("crypto", "Crypto", 8, "texte"),
    ("date_entree", "Date d'entrée", 13, "date"),
    ("prix_entree", "Prix d'entrée (USDT)", 14, "montant"),
    ("mise", "Mise (USDT)", 13, "montant"),
    ("raison_entree", "Raison d'entrée", 44, "texte"),
    ("date_sortie", "Date de sortie", 13, "date"),
    ("prix_sortie", "Prix de sortie (USDT)", 14, "montant"),
    ("raison_sortie", "Raison de sortie", 40, "texte"),
    ("frais", "Frais (USDT)", 11, "montant"),
    ("gain", "Gain ou perte (USDT)", 15, "signe"),
    ("gain_pct", "Gain ou perte (%)", 12, "pourcent"),
    ("duree", "Durée (jours)", 9, "entier"),
    ("phrase", "Ce qui s'est passé", 62, "texte"),
]
COLONNES_DIRECT = [
    ("bot", "Bot", 22, "texte"),
    ("numero", "N°", 6, "entier"),
    ("etat", "État", 10, "texte"),
    ("nb_ordres", "Ordres", 18, "texte"),
    ("crypto", "Crypto", 8, "texte"),
    ("date_entree", "Date d'entrée", 13, "date"),
    ("prix_entree", "Prix d'achat moyen (USDT)", 14, "montant"),
    ("mise", "Mise totale (USDT)", 13, "montant"),
    *COLONNES[7:9],
    ("prix_sortie", "Prix de vente moyen ou dernier cours (USDT)", 18, "montant"),
    *COLONNES[10:],
]
FORMATS = {
    "texte": {"text_wrap": True, "align": "left", "indent": 1},
    "entier": {"num_format": "0"},
    "date": {"num_format": "dd/mm/yyyy", "align": "left", "indent": 1},
    "montant": {"num_format": "#,##0.00"},
    "signe": {"num_format": "+#,##0.00;-#,##0.00;0.00"},
    "pourcent": {"num_format": "+0.0%;-0.0%;0.0%"},
    "part": {"num_format": "0%"},
}
POLICE = {"font_name": "Arial", "font_size": 10, "valign": "top"}
ENTETE_STYLE = POLICE | {
    "bold": True,
    "text_wrap": True,
    "bg_color": "#1F3A5F",
    "font_color": "#FFFFFF",
}
ENTETE, PREMIERE = 2, 3  # lignes de la feuille Trades, à partir de 0
ENTETE_DIRECT = 3  # ligne des titres des feuilles Bots et En direct, à partir de 0


def ecrire(fichier: BinaryIO, cas: list[dict], direct: dict) -> None:
    """`cas` et `direct` : préparés par carnet.py et carnet_direct.py, dans l'ordre d'affichage."""
    options = {"default_date_format": "dd/mm/yyyy", "in_memory": True}
    with xlsxwriter.Workbook(fichier, options) as classeur:
        # Date fixe : deux générations identiques donnent le même fichier.
        classeur.set_properties({"title": "Carnet du bot", "created": datetime(2026, 1, 1)})
        base = POLICE
        f = {nom: classeur.add_format(base | regle) for nom, regle in FORMATS.items()}
        f["titre"] = classeur.add_format(base | {"bold": True, "font_size": 14})
        f["gras"] = classeur.add_format(base | {"bold": True})
        f["phrase"] = classeur.add_format(base)
        f["total"] = classeur.add_format(base | FORMATS["signe"] | {"bold": True})
        f["entete"] = classeur.add_format(ENTETE_STYLE | {"align": "left", "indent": 1})
        f["entete_nombre"] = classeur.add_format(ENTETE_STYLE | {"align": "right"})
        f["mot"] = classeur.add_format(base | {"bold": True, "text_wrap": True})
        f["gain"] = classeur.add_format({"font_color": "#0B6B4F", "bg_color": "#E3F4EC"})
        f["perte"] = classeur.add_format({"font_color": "#A63A16", "bg_color": "#FCEAE3"})
        bots = classeur.add_worksheet("Bots")
        _bots(bots, f, direct, _direct(classeur, f, direct))
        _graphique(classeur, f, direct)
        plages = _trades(classeur, f, cas)
        _resume(classeur, f, cas, plages)
        _lisez_moi(classeur, f)


def _couleurs(feuille, f: dict, *zone: int) -> None:
    for critere, style in ((">", "gain"), ("<", "perte")):
        feuille.conditional_format(
            *zone, {"type": "cell", "criteria": critere, "value": 0, "format": f[style]}
        )


def nom_bot(bot: dict) -> str:
    return f"{bot['cle']} {bot['nom']}"


def _etat(direct: dict) -> str:
    """Quand ces chiffres ont été lus, et avec quels cours."""

    def heure(iso: str) -> str:
        return datetime.fromisoformat(iso).astimezone().strftime("%d/%m/%Y à %H:%M")

    cours = "aucun cours"
    if direct["date_cours"]:
        cours = f"cours du {heure(direct['date_cours'])}"
        if not direct["cours_frais"]:
            cours += " (anciens : le réseau ou Binance n'a pas répondu)"
    return f"Mise à jour : {heure(direct['maj'])}, {cours}."


def _direct(classeur, f: dict, direct: dict) -> dict[str, str]:
    """Une ligne par trade des trois bots : positions ouvertes, puis trades fermés. Rend les plages."""
    feuille = classeur.add_worksheet("En direct")
    lignes = [
        p | {"bot": nom_bot(b), "etat": "Ouvert", "date_sortie": None, "prix_sortie": p["prix"],
             "raison_sortie": "Pas encore vendu"}
        for b in direct["bots"] for p in b["positions"]
    ] + sorted(
        (t | {"bot": nom_bot(b), "etat": "Fermé"} for b in direct["bots"] for t in b["trades"]),
        key=lambda t: t["date_sortie"], reverse=True,
    )  # fmt: skip
    premiere = ENTETE_DIRECT + 1
    derniere = premiere + max(len(lignes), 1) - 1
    plages = {}
    for j, (cle, titre, largeur, format_) in enumerate(COLONNES_DIRECT):
        lettre = xlsxwriter.utility.xl_col_to_name(j)
        plages[cle] = f"'En direct'!${lettre}${premiere + 1}:${lettre}${derniere + 1}"
        feuille.set_column(j, j, largeur)
        nombre = format_ not in ("texte", "date")
        feuille.write(ENTETE_DIRECT, j, titre, f["entete_nombre" if nombre else "entete"])
        for i, ligne in enumerate(lignes, premiere):
            valeur = ligne[cle]
            if valeur is None:
                feuille.write_blank(i, j, None, f[format_])
            elif format_ == "date":
                feuille.write_datetime(i, j, valeur.to_pydatetime(), f[format_])
            else:
                feuille.write(i, j, valeur, f[format_])
    feuille.write(0, 0, "Simulations en direct, argent fictif : une ligne par trade", f["titre"])
    feuille.write(1, 0, _etat(direct), f["phrase"])
    if not lignes:
        feuille.write(premiere, 0, "Aucun trade pour l'instant.", f["phrase"])
    cles = [c[0] for c in COLONNES_DIRECT]
    _couleurs(feuille, f, premiere, cles.index("gain"), derniere, cles.index("gain_pct"))
    feuille.autofilter(ENTETE_DIRECT, 0, derniere, len(COLONNES_DIRECT) - 1)
    feuille.freeze_panes(premiere, 2)
    feuille.set_landscape()
    feuille.fit_to_pages(1, 0)
    feuille.repeat_rows(ENTETE_DIRECT)
    return plages


def _bots(feuille, f: dict, direct: dict, p: dict[str, str]) -> None:
    """Le classement. Les totaux sont des formules sur la feuille En direct."""
    feuille.write(0, 0, "Les trois bots en direct, argent fictif", f["titre"])
    feuille.write(1, 0, f"{direct['classement']['phrase']} {_etat(direct)}", f["phrase"])
    titres = [
        ("Bot", 24), ("État", 18), ("Départ", 13), ("Capital de départ (USDT)", 15),
        ("Gain des trades fermés (USDT)", 16), ("Gain des positions ouvertes (USDT)", 18),
        ("Valeur du portefeuille (USDT)", 16), ("Gain ou perte (%)", 12), ("Rang", 8),
        ("Trades fermés", 10), ("Positions ouvertes", 11), ("Frais (USDT)", 11),
        ("Acheter et garder depuis le même départ *", 20),
    ]  # fmt: skip
    for j, (titre, largeur) in enumerate(titres):
        feuille.set_column(j, j, largeur)
        feuille.write(ENTETE_DIRECT, j, titre, f["entete" if j < 3 else "entete_nombre"])
    premiere = ENTETE_DIRECT + 1
    derniere = premiere + len(direct["bots"]) - 1
    valeurs = f"$G${premiere + 1}:$G${derniere + 1}"
    for i, b in enumerate(direct["bots"], premiere):
        n = i + 1
        feuille.write(i, 0, nom_bot(b), f["texte"])
        if b["illisible"] or not b["lance"]:
            feuille.write(
                i, 1, "Base illisible" if b["illisible"] else "Pas encore lancé", f["texte"]
            )
            continue
        marche = {True: "En marche", False: "Arrêté", None: "État inconnu"}[b["marche"]]
        feuille.write(i, 1, marche, f["texte"])
        feuille.write_datetime(
            i, 2, datetime.fromisoformat(b["depart"]).replace(tzinfo=None), f["date"]
        )
        feuille.write(i, 3, direct["capital"], f["montant"])
        filtre = f"{p['bot']},$A{n},{p['etat']}"
        frais = round(sum(t["frais"] for t in b["trades"] + b["positions"]), 2)
        connu = b["valeur"] is not None
        cellules = [  # colonne, formule, résultat déjà calculé, format
            (4, f'=SUMIFS({p["gain"]},{filtre},"Fermé")', b["realise"], "signe"),
            (5, f'=SUMIFS({p["gain"]},{filtre},"Ouvert")', b["latent"], "signe"),
            (6, f"=D{n}+E{n}+F{n}", b["valeur"], "montant"),
            (7, f"=G{n}/D{n}-1", b["gain_pct"], "pourcent"),
            (8, f"=RANK(G{n},{valeurs})", b["rang"], "entier"),
            (9, f'=COUNTIFS({filtre},"Fermé")', len(b["trades"]), "entier"),
            (10, f'=COUNTIFS({filtre},"Ouvert")', len(b["positions"]), "entier"),
            (11, f"=SUMIFS({p['frais']},{p['bot']},$A{n})", frais, "montant"),
        ]
        for j, formule, resultat, style in cellules:
            if j in (5, 6, 7, 8) and not connu:
                feuille.write(i, j, "Inconnu", f["phrase"])
            else:
                feuille.write_formula(i, j, formule, f[style], resultat)
        if b["garder_pct"] is not None:
            feuille.write(i, 12, b["garder_pct"], f["pourcent"])
    _couleurs(feuille, f, premiere, 4, derniere, 5)
    _couleurs(feuille, f, premiere, 7, derniere, 7)
    notes = [
        *direct["alertes"],
        *direct["classement"]["notes"],
        "* Moitié BTC, moitié ETH, mêmes frais. Calculé par le script avec les cours de chaque jour.",
        "Les autres totaux viennent de la feuille En direct.",
    ]
    for i, note in enumerate(notes, derniere + 2):
        feuille.write(i, 0, note, f["phrase"])
    feuille.freeze_panes(premiere, 1)
    feuille.set_landscape()
    feuille.fit_to_pages(1, 0)


def _graphique(classeur, f: dict, direct: dict) -> None:
    """Les bougies et les figures récentes, celles du moteur, comme sur les deux pages."""
    feuille = classeur.add_worksheet("Graphique")
    feuille.write(0, 0, "Ce que le moteur a vu sur les graphiques", f["titre"])
    feuille.write(
        1, 0,
        f"Bougies des {direct['jours_bougies']} derniers jours, figures des "
        f"{direct['jours_figures']} derniers jours. Rien ici n'est prouvé.",
        f["phrase"],
    )  # fmt: skip
    titres = [("Crypto", 9), ("Date", 12), ("Forme", 10), ("Nom", 40), ("Sens", 10), ("Ce que c'est", 95)]  # fmt: skip
    for j, (titre, largeur) in enumerate(titres):
        feuille.set_column(j, j, largeur)
        feuille.write(ENTETE_DIRECT, j, titre, f["entete"])
    lignes = [
        (m["crypto"], s["date"], forme, s["nom"], s["sens"].capitalize(), s["texte"])
        for m in direct["marches"]
        for forme, cle in (("Bougie", "bougies"), ("Figure", "figures"))
        for s in m[cle]
    ]
    for i, ligne in enumerate(lignes, ENTETE_DIRECT + 1):
        for j, valeur in enumerate(ligne):
            if j == 1:
                feuille.write_datetime(i, j, valeur.to_pydatetime(), f["date"])
            else:
                feuille.write(i, j, valeur, f["texte"])
    if not lignes:
        lu = any(m["analyse_du"] for m in direct["marches"])
        vide = "Aucune forme confirmée." if lu else "La lecture du graphique manque."
        feuille.write(ENTETE_DIRECT + 1, 0, vide, f["phrase"])
    feuille.freeze_panes(ENTETE_DIRECT + 1, 0)
    feuille.set_landscape()
    feuille.fit_to_pages(1, 0)


def _trades(classeur, f: dict, cas: list[dict]) -> dict[str, str]:
    """Écrit la feuille Trades. Rend l'adresse absolue de chaque colonne pour les formules."""
    feuille = classeur.add_worksheet("Trades")
    lignes = [t | {"version": c["version"], "nom_periode": c["nom_periode"]}
              for c in cas for t in c["trades"]]  # fmt: skip
    derniere = PREMIERE + len(lignes) - 1
    plages = {}
    for j, (cle, titre, largeur, format_) in enumerate(COLONNES):
        lettre = xlsxwriter.utility.xl_col_to_name(j)
        plages[cle] = f"Trades!${lettre}${PREMIERE + 1}:${lettre}${derniere + 1}"
        feuille.set_column(j, j, largeur)
        nombre = format_ not in ("texte", "date")
        feuille.write(ENTETE, j, titre, f["entete_nombre" if nombre else "entete"])
        for i, ligne in enumerate(lignes, PREMIERE):
            if format_ == "date":
                feuille.write_datetime(i, j, ligne[cle].to_pydatetime(), f[format_])
            else:
                feuille.write(i, j, ligne[cle], f[format_])

    feuille.write(0, 0, "Test sur le passé, argent fictif. Montants en USDT.", f["gras"])
    feuille.write(
        1, 0, "Total des lignes affichées (choisir une version et une période)", f["gras"]
    )
    cles = [c[0] for c in COLONNES]
    for cle, style in (("frais", "montant"), ("gain", "total")):
        total = sum(ligne[cle] for ligne in lignes)
        adresse = plages[cle].removeprefix("Trades!")
        feuille.write_formula(1, cles.index(cle), f"=SUBTOTAL(109,{adresse})", f[style], total)
    _couleurs(feuille, f, PREMIERE, cles.index("gain"), derniere, cles.index("gain_pct"))
    feuille.autofilter(ENTETE, 0, derniere, len(COLONNES) - 1)
    feuille.freeze_panes(PREMIERE, 4)
    feuille.set_landscape()
    feuille.fit_to_pages(1, 0)
    feuille.repeat_rows(ENTETE)
    return plages


def _resume(classeur, f: dict, cas: list[dict], p: dict[str, str]) -> None:
    feuille = classeur.add_worksheet("Résumé")
    feuille.write(0, 0, "Résumé par version et par période", f["titre"])
    feuille.write(1, 0, "Capital de départ (USDT)", f["gras"])
    feuille.write(1, 3, CAPITAL, f["montant"])
    titres = [
        "Version", "Nom", "Période", "Trades", "Gagnants", "Perdants", "Part de gagnants",
        "Frais (USDT)", "Gain ou perte (USDT)", "Gain ou perte (%)", "Valeur finale (USDT)",
        "Plus gros gain (USDT)", "Plus grosse perte (USDT)", "Pire baisse *",
        "Acheter et garder : gain (USDT) *", "Acheter et garder : pire baisse *",
        "Écart avec acheter et garder (USDT)",
    ]  # fmt: skip
    for j, titre in enumerate(titres):
        feuille.write(3, j, titre, f["entete" if j < 3 else "entete_nombre"])
    for i, c in enumerate(cas, 4):
        n = i + 1
        filtre = f"{p['version']},$A{n},{p['nom_periode']},$C{n}"
        gains = [t["gain"] for t in c["trades"]]
        gagnants, perdants = sum(g > 0 for g in gains), sum(g < 0 for g in gains)
        gain = c["gain"]
        cellules = [  # valeur ou (formule, résultat déjà calculé), format
            (c["version"], "texte"),
            (VERSIONS[c["version"]][0], "texte"),
            (c["nom_periode"], "texte"),
            ((f"=COUNTIFS({filtre})", len(gains)), "entier"),
            ((f'=COUNTIFS({filtre},{p["gain"]},">0")', gagnants), "entier"),
            ((f'=COUNTIFS({filtre},{p["gain"]},"<0")', perdants), "entier"),
            ((f"=IF(D{n}=0,0,E{n}/D{n})", gagnants / len(gains) if gains else 0), "part"),
            ((f"=SUMIFS({p['frais']},{filtre})", c["frais"]), "montant"),
            ((f"=SUMIFS({p['gain']},{filtre})", gain), "signe"),
            ((f"=I{n}/$D$2", gain / CAPITAL), "pourcent"),
            ((f"=$D$2+I{n}", CAPITAL + gain), "montant"),
            ((f"=_xlfn.MAXIFS({p['gain']},{filtre})", max(gains, default=0)), "signe"),
            ((f"=_xlfn.MINIFS({p['gain']},{filtre})", min(gains, default=0)), "signe"),
            (-c["baisse"], "pourcent"),
            (c["reference_gain"], "signe"),
            (-c["reference_baisse"], "pourcent"),
            ((f"=I{n}-O{n}", gain - c["reference_gain"]), "signe"),
        ]
        for j, (contenu, style) in enumerate(cellules):
            if isinstance(contenu, tuple):
                feuille.write_formula(i, j, contenu[0], f[style], contenu[1])
            else:
                feuille.write(i, j, contenu, f[style])
    fin = 3 + len(cas)
    _couleurs(feuille, f, 4, 8, fin, 9)
    _couleurs(feuille, f, 4, 16, fin, 16)
    feuille.write(
        fin + 2, 0,
        "* Calculé par le script avec les cours de chaque jour, pas par une formule. "
        "Les autres chiffres viennent de la feuille Trades.",
        classeur.add_format({"font_name": "Arial", "font_size": 10, "italic": True}),
    )  # fmt: skip
    feuille.set_column(0, 0, 9)
    feuille.set_column(1, 1, 20)
    feuille.set_column(2, 6, 10)
    feuille.set_column(7, 16, 15)
    feuille.freeze_panes(4, 3)
    feuille.set_landscape()
    feuille.fit_to_pages(1, 0)


def _lisez_moi(classeur, f: dict) -> None:
    feuille = classeur.add_worksheet("Lisez-moi")
    feuille.set_column(0, 0, 32)
    feuille.set_column(1, 1, 95)
    feuille.set_landscape()
    feuille.fit_to_pages(1, 0)
    feuille.write(0, 0, "Lisez-moi", f["titre"])
    blocs = [
        ("À savoir d'abord", {
            "Argent fictif": "Les feuilles Bots et En direct montrent les simulations qui "
            "tournent maintenant. Les feuilles Trades et Résumé montrent des tests sur le passé. Aucun argent réel n'a été "
            "placé. Un gain passé ne garantit aucun gain futur.",
            "Peu de trades": "Chaque test compte 28 à 49 trades. C'est trop peu pour prouver "
            "qu'une version est meilleure qu'une autre.",
        }),
        ("Comment lire", {
            "Feuille Bots": "Le classement des trois bots. Chacun a son propre argent fictif.",
            "Feuille En direct": "Une ligne par trade, positions ouvertes d'abord. La colonne Bot "
            "dit qui l'a passé. Si le bot a acheté ou vendu en plusieurs fois, la mise est la "
            "somme des achats et les prix sont des moyennes. Pour une position ouverte, le gain "
            "ou la perte est celui d'une vente au dernier cours, frais compris, avec les ventes "
            "partielles déjà faites. Il change à chaque mise à jour.",
            "Feuille Graphique": "Les bougies et les figures que le moteur a vues. Trader graphique "
            "s'en sert dans son score.",
            "Bougies et figures des tests C et D": "Ces deux tests lisent un détecteur plus "
            "simple, gardé tel quel. Il ne voit pas toujours les mêmes formes que le moteur.",
            "Feuille Trades": "Tests sur le passé. Une ligne par trade. Choisir d'abord une Version et une Période "
            "avec les filtres : chaque couple est un test séparé, avec son propre capital.",
            "Feuille Résumé": "Les totaux par test. Les formules lisent la feuille Trades.",
            "Couleurs": "Vert avec + : gain. Orange avec - : perte.",
            "Ce qui s'est passé": "Phrase écrite à partir des prix, des dates et des frais "
            "seulement. Elle ne dit pas pourquoi le marché a bougé.",
        }),
        ("Les trois bots en direct", {f"{c} : {nom}": regle for c, (nom, regle) in BOTS.items()}),
        ("Les versions testées sur le passé", {f"{v} : {nom}": texte for v, (nom, texte) in VERSIONS.items()}),
        ("Les mots", LEXIQUE),
    ]  # fmt: skip
    ligne = 2
    for titre, contenu in blocs:
        feuille.merge_range(ligne, 0, ligne, 1, titre, f["entete"])
        for mot, sens in contenu.items():
            ligne += 1
            feuille.write(ligne, 0, mot, f["mot"])
            feuille.write(ligne, 1, sens, f["texte"])
        ligne += 2
