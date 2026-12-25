"""Les réglages du protocole, en un seul endroit. Voir PROTOCOLE.md avant de toucher."""

from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
DONNEES = DOSSIER / "donnees"
SORTIES = DOSSIER / "sorties"
IMAGES = DOSSIER / "images"

# Paires
ANNEES = range(2018, 2027)
PAIRES_MIN = 30
IMPOSEES = ("LUNAUSDT", "FTTUSDT")
FIN_DONNEES = "2026-11"

# Bougies : nombre de barres par jour
UNITES = {"1d": 1, "4h": 6}
TROU_MAX_JOURS = 3
CHAUFFE_JOURS = 60

# Mesure
HORIZONS = (5, 10, 20)
HORIZON = 10
PLAFOND = 1.0
REGIMES = ("haussier", "baissier", "stagnant")
APPRENTISSAGE = ("2018-01-01", "2022-08-11")
CONTROLES = (("2022-08-12", "2024-09-30"), ("2024-10-01", "2026-11-30"))
CONTROLE = (CONTROLES[0][0], CONTROLES[1][1])

# Incertitude
BLOC = 40
TIRAGES = 2000
Q_CANDIDAT = 0.10
Q_CONFIRME = 0.05
ECART_MIN = 0.02
N_MIN = (80, 40)  # apprentissage, contrôle
MOIS_MIN = (12, 8)
DECALAGES = 200

# Confluence
PREMIER_TEST = "2020-01-01"
POIDS_NORMALE = 200
DUREE_ACTIVE = 10
VUS_MIN = 30
EMBARGO = 10
PENALITES = (1e2, 1e3, 1e4, 1e5, 1e6)
PLACEBO_REGRESSION = 40
PLACEBO_ARBRES = 10

# Force du mouvement
CIBLE_FORCE = "ecart_type"
BARRES_MIN = 5  # série morte : bougies restantes au minimum
PLANCHER = 1e-3
LAMBDA = 0.94
QUANTILES = (0.10, 0.90)
FENETRE_RANG = 365
RANG_MIN = 100
CALME, AGITE = 0.25, 0.75
PLACEBO_FORCE = 40

# Rejeu du passé
JOURS_JUGES_MIN = 365

GRAINE = 20261225
PROCESSUS = 6
