"""scripts/simulation.sh à blanc : faux launchctl, faux dossier personnel. Rien n'est installé."""

import hashlib
import os
import plistlib
import shutil
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).parents[1]
BOT, SITE = "local.bot-trading.simulation", "local.bot-trading.carnet"
BOTS = {"A": BOT, "E": f"{BOT}-E", "F": f"{BOT}-F"}
# Empreinte de l'agent de A installé le 2026-12-25, chemins remplacés.
EMPREINTE_A = "4aa71197daeebaa10bc4ec6859d4fa36318542464627e932b761a43d8f0445ab"
FAUX = """#!/bin/bash
echo "$*" >> "$FAUX/appels"
case "$1" in
print) [ -f "$FAUX/${2##*/}" ] && printf '\\tstate = running\\n' ;;
bootstrap) touch "$FAUX/$(basename "$3" .plist)" ;;
bootout) rm "$FAUX/${2##*/}" 2>/dev/null ;;
esac
"""


@pytest.fixture
def blanc(tmp_path):
    """Copie du projet dont launchctl et sleep sont remplacés. Rend une fonction qui lance."""
    projet, faux, maison = (tmp_path / n for n in ("projet", "faux", "maison"))
    for dossier in (projet / "scripts", projet / "user_data", faux, maison):
        dossier.mkdir(parents=True)
    shutil.copy(RACINE / "scripts/simulation.sh", projet / "scripts")
    for nom in ("config.json", "config_poches.json"):
        shutil.copy(RACINE / "user_data" / nom, projet / "user_data")
    (projet / ".venv").symlink_to(RACINE / ".venv")
    for nom, texte in (("launchctl", FAUX), ("sleep", "#!/bin/bash\n")):
        (faux / nom).write_text(texte)
        (faux / nom).chmod(0o755)
    env = {"HOME": str(maison), "FAUX": str(faux), "PATH": f"{faux}:{os.environ['PATH']}"}

    def lancer(*action):
        (faux / "appels").write_text("")
        r = subprocess.run(
            ["/bin/bash", projet / "scripts/simulation.sh", *action],
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        return r, (faux / "appels").read_text().splitlines()

    lancer.projet, lancer.maison = projet, maison
    lancer.agents = maison / "Library/LaunchAgents"
    return lancer


def test_start_installe_les_quatre_agents(blanc):
    r, appels = blanc("start")
    assert r.returncode == 0, r.stderr
    assert [a.split("/")[-1] for a in appels if a.startswith("bootstrap")] == [
        *(f"{nom}.plist" for nom in BOTS.values()),
        f"{SITE}.plist",
    ]
    site = plistlib.loads((blanc.agents / f"{SITE}.plist").read_bytes())
    assert site["StartInterval"] == 3600
    assert site["RunAtLoad"] is True
    assert "KeepAlive" not in site
    assert site["WorkingDirectory"] == str(blanc.projet)
    assert site["ProgramArguments"] == [f"{blanc.projet}/.venv/bin/python", "scripts/site.py"]
    strategies = {"A": "TendanceA", "E": "PrudentE", "F": "TraderF"}
    for lettre, nom in BOTS.items():
        commande = plistlib.loads((blanc.agents / f"{nom}.plist").read_bytes())["ProgramArguments"]
        assert commande[1:3] == ["trade", "--dry-run"]
        options = list(zip(commande[3::2], commande[4::2], strict=True))
        configs = [v for k, v in options if k == "--config"]
        assert configs == ["user_data/config.json"] + (
            [] if lettre == "A" else ["user_data/config_poches.json"]
        )
        autres = {k: v for k, v in options if k != "--config"}
        assert autres == {
            "--userdir": "user_data",
            "--strategy": strategies[lettre],
            "--db-url": f"sqlite:///{blanc.projet}/data/simulation_{lettre}.db",
            "--logfile": f"{blanc.projet}/logs/simulation_{lettre}.log",
        }


def test_l_agent_de_a_ne_change_pas(blanc):
    """Au caractère près : sinon start relancerait la simulation A déjà en marche."""
    blanc("start", "A")
    texte = (blanc.agents / f"{BOT}.plist").read_text()
    texte = texte.replace(str(blanc.projet), "PROJET").replace(str(blanc.maison), "MAISON")
    assert hashlib.sha256(texte.encode()).hexdigest() == EMPREINTE_A


def test_ajouter_e_et_f_laisse_a_en_marche(blanc):
    blanc("start", "A")
    r, appels = blanc("start")
    assert r.returncode == 0, r.stderr
    actions = [a.split("/")[-1].removesuffix(".plist") for a in appels if a[:5] != "print"]
    assert set(actions) == {BOTS["E"], BOTS["F"]}


def test_un_seul_bot_a_la_fois(blanc):
    blanc("start")
    _, appels = blanc("stop", "E")
    assert [a.split("/")[-1] for a in appels] == [BOTS["E"]]
    assert {p.stem for p in blanc.agents.iterdir()} == {BOTS["A"], BOTS["F"], SITE}
    r, appels = blanc("start", "Z")
    assert r.returncode == 1 and appels == []


def test_start_ne_relance_pas_un_bot_en_marche(blanc):
    blanc("start")
    (blanc.agents / f"{SITE}.plist").unlink()
    r, appels = blanc("start")
    assert r.returncode == 0, r.stderr
    actions = [a for a in appels if not a.startswith("print")]
    assert actions
    assert all(SITE in a for a in actions)


def test_stop_retire_tous_les_agents(blanc):
    blanc("start")
    r, appels = blanc("stop")
    assert r.returncode == 0, r.stderr
    assert list(blanc.agents.iterdir()) == []
    assert [a.split("/")[-1] for a in appels if a.startswith("bootout")] == [
        SITE,
        *BOTS.values(),
    ]
    assert blanc("stop")[0].returncode == 0


def test_start_refuse_l_argent_reel(blanc):
    config = blanc.projet / "user_data/config.json"
    texte = config.read_text()
    assert '"dry_run": true' in texte
    config.write_text(texte.replace('"dry_run": true', '"dry_run": false'))
    r, appels = blanc("start")
    assert r.returncode != 0
    assert appels == []


def test_start_refuse_une_cle_dans_la_configuration_des_poches(blanc):
    config = blanc.projet / "user_data/config_poches.json"
    config.write_text('{"tradable_balance_ratio": 1, "exchange": {"key": "abc"}}')
    r, appels = blanc("start")
    assert r.returncode != 0 and "Refus" in r.stderr
    assert appels == []


def test_etat_montre_les_bots_et_le_site(blanc):
    assert "Pas installée." in blanc("etat")[0].stdout
    blanc("start")
    assert blanc("etat")[0].stdout.count("state = running") == 4
