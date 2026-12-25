# Dans la tête du bot

Une page web autonome où l'on voit le bot lire un graphique, jour après jour, et raisonner.

```text
films (analyse/SCHEMA.md, version 2) --> interface.page(films) --> site/analyse.html
                                               |
       noyau.js    ce qui était connu au jour i (pur, testé avec node)
       outils.js   petits outils communs aux deux pages : nombres, dates, dessins
       page.js     dessin sur canvas, balance, lectures, gestes
       lexique.js  un petit dessin par situation, et les mots de la méthode
```

## Ce que la page sépare

| Bloc | Vient de | Décide pour |
|---|---|---|
| Ce que le graphique suggère | `lecture` | F, Trader graphique |
| Ce qui est prouvé, le sens | `prevision` | personne |
| Ce qui est prouvé, la force | `mouvement` | rien directement ; E et F misent moins quand le marché s'agite |
| Moyenne de 200 jours | `courbes.moyenne_200` | A et E |

## Brancher

`scripts/carnet.py` appelle `interface.page(films)` avec `site/films.json.gz` et écrit `site/analyse.html` à côté de `index.html`. Les deux pages se renvoient l'une à l'autre. Un film avec `"exemple": true` affiche le bandeau « Version d'essai ».

## Regarder et contrôler

```bash
.venv/bin/python -m interface.exemple [DOSSIER [FILMS]]   # page d'essai, ou page d'un fichier de films
.venv/bin/python tests/carnet_exemple.py site     # carnets d'exemple : 3 bots, 1 bot, aucun
.venv/bin/pytest tests/test_interface.py          # dont : rien du futur, jour par jour
CHROME=/chemin/chrome-headless-shell node interface/controle.cjs site
```

`controle.cjs` demande `playwright-core` (`~/node_modules` ou variable `PLAYWRIGHT`). Il compare au pixel près un film entier lu au jour t et le même film coupé à t, mesure la vitesse, vérifie le carnet et prend les captures. L'exemple prend les bougies de `etude/donnees/` et les avis de `etude/sorties/avis.joblib` ; sans eux, il prend les bougies des tests et n'affiche aucune prévision.

## Comment la page lit le format

- Chiffre d'un indice : la règle de lecture du score (sens × force, par famille, indices confirmés). La somme de ces chiffres est le score ; un test le vérifie chaque jour. Un indice en formation ou sans direction compte zéro.
- La balance montre une pierre par famille. La différence des deux plateaux est le score.
- Pendant « Suis son raisonnement », les pierres tombent avec l'étape qui parle de leur famille. Le `poids` des étapes n'est pas lu.
- `issue` et `fin` ne partent pas dans la page : ils viennent parfois du futur. Le statut vient des `etapes` datées. Un trait est caché tant que `depuis` ou `vu_le` n'est pas atteint. Un trait oblique qui finit après t attend ; un trait plat est coupé à t.
- Preuves : le dernier arrêté connu au jour t, ou rien.
- Éventail : `mouvement.pct` est un écart-type. Une largeur couvre environ 2 cas sur 3 (68 % dans l'étude), deux largeurs environ 9 sur 10 (92 %). Il grandit comme la racine du temps.
- Rejeu et réel : avant le départ d'un bot, ses ordres sont un rejeu (triangle creux, « aurait acheté »). Après, ils viennent de sa base (triangle plein). La ligne « Début réel » sépare les deux. Si le rejeu et le réel diffèrent, la page montre le réel et le dit.
- Ordres d'un bot : en rejeu, les jours où l'action est acheter, vendre ou alléger et où la mise change ; en réel, les `ordres` de sa base.
- Alertes en haut de page : « hors ligne » quand `donnees.fraiches` est faux, « modèle périmé » quand `donnees.prevision_perimee` est vrai. La commande à lancer est dans le README du projet.
- Noms sur le graphique : un seul par dessin, jamais coupé, jamais sur un autre nom ni sur une bougie récente. Un nom sans place n'est pas écrit ; la liste des indices le garde.
- Les courbes (Bollinger, Ichimoku, moyennes courtes) n'apparaissent que si l'indice éclairé en parle. Le bas du graphique montre alors son instrument : RSI, MACD, stochastique, ADX ou OBV.

Aucune bibliothèque : le graphique est dessiné sur un canvas.

## À toi d'abord

L'autre page, servie par `scripts/a_toi.py` (port 5650). Elle reprend `page.css`, `outils.js`, `noyau.js` et `lexique.js`, plus `essais.html`, `essais.css` et `essais.js`.

```text
1. Regarde        GET  /api/cours, ou POST /api/essais      bougies seulement
2. À toi          POST /api/essais/<id>/reponse             réponse figée
3. Le bot répond  POST /api/essais/<id>/analyse             refusé sans réponse
4. La suite       POST /api/essais/<id>/suite               refusé sans analyse
```

| Fichier de `essais/` | Rôle |
|---|---|
| `cours.py` | bougies publiques, moment au hasard |
| `lecture.py` | réponse valide, lecture du bot, comparaison point par point |
| `parcours.py` | l'ordre des étapes, la règle du résultat |
| `carnet.py` | la base des essais, le bilan |
| `serveur.py` | HTTP sur 127.0.0.1, contrôle des en-têtes Host et Origin |

- Un moment surprise part sans date : les bougies ont un rang, pas une heure. Le serveur ne télécharge la suite qu'à l'étape 4.
- L'analyse ne lit que des bougies finies. La bougie en cours est en pointillés, avec les mots « en cours ».
- Le cerveau est celui des films. Ses phrases disent « bougies » hors de la bougie d'un jour. Un test garde les films en jour identiques.
- Chances de l'étude : 1 jour seulement. Preuves des indices : 1 jour et 4 h. Ailleurs, rien.
- Contrôle : `.venv/bin/pytest tests/test_essais.py`.
