# Lecture d'un graphique : le format commun

Trois parties s'appuient dessus : le moteur (`analyse/`) l'écrit, l'étude (`etude/`) y ajoute les preuves, l'interface (`interface/`) le dessine. Textes en français simple. Dates ISO, UTC. Prix en USDT.

Règle absolue : à la date t, rien ne dépend d'une bougie postérieure à t. `vu_le` est le jour où la forme est **connue**, pas le jour où elle commence.

## Fichier « film » : une paire, une unité de temps
```json
{
  "schema": 1, "paire": "BTC/USDT", "unite": "1d", "genere_le": "...",
  "bougies": [["2026-12-24", 48000, 49500, 47500, 49212, 12345.6]],
  "courbes": {"moyenne_200": [null, 68568.7]},
  "observations": [{
    "id": "double_creux:2026-11-02:2026-12-01",
    "type": "double_creux", "famille": "figure", "nom": "Double creux",
    "sens": 1, "force": 0.7,
    "debut": "2026-11-02", "vu_le": "2026-12-05", "fin": "2027-01-04",
    "issue": "active",
    "etapes": [{"date": "2026-12-05", "statut": "en_formation"}, {"date": "2026-12-09", "statut": "confirmee"}],
    "declencheur": 52000, "invalidation": 43000, "objectif": 61000,
    "dessin": [{"forme": "segment", "role": "cou", "depuis": "2026-12-05", "points": [["2026-11-02", 52000], ["2026-12-09", 52000]], "texte": "Ligne de cou"}],
    "constat": "Le cours a rebondi deux fois près de 43 000."
  }],
  "jours": [{
    "date": "2026-12-24",
    "contexte": {"regime": "baissier", "structure": "creux et sommets descendants", "volatilite": "forte", "phase": "rebond dans une baisse"},
    "actives": ["double_creux:2026-11-02:2026-12-01"],
    "raisonnement": [{"etape": "tendance", "question": "Où va la tendance longue ?", "reponse": "Vers le bas.", "sens": -1, "poids": 0.4, "observations": []}],
    "pour": ["..."], "contre": ["..."],
    "prevision": {"horizon_jours": 10, "proba_hausse": 0.51, "normale": 0.52, "intervalle": [0.44, 0.58], "confiance": "faible"},
    "scenarios": [{"sens": 1, "si": "clôture au-dessus de 52 000", "alors": "retour possible vers 61 000", "niveau": 52000, "objectif": 61000}],
    "decision": {"action": "attendre", "part_investie": 0.0, "raison": "...", "change_avis_si": ["..."]}
  }],
  "preuves": {
    "double_creux|baissier": {"horizon_jours": 10, "n": 84, "hausse_pct": 0.55, "normale_pct": 0.51, "ecart": 0.04, "ic": [-0.03, 0.11], "verdict": "neutre"}
  }
}
```

## Valeurs permises
- `sens` : 1 hausse, 0 neutre, -1 baisse. `force` et `poids` : 0 à 1 ; `poids` d'une étape est signé par `sens`.
- `famille` : structure, tendance, niveau, ligne, figure, bougie, elan, volatilite, volume, unites, relatif.
- `statut` : en_formation, confirmee, atteinte, annulee, expiree. `issue` : le dernier statut connu, ou active. L'interface ne montre jamais une étape ou une issue future.
- `dessin.forme` : segment, demi_droite, zone (deux coins), point, etiquette, polyligne. `depuis` : date à partir de laquelle ce trait peut être montré.
- `contexte.regime` : haussier, baissier, stagnant.
- `verdict` : utile, neutre, trompeur, trop_peu. La clé d'une preuve est `type|regime`, ou `type|tous`.
- `action` : acheter, garder, alleger, vendre, attendre.
- `etape` : tendance, structure, niveaux, figures, bougies, elan, volume, unites, preuves, confluence, decision.
- Tout champ sans valeur est null. Aucune cause de marché inventée. Aucune certitude : une prévision est une probabilité comparée à la normale.

