import base64
import gzip
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).parents[1]
sys.path.insert(0, str(RACINE))

import interface
from interface import exemple

ORDRES = [
    ("attendre", 0), ("acheter", 0.5), ("acheter", 0.5), ("acheter", 0.8), ("garder", 0.8),
    ("alleger", 0.4), ("garder", 0.4), ("vendre", 0), ("vendre", 0), ("attendre", 0),
]  # fmt: skip


@pytest.fixture(scope="module")
def films():
    return exemple.films()


def donnees(html):
    return json.loads(
        gzip.decompress(base64.b64decode(re.search(r'id="donnees">([^<]*)<', html)[1]))
    )


def test_page_autonome(films):
    html = interface.page(films)
    assert "default-src 'none'" in html
    # Un seul lien, local : la page « À toi d'abord ». La page elle-même ne charge rien.
    assert set(re.findall(r"https?://[^\s\"')]+", html)) == {
        "http://www.w3.org/2000/svg",
        "http://127.0.0.1:5650/",
    }
    assert not re.search(r"/\*__|__FILMS__|\bfetch\(|XMLHttpRequest|WebSocket|\bimport\(", html)
    assert [len(f["bougies"]) for f in donnees(html)] == [len(f["bougies"]) for f in films]


def test_page_sans_issue_ni_courbe_inutile(films):
    """`issue` et `fin` viennent parfois du futur : ils ne partent pas dans la page."""
    film = donnees(interface.page(films[:1]))[0]
    assert not {"issue", "fin"} & set(film["observations"][0])
    assert "moyenne_200" in film["courbes"] and "atr_rang" not in film["courbes"]


def test_chaque_situation_a_son_dessin(tmp_path):
    """Les 177 types du moteur ont un mot, une phrase et un dessin ; aucun dessin ne sert à rien."""
    from analyse.base import REGISTRE

    if not shutil.which("node"):
        pytest.skip("node absent")
    script = (
        "const {DESSINS, dessinDe} = require(process.argv[1]), types = JSON.parse(process.argv[2]);"
        "const vus = types.map(t => DESSINS.indexOf(dessinDe(t)));"
        "console.log(JSON.stringify([types.filter((t, i) => vus[i] < 0), DESSINS.flatMap((d, i) => vus.includes(i) ? [] : [String(d.motif)])]))"
    )
    lexique = str(RACINE / "interface/lexique.js")
    r = subprocess.run(
        ["node", "-e", script, lexique, json.dumps(list(REGISTRE))],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert json.loads(r.stdout) == [[], []]
    html = interface.page([])
    assert all(
        json.dumps(t.nom, ensure_ascii=False).replace("'", "’") in html for t in REGISTRE.values()
    )


def test_page_sans_film_et_nombre_impossible(films):
    assert donnees(interface.page([])) == []
    with pytest.raises(ValueError):
        interface.page([{**films[0], "courbes": {"moyenne_200": [float("nan")]}}])


def test_rien_du_futur(films, tmp_path):
    """Contrôle du contrat : au jour t, aucun trait, statut ou ordre postérieur à t."""
    if not shutil.which("node"):
        pytest.skip("node absent : le noyau de la page n'est pas contrôlé")
    jours = [f"2026-01-{j:02}" for j in range(1, 11)]
    trait = lambda forme, texte, points, depuis=1: {
        "forme": forme, "role": None, "depuis": jours[depuis], "texte": texte, "points": [[jours[i], p] for i, p in points],
    }  # fmt: skip
    observation = {
        "id": "connue", "type": "x", "famille": "figure", "sens": 1, "force": 0.5, "debut": jours[1],
        "vu_le": jours[1], "fin": jours[8], "issue": "atteinte",
        "etapes": [{"date": jours[1], "statut": "en_formation"}, {"date": jours[8], "statut": "atteinte"}],
        "dessin": [
            trait("segment", "oblique", [(1, 10), (7, 12)]), trait("segment", "plat", [(1, 10), (7, 10)]),
            trait("segment", "plus tard", [(1, 10), (2, 11)], 6), trait("point", "point", [(6, 10)]),
            trait("etiquette", "mot", [(6, 10)]), trait("demi_droite", "rayon", [(1, 10), (6, 12)]),
            trait("polyligne", "forme", [(1, 10), (6, 12), (7, 9)]), trait("zone", "zone", [(1, 9), (7, 11)]),
        ],
    }  # fmt: skip
    future = {**observation, "id": "future", "vu_le": jours[6]}
    piege = {
        "bougies": [[j, 10, 12, 9, 10 + i, 5] for i, j in enumerate(jours)],
        "observations": [observation, future],
        "jours": [
            {
                "date": j,
                "actives": ["connue", "future"],
                "mouvement": {"horizon_jours": 10, "pct": 8} if i != 3 else None,
                "decisions": {"E": {"action": action, "part_investie": part}},
            }
            for i, (j, (action, part)) in enumerate(zip(jours, ORDRES, strict=True))
        ],
        "preuves_datees": [
            {"arrete": jours[i], "preuves": {"x|tous": {"n": 9, "hausse_pct": 0.5, "verdict": v}}}
            for i, v in ((6, "utile"), (2, "neutre"))
        ],
    }
    coupes = [
        exemple.tronquer(films[0], films[0]["bougies"][i][0])
        for i in range(290, len(films[0]["bougies"]), 73)
    ]
    entree = tmp_path / "films.json"
    entree.write_text(
        json.dumps(
            {"films": [*films, *exemple.cas_limites(films[0])], "coupes": coupes, "piege": piege}
        )
    )
    r = subprocess.run(
        ["node", str(RACINE / "tests/interface_futur.cjs"), str(entree)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    resume = json.loads(r.stdout)
    assert (
        resume["jours"] > 4000 and resume["traits"] > 10000 and resume["coupes"] == len(coupes) > 10
    )
    assert resume["ordres"] > 100 and resume["lectures"] > 3000


def test_cas_limites(films):
    vide, charge, nuls = exemple.cas_limites(films[0])
    assert not vide["jours"] and not vide["observations"]
    assert len(charge["jours"][-1]["actives"]) == 40
    assert None in nuls["observations"][0].values() and nuls["preuves_datees"] is None
    interface.page([vide, charge, nuls])


def test_liens_vers_le_carnet():
    """La page renvoie aux deux vues du carnet, dans la forme que le carnet comprend."""
    html = interface.page([])
    modele = (RACINE / "scripts/carnet_page.html").read_text(encoding="utf-8")
    assert 'href="index.html"' in html and 'href="index.html#A-etude"' in html
    assert 'location.hash.slice(1).split("-")' in modele
