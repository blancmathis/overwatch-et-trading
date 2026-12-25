"""Lance la page « À toi d'abord » sur http://127.0.0.1:5650/.

Usage : .venv/bin/python scripts/a_toi.py [--port 5650] [--base data/essais.db] [--avis FICHIER]
"""

import sys

from backtests import RACINE

sys.path.append(str(RACINE))
from essais.serveur import lancer

if __name__ == "__main__":
    lancer()
