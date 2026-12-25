"""La mise à jour horaire : les films, puis le carnet.

Lancé par launchd avec le Python du projet : macOS refuse à /bin/sh l'accès au dossier Documents.
Si les films échouent, le carnet s'écrit quand même avec les derniers gardés.
"""

import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def lancer(script: str) -> int:
    commande = [sys.executable, f"scripts/{script}"]
    try:
        return subprocess.run(commande, cwd=RACINE, check=False, timeout=900).returncode
    except subprocess.TimeoutExpired:
        print(f"{script} : trop long, arrêté.", file=sys.stderr)
        return 1


def main() -> int:
    codes = [lancer("films.py"), lancer("carnet.py")]
    return max(map(abs, codes))


if __name__ == "__main__":
    sys.exit(main())