## Version 2 : ce que le cerveau ajoute (T-014)
`schema` vaut 2. Les champs d'avant restent. Par jour :
```json
"lecture": {
  "score": -0.42, "avis": "baisse", "phrase": "Le graphique penche nettement vers la baisse.",
  "familles": {"tendance": -0.8, "structure": -0.6, "bougie": 0.3},
  "poids": {"tendance": 3, "structure": 3, "bougie": 1}
},
"prevision": {"horizon_jours": 10, "proba_hausse": 0.51, "normale": 0.52, "intervalle": [0.44, 0.58], "confiance": "faible", "bat_la_normale": false},
"mouvement": {"horizon_jours": 10, "pct": 8.2, "intervalle_pct": [5.1, 12.9], "annee_pct": 11.0, "niveau": "calme"},
"decisions": {
  "A": {"action": "attendre", "part_investie": 0.0, "raison": "...", "change_avis_si": ["..."]},
  "E": {"action": "attendre", "part_investie": 0.0, "raison": "...", "change_avis_si": ["..."]},
  "F": {"action": "attendre", "part_investie": 0.0, "raison": "...", "change_avis_si": ["..."]}
}
```
- `lecture` = ce que le graphique **suggère** à un trader classique. `prevision` et `preuves` = ce qui est **prouvé**. Ne jamais les mélanger à l'écran.
- `avis` : hausse, baisse, partage. `niveau` : calme, normal, agité, ou null.
- `decision` reprend `decisions.F` : celle qui suit la lecture animée. A et E sont montrées à côté.
- `part_investie` : part de la moitié du portefeuille réservée à cette paire, de 0 à 1.
- `preuves_datees` remplace `preuves` : `[{"arrete": "2026-10-01", "preuves": {...}}]`. Au jour t, prendre le dernier arrêté <= t, ou rien.
- `pour` et `contre` : listes d'identifiants d'observations, de la plus forte à la plus faible.
- `constat`, `force`, `declencheur`, `invalidation`, `objectif` : figés à `vu_le`.
- `raisonnement`, étapes de lecture : `sens` × `poids` additionnés donnent `lecture.score`. `niveaux` réunit les familles niveau et ligne, `unites` réunit unites et relatif. `preuves` et `decision` ont un poids de 0 ; celui de `confluence` est le score.
- Jour où le stop a vendu : `action` vaut `vendre` et la raison commence par « Stop touché ce jour ».
- `mouvement` avant 2020 : seulement `pct` ; le reste est null.
- `mouvement.annee_pct` : la même mesure sur la dernière année, pour comparer.
- `nom` : celui du type, sauf quand il serait faux ce jour-là. Exemple : « Moyennes : baisse pas encore confirmée ».
- Zone (support, résistance) : elle compte jusqu'à sa limite, son bord plus ou moins une demi-ATR. `invalidation` est cette limite à `vu_le` ; le raisonnement et la page donnent la limite du jour.
- `donnees` (écrit par `scripts/films.py`) : `telechargees_le`, `fraiches` (false hors ligne), `derniere_bougie`, `rejeu_depuis` (début du rejeu), `departs_reels` (début réel de chaque bot, lu dans sa base), `bases_illisibles`, `modele_jusqu_au`, `prevision_perimee`.

### Rejeu et réel
Le passé d'un bot est un **rejeu** des règles. À partir de son départ, le film montre ce que dit sa base. Le jour ajoute `part_voulue` : la part que la volatilité permet à E et F. Chaque décision ajoute :
- `part_tenue` : la part tenue avant la décision.
- `reel` : true si l'état vient de la base du bot. Sinon c'est un rejeu, et la raison dit « aurait ».
- `ordres` : les vrais ordres du jour, seulement si `reel`.
- `rejeu` : `{"action", "part_investie"}`, seulement si le rejeu dit autre chose que le réel. La page montre le réel et signale l'écart.
- Bots : A « Suiveur de tendance », E « Prudent », F « Trader graphique ».
