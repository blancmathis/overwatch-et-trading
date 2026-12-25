"""Les essais gardés dans data/essais.db. Chaque étape s'écrit une seule fois, dans l'ordre."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS essais (
    id TEXT PRIMARY KEY,
    cree_le INTEGER NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('direct', 'surprise')),
    paire TEXT NOT NULL,
    unite TEXT NOT NULL,
    instant INTEGER NOT NULL,  -- ouverture de la dernière bougie finie, en ms
    en_cours TEXT,             -- la bougie en cours au moment du stop (direct)
    reponse TEXT,
    lecture TEXT,              -- avis, action, prix et ATR du bot, écrits quand l'analyse part
    suite_vue INTEGER,
    resultat TEXT
)"""
JSON = ("en_cours", "reponse", "lecture", "resultat")


class Carnet:
    def __init__(self, fichier: Path):
        self.fichier = Path(fichier)
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._ouvrir()) as base, base:
            base.execute(SCHEMA)

    def _ouvrir(self):
        base = sqlite3.connect(self.fichier, timeout=10)
        base.row_factory = sqlite3.Row
        return base

    def _ecrire(self, ordre: str, valeurs: tuple) -> bool:
        with closing(self._ouvrir()) as base, base:
            return base.execute(ordre, valeurs).rowcount == 1

    def creer(self, cle, heure, mode, paire, unite, instant, en_cours) -> None:
        self._ecrire(
            "INSERT INTO essais (id, cree_le, mode, paire, unite, instant, en_cours)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (cle, heure, mode, paire, unite, instant, json.dumps(en_cours)),
        )

    def figer(self, cle: str, reponse: dict) -> bool:
        """Faux si une réponse était déjà là : elle ne change plus."""
        return self._ecrire(
            "UPDATE essais SET reponse = ? WHERE id = ? AND reponse IS NULL",
            (json.dumps(reponse, ensure_ascii=False), cle),
        )

    def garder_lecture(self, cle: str, lecture: dict) -> bool:
        return self._ecrire(
            "UPDATE essais SET lecture = ? WHERE id = ? AND reponse IS NOT NULL AND lecture IS NULL",
            (json.dumps(lecture), cle),
        )

    def marquer_vue(self, cle: str, heure: int) -> bool:
        return self._ecrire(
            "UPDATE essais SET suite_vue = ? WHERE id = ? AND lecture IS NOT NULL AND suite_vue IS NULL",
            (heure, cle),
        )

    def garder_resultat(self, cle: str, resultat: dict) -> bool:
        return self._ecrire(
            "UPDATE essais SET resultat = ? WHERE id = ? AND lecture IS NOT NULL AND resultat IS NULL",
            (json.dumps(resultat), cle),
        )

    def un(self, cle: str) -> dict | None:
        lignes = self._lire("SELECT * FROM essais WHERE id = ?", (cle,))
        return lignes[0] if lignes else None

    def tous(self) -> list[dict]:
        return self._lire("SELECT * FROM essais ORDER BY cree_le DESC, rowid DESC", ())

    def _lire(self, demande: str, valeurs: tuple) -> list[dict]:
        with closing(self._ouvrir()) as base:
            lignes = [dict(x) for x in base.execute(demande, valeurs)]
        for ligne in lignes:
            ligne |= {k: json.loads(ligne[k]) if ligne[k] else None for k in JSON}
        return lignes
