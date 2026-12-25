"""Le petit serveur de la page « À toi d'abord ». Il n'écoute que ce Mac : 127.0.0.1.

Aucune clé, aucun ordre. Il lit des cours publics et n'écrit que data/essais.db.
"""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import interface

from .carnet import Carnet
from .cours import PasDeReseau
from .parcours import Parcours, Refus

RACINE = Path(__file__).resolve().parent.parent
PORT = 5650
CORPS_MAX = 64 * 1024
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
REGLES_PAGE = (
    "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


class Serveur(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, parcours: Parcours, port: int = PORT, site: Path = RACINE / "site"):
        super().__init__(("127.0.0.1", port), Demande)
        self.parcours, self.site = parcours, site
        self.page = interface.page_essais().encode()
        # Un site piégé peut faire pointer son nom vers 127.0.0.1 : seul notre nom est accepté.
        self.hotes = {f"{nom}:{self.server_port}" for nom in ("127.0.0.1", "localhost")}


class Demande(BaseHTTPRequestHandler):
    server: Serveur
    timeout = 30

    def do_GET(self):
        self._servir(self._get)

    def do_POST(self):
        self._servir(self._post)

    def _servir(self, action) -> None:
        try:
            if self.headers.get("Host", "") not in self.server.hotes:
                raise Refus(403, "Adresse refusée.")
            action(urlsplit(self.path))
        except Refus as refus:
            self._json({"erreur": str(refus)}, refus.code)
        except PasDeReseau as panne:
            self._json({"erreur": str(panne)}, 502)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception as erreur:  # noqa: BLE001 : la page reçoit toujours une phrase
            # Le type seul : un message complet pourrait contenir la date d'un moment surprise.
            print(f"Erreur interne : {type(erreur).__name__}", flush=True)
            self._json({"erreur": "Erreur du serveur. Réessaie."}, 500)

    def _get(self, url) -> None:
        parcours = self.server.parcours
        if url.path == "/":
            self._envoyer(self.server.page, TYPES[".html"], regles=REGLES_PAGE)
        elif url.path == "/api/cours":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._json(parcours.direct(q.get("paire", ""), q.get("unite", "")))
        elif url.path == "/api/carnet":
            self._json(parcours.cahier())
        elif url.path.startswith("/api/essais/") and url.path.count("/") == 3:
            self._json(parcours.reprendre(url.path.rsplit("/", 1)[1]))
        else:
            self._fichier(url.path.removeprefix("/"))

    def _post(self, url) -> None:
        origine = self.headers.get("Origin")
        if origine is not None and origine not in {f"http://{h}" for h in self.server.hotes}:
            raise Refus(403, "Cette page ne peut pas écrire ici.")
        corps, parcours = self._corps(), self.server.parcours
        morceaux = url.path.split("/")
        if url.path == "/api/essais":
            choix = [str(corps.get(k, "")) for k in ("mode", "paire", "unite")]
            return self._json(parcours.ouvrir(*choix), 201)
        if len(morceaux) == 5 and url.path.startswith("/api/essais/"):
            cle, suite = morceaux[3:]
            if suite == "reponse":
                return self._json(parcours.repondre(cle, corps))
            if suite == "analyse":
                return self._json(parcours.analyser(cle))
            if suite == "suite":
                return self._json(parcours.suite(cle))
        raise Refus(404, "Rien à cette adresse.")

    def _corps(self) -> dict:
        if self.headers.get_content_type() != "application/json":
            raise Refus(415, "Demande illisible.")
        try:
            taille = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise Refus(411, "Demande sans taille.") from None
        if not 0 <= taille <= CORPS_MAX:
            self.close_connection = True
            raise Refus(413, "Demande trop longue.")
        try:
            corps = json.loads(self.rfile.read(taille) or b"{}")
        except (ValueError, RecursionError):
            raise Refus(400, "Demande illisible.") from None
        if not isinstance(corps, dict):
            raise Refus(400, "Demande illisible.")
        return corps

    def _fichier(self, nom: str) -> None:
        """Les pages déjà écrites du carnet, pour passer de l'une à l'autre. Rien d'autre."""
        site = self.server.site
        permis = {p.name for p in site.iterdir()} if site.is_dir() else set()
        if nom not in permis or Path(nom).suffix not in TYPES:
            raise Refus(404, "Rien à cette adresse.")
        self._envoyer((site / nom).read_bytes(), TYPES[Path(nom).suffix])

    def _json(self, valeur, code: int = 200) -> None:
        corps = json.dumps(valeur, ensure_ascii=False, allow_nan=False).encode()
        self._envoyer(corps, "application/json; charset=utf-8", code)

    def _envoyer(self, corps: bytes, genre: str, code: int = 200, regles: str = "") -> None:
        self.send_response(code)
        self.send_header("Content-Type", genre)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if regles:
            self.send_header("Content-Security-Policy", regles)
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *_) -> None:
        """Pas de journal des demandes."""


def _avis(fichier: Path):
    if not fichier.exists():
        print(f"Sans {fichier.name} : la page tourne, sans les preuves de l'étude.", flush=True)
        return None
    import joblib

    from etude.avis import Avis

    return Avis(joblib.load(fichier))


def lancer(arguments: list[str] | None = None) -> None:
    lecteur = argparse.ArgumentParser(description="La page « À toi d'abord », sur ce Mac.")
    lecteur.add_argument("--port", type=int, default=PORT)
    lecteur.add_argument("--base", type=Path, default=RACINE / "data" / "essais.db")
    lecteur.add_argument("--avis", type=Path, default=RACINE / "etude" / "sorties" / "avis.joblib")
    choix = lecteur.parse_args(arguments)
    serveur = Serveur(Parcours(Carnet(choix.base), _avis(choix.avis)), choix.port)
    print(f"À toi d'abord : http://127.0.0.1:{choix.port}/", flush=True)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        serveur.server_close()
