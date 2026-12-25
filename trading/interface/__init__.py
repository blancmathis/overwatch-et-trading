"""La page « Dans la tête du bot » : le bot lit un graphique et montre son raisonnement.

page(films) rend une page HTML autonome. Le format des films est décrit dans analyse/SCHEMA.md.
"""

import base64
import gzip
import json
import re
from pathlib import Path

from analyse.base import REGISTRE

ICI = Path(__file__).parent
# Ni `issue` ni `fin` : ils viennent parfois du futur, et la page ne doit pas pouvoir les lire.
CHAMPS = (
    "id", "type", "famille", "nom", "sens", "force", "debut", "vu_le", "etapes", "dessin",
    "constat", "declencheur", "invalidation", "objectif",
)  # fmt: skip
COURBES = (
    "moyenne_20", "moyenne_50", "moyenne_200", "bollinger_haut", "bollinger_bas", "supertrend",
    "ichimoku_rapide", "ichimoku_lente", "ichimoku_nuage_a", "ichimoku_nuage_b",
    "prix_plus_echange", "rsi", "macd", "macd_signal", "stochastique_k", "stochastique_d", "adx",
    "obv", "ratio_btc", "atr",
)  # fmt: skip


def alleger(film: dict) -> dict:
    """Le film sans ce que la page n'utilise pas. `pour` et `contre` répètent le sens des indices."""
    return {
        **film,
        "courbes": {k: v for k, v in (film.get("courbes") or {}).items() if k in COURBES},
        "observations": [
            {k: o.get(k) for k in CHAMPS} for o in film.get("observations") or [] if o
        ],
        "jours": [
            {k: v for k, v in j.items() if k not in ("pour", "contre")}
            for j in film.get("jours") or []
            if j
        ],
    }


def _json(valeur) -> str:
    contenu = json.dumps(valeur, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return contenu.replace("'", "’")


def _assembler(nom: str) -> str:
    """La page avec ses styles et ses scripts à l'intérieur : un seul fichier à servir."""
    html = (ICI / nom).read_text(encoding="utf-8")
    for morceau in re.findall(r"/\*__(\w+\.\w+)__\*/", html):
        html = html.replace(f"/*__{morceau}__*/", (ICI / morceau).read_text(encoding="utf-8"))
    return html


def page_essais() -> str:
    """La page « À toi d'abord ». Elle ne contient aucun cours : tout vient de essais/serveur.py."""
    return _assembler("essais.html").replace("[/*__TYPES__*/]", "[]")


def page(films: list[dict]) -> str:
    """Tous les films dans une seule page, sans aucun appel réseau."""
    types = [[t.type, t.famille, t.nom, t.sens, t.explication] for t in REGISTRE.values()]
    html = _assembler("page.html").replace("[/*__TYPES__*/]", _json(types))
    # Compressé : deux films de trois ans font environ 20 Mo de JSON.
    contenu = gzip.compress(_json([alleger(f) for f in films]).encode(), mtime=0)
    return html.replace("__FILMS__", base64.b64encode(contenu).decode())
