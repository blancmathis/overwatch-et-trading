# Bot de trading

**Pour regarder sans rien installer :** ouvre [demo/index.html](demo/index.html) par double-clic, après avoir téléchargé le dossier. C'est une photo du 25 décembre 2026 : les chiffres n'y bougent plus. L'onglet « Dans sa tête » montre comment le bot lit le graphique, jour par jour.

![Dans la tête du bot](demo/tete-final.png)

**Argent fictif seulement.** Rien ici n'est un conseil pour investir. Les tests ne prouvent pas que ces bots gagnent.

La suite est pour ceux qui programment. Le projet a été fait et testé sur Mac. Les commandes `scripts/simulation.sh` ne marchent que sur Mac ; le reste n'a pas été essayé sur Windows.

## Le projet

Bot [Freqtrade](https://www.freqtrade.io) 2026.11 **en simulation**. BTC et ETH au comptant, bougies d'un jour, sans levier, capital fictif de 2 000 USDT. Aucun compte, aucune clé.

```text
bougies publiques --> détection ------------> stratégie ------------> trades + raisons (CSV)
                      régime, bougies,        A tendance (moyenne 200 j)
                      figures                 B = A + régime
                                              C = B + bougies
                                              D = C + figures
```

Les règles sont dans [tendance_figures.py](user_data/strategies/tendance_figures.py), la détection dans [detection.py](user_data/strategies/detection.py).

## Utiliser

```bash
uv sync                                     # installe la version figée dans .venv
.venv/bin/pytest                            # tests
FT="--config user_data/config.json --userdir user_data"
.venv/bin/freqtrade download-data $FT --timeframes 1d --timerange 20170817-
.venv/bin/python scripts/backtests.py etude # tableau et CSV dans resultats/
.venv/bin/freqtrade lookahead-analysis $FT --timerange 20180401-20220811 --strategy FiguresD
.venv/bin/freqtrade recursive-analysis $FT --timerange 20180401-20220811 --strategy FiguresD
```

La période `finale` ne se lance qu'une fois. Le script refuse un second lancement.

## Carnet : site privé et Excel

```bash
.venv/bin/python scripts/carnet.py          # écrit index.html, trades-bot.xlsx et analyse.html dans site/
open site/index.html                        # aucun serveur, la page n'appelle pas le réseau
```

Le site s'ouvre sur les trois simulations en direct : A Suiveur de tendance, E Prudent, F Trader graphique. Il montre le classement, les courbes, la décision du jour, les positions et les trades. Les tests passés sont dans le deuxième onglet. Le troisième, « Dans sa tête », montre [comment le bot lit le graphique](interface/README.md).

La commande lit `data/simulation_{A,E,F}.db` en lecture seule et les cours publics de Binance, sans clé. Un bot sans base est « pas encore lancé ». Sans réseau, elle garde les derniers cours et affiche leur date. Avant le départ d'un bot, le passé montré est un rejeu de ses règles ; après, l'état vient de sa base. Elle fait `site/analyse.html` avec `site/films.json.gz` ; sans ce fichier, ou s'il est abîmé, l'ancienne page reste. Options : `--bases`, `--sortie`, `--hors-ligne`.

Un trade a une seule ligne, même si E ou F achète et vend en plusieurs fois : la mise est la somme des achats, les prix sont des moyennes, le gain compte tous les ordres et tous les frais. L'Excel a les feuilles « Bots » (classement, en formules) et « En direct » (une ligne par trade, colonne Bot).

`scripts/simulation.sh start` installe aussi la mise à jour du site chaque heure (LaunchAgent `local.bot-trading.carnet`) ; `stop` la retire. `start` laisse tranquille un bot déjà en marche. Pour le relancer : `stop`, puis `start`.

Pour les tests passés, elle lit `resultats/trades_*.csv` et `cours/`. Elle ne relance aucun test. La lecture de la simulation est dans [carnet_direct.py](scripts/carnet_direct.py). `scripts/extraire_cours.py` refait `cours/` après `download-data`.

## À toi d'abord : lire le graphique avant le bot

```bash
.venv/bin/python scripts/a_toi.py           # puis http://127.0.0.1:5650/
```

![À toi d’abord](demo/a-toi.png)

Tu regardes une courbe nue, en direct ou à un moment surprise du passé. Tu réponds. Le bot montre ensuite sa lecture, puis la suite s'affiche. BTC ou ETH, bougies de 1 min, 15 min, 1 h, 4 h ou 1 jour. C'est un entraînement, pas une prévision, et aucun ordre ne part.

- Le serveur n'écoute que sur ce Mac. Les essais restent dans `data/essais.db`. Les cours viennent de Binance, sans clé ; sans réseau, la page le dit.
- L'analyse ne quitte le serveur qu'après ta réponse, qui ne change plus. La suite et la date d'un moment surprise ne quittent le serveur qu'après l'analyse. Un test le vérifie sur les réponses du serveur.
- Résultat : le prix 10 bougies plus tard. S'il a bougé de moins d'une bougie normale (ATR), il « n'a pas bougé ». Sous 30 essais jugés, le carnet dit que c'est trop peu.
- Limite : les vrais prix restent visibles. Un BTC à 60 000 donne une idée de l'époque.
- Pour le laisser allumé : modèle de LaunchAgent dans [scripts/local.bot-trading.a-toi.plist](scripts/local.bot-trading.a-toi.plist), pas installé.

Le détail : [interface/README.md](interface/README.md#à-toi-dabord).

## Trois bots en argent fictif

| Bot | Entre et sort | Taille |
|---|---|---|
| A Suiveur de tendance | moyenne 200 jours | tout investi |
| E Prudent | comme A | réduite quand le cours s'agite |
| F Trader graphique | score de lecture du graphique | comme E |

Règles fixées avant tout test : [REGLES.md](resultats_nuit/REGLES.md). Résultats sur le passé : [TABLEAU.md](resultats_nuit/TABLEAU.md). Selon le critère fixé, **ni E ni F n'est meilleur que A**. La lecture de F n'est pas prouvée ; le direct jugera.

```bash
scripts/simulation.sh start                 # A, E et F ; un bot déjà en marche n'est pas relancé
scripts/simulation.sh start F               # un seul ; aussi stop F, etat F
.venv/bin/python scripts/films.py           # site/films.json.gz : ce que pense le bot, jour par jour
.venv/bin/python scripts/backtests_nuit.py  # refait resultats_nuit/ (après download-data)
FT2="$FT --config user_data/config_poches.json"
echo '{"startup_candle_count": 1821}' > /tmp/chauffe.json
.venv/bin/freqtrade lookahead-analysis $FT2 --config /tmp/chauffe.json --timerange 20220812-20261223 --strategy TraderF
```

E et F lisent tout l'historique depuis 2017, car le score en dépend. En direct, s'il en manque, ils ne décident rien. Dans un test, `startup_candle_count` doit valoir le nombre de jours entre le 2017-08-17 et le début de la période.

### Tenir les modèles à jour, une fois par trimestre

```bash
.venv/bin/python scripts/modeles.py --voir  # dit ce qui serait fait, sans rien faire
.venv/bin/python scripts/modeles.py         # avance la date, télécharge et refait l'étude
```

Les modèles donnent la prévision et la force du mouvement affichées sur la page. Aucun bot ne les lit. Quand ils sont trop vieux, les deux pages disent « modèle périmé ». Si la commande échoue, elle remet l'ancienne date et l'ancien modèle.

## Méthode

- Règles fixées avant le premier test. Aucun réglage optimisé.
- Coût par ordre : 0,35 %, soit 0,25 % de frais et 0,10 % de marge de glissement. À corriger selon la bourse choisie.
- Signal à la clôture, ordre à l'ouverture suivante. Stop de sécurité à 20 % sous le prix d'achat moyen.
- Référence : acheter et garder, moitié BTC, moitié ETH, mêmes coûts.
- Perte maximale : mesurée chaque jour, positions ouvertes comprises.
- Moins de 30 trades : trop peu pour conclure.

## Résultats

[Étude, 2018-2022](resultats/tableau_etude.md) et [finale, 2022-2026](resultats/tableau_finale.md). Les CSV des trades sont dans `resultats/`.

- Les bougies (C) réduisent le gain sur les deux périodes. Les figures (D) en rendent une partie, mais D reste sous B.
- Le régime (B) aide sur l'étude, pas sur la finale.
- Les quatre variantes perdent moins que « acheter et garder » au pire moment. C gagne moins que lui sur la finale.
- 28 à 49 trades par test, et un seul trade fait souvent une grande part du gain. Aucun écart n'est prouvé.
- Un gain passé ne garantit aucun gain futur.
