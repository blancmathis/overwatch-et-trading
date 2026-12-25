# Moteur d'analyse

Reconnaît les situations d'un graphique et donne de quoi les dessiner. Il ne prévoit rien et ne décide rien. Format de sortie : [SCHEMA.md](SCHEMA.md).

```python
import analyse

analyse.evenements(df, reference=btc)  # une ligne par observation connue ou confirmée
analyse.contexte(df)  # régime, structure, volatilité, phase
analyse.film(df, "ETH/USDT", "1d", "2026-01-01", reference=btc, inferieure=eth_4h)
analyse.REGISTRE["double_creux"].explication  # nom, famille, sens, phrase simple
```

`df` : colonnes de Freqtrade (date, open, high, low, close, volume), bougies **clôturées** seulement. `date` est l'ouverture ; ce qui est écrit à cette date est connu à la clôture.

- `reference` : bougies du BTC, pour la famille « relatif ». Sans elle, cette famille est vide.
- `inferieure` : bougies plus courtes (4 h pour un film en jour). Sans elle, l'accord se limite à la semaine et au jour.

## Le cerveau

```python
from analyse import cerveau, regles

regles.mesurer(eth, reference=btc)  # score, volatilité et part voulue, une ligne par bougie
cerveau.completer(film, avis, eth, btc, depart="2022-08-12")  # film au schéma 2
```

[regles.py](regles.py) contient les règles des bots A, E et F. Les stratégies et les films appellent les mêmes fonctions. [cerveau.py](cerveau.py) les raconte en phrases. `avis` vient de `etude.avis.charger()` ; avec `None`, il n'y a ni prévision ni preuves.

- Le score dépend de tout l'historique : donner toutes les bougies, depuis le 2017-08-17.
- `depart` : jour où les bots partent en liquide. Une date fixe garde les décisions passées identiques d'un matin à l'autre.
- [test_bots_nuit.py](../tests/test_bots_nuit.py) compare le film et Freqtrade, ordre par ordre.

## À savoir pour s'en servir

- `evenements` donne deux lignes pour une figure : `en_formation`, puis `confirmee` si elle l'est. Pour mesurer un signal, garder `confirmee`. Un fait simple (croisement, cassure) n'a que `confirmee`.
- `force` est la **netteté** de la forme, fixée à `vu_le`. Ce n'est pas une probabilité de gain.
- Triangle symétrique, rectangle et élargissement ont un sens 0. Leur sortie est un autre type, avec son sens : `rectangle_haussier`, etc.
- `declencheur` d'une ligne penchée est sa valeur à `vu_le`. La confirmation, elle, suit la ligne.
- `fin` est la date prévue tant que l'observation est active, puis la vraie. Elle est null pour une structure. Comme `issue`, ne pas la montrer d'avance.
- `actives` : de `vu_le` à la veille de `fin`, de la plus forte à la plus faible.
- `bougies` et `courbes` commencent avant `jours`, pour que chaque point d'un dessin tombe sur une bougie.

## Le futur

La règle : couper l'historique à t ne change rien de ce qui était connu à t. [test_analyse_futur.py](../tests/test_analyse_futur.py) le vérifie pour tous les détecteurs. Après tout changement ici :

```bash
ANALYSE_TOUT=1 .venv/bin/pytest tests/test_analyse_futur.py   # coupe à chaque bougie
```

## Ajouter un détecteur

Écrire une fonction qui reçoit `Donnees` et rend des `Obs`, avec `@detecteur(famille, (type, nom, sens, explication))`. Les pivots portent `connu` : la bougie où l'on sait qu'ils existent. Ne jamais dater une observation avant.

## Voir

```bash
FT="--config user_data/config.json --userdir user_data --datadir analyse/data"
.venv/bin/freqtrade download-data $FT --pairs BTC/USDT ETH/USDT SOL/USDT --timeframes 1d 4h --timerange 20170801-
uv run --frozen --with matplotlib python -m analyse.planche figure ligne   # analyse/data/planche/
```
