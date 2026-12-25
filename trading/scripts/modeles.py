"""Met à jour les modèles de prévision, une fois par trimestre.

Usage : .venv/bin/python scripts/modeles.py [--voir]
Avance FIN_DONNEES au dernier mois complet dans etude/reglages.py, télécharge les nouvelles bougies
et refait l'étude, donc etude/sorties/avis.joblib. La page suivante s'en sert toute seule. En cas
d'échec, la date d'avant revient et l'ancien modèle reste. Aucun bot ne lit ces modèles.
--voir : dit ce qui serait fait, sans rien faire.
"""

import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
REGLAGES = RACINE / "etude" / "reglages.py"
LIGNE = re.compile(r'^FIN_DONNEES = "(\d{4}-\d\d)"$', re.MULTILINE)
COMMANDE = [sys.executable, "-m", "etude.tout", "--telecharger"]


def dernier_mois(maintenant: datetime) -> str:
    """Le dernier mois complet. Binance publie son archive au début du mois suivant."""
    return str(pd.Period(maintenant.strftime("%Y-%m"), "M") - 1)


def main(voir: bool = False, maintenant: datetime | None = None) -> int:
    avant = REGLAGES.read_text(encoding="utf-8")
    ancien, nouveau = LIGNE.search(avant)[1], dernier_mois(maintenant or datetime.now(UTC))
    if nouveau <= ancien:
        print(f"Rien à faire : les modèles ont déjà appris jusqu'à {ancien}.")
        return 0
    print(f"FIN_DONNEES : {ancien} -> {nouveau}, puis {' '.join(COMMANDE[1:])}")
    if voir:
        return 0
    REGLAGES.write_text(LIGNE.sub(f'FIN_DONNEES = "{nouveau}"', avant), encoding="utf-8")
    code = 1
    try:
        code = subprocess.run(COMMANDE, cwd=RACINE, check=False).returncode
    finally:
        if code:
            REGLAGES.write_text(avant, encoding="utf-8")
            print("Échec : l'ancienne date et l'ancien modèle restent.", file=sys.stderr)
    if not code:
        print("Modèles à jour. Relire etude/resultats.json, puis enregistrer etude/ dans Git.")
    return code


if __name__ == "__main__":
    if set(sys.argv[1:]) - {"--voir"}:
        sys.exit(__doc__)
    sys.exit(main("--voir" in sys.argv))
