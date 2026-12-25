# Quels indices valent quelque chose ?

Version du 2026-12-25, avec le **vrai moteur** (177 types de situations). Règles : [PROTOCOLE.md](PROTOCOLE.md). Protocole et code étaient commités avant la lecture des scores.

## Réponse courte
- **Le sens ne se prévoit pas.** Aucun des 177 types n'est prouvé, ni en jour, ni en 4 h. 0 candidat sur 3 174 tests corrigés ensemble.
- **La confluence ne bat pas la normale.** Elle ne mérite aucun poids dans une décision.
- **La force se prévoit, en partie.** Le modèle bat ses trois références et retire 30 % de l'erreur de l'habitude.
- Sur **BTC et ETH seuls**, ce modèle ne fait pas mieux qu'une simple moyenne mobile (EWMA).

```
 passé connu ──► hausse ou baisse ?      ──► non : autant que la normale
             └─► bouger fort ou peu ?    ──► oui : calme < normal < agité
```

## Données
31 paires Binance en USDT, mortes comprises. 55 254 bougies jour et 331 347 bougies 4 h, de 2018 à 2026-11. 53 212 évènements confirmés en jour, 325 749 en 4 h. Le moteur reçoit aussi les bougies du BTC.

## 1. Indices
Verdicts, tous régimes réunis. Un type absent n'est jamais apparu.

| Bougies | neutre | trop peu de cas | utile | trompeur |
|---|---|---|---|---|
| Jour | 74 | 97 | 0 | 0 |
| 4 h | 138 | 39 | 0 | 0 |

Les écarts les plus nets au contrôle, en jour. Écart = part de hausses à 10 jours moins la normale, en points.

| Indice (sens annoncé) | 2018-2022 | 2022-2026 | Intervalle à 95 % | n | Verdict |
|---|---|---|---|---|---|
| RSI en survente (hausse) | +8,2 | +13,5 | +5,5 à +21,5 | 403 | neutre |
| cassure de ligne (hausse) | +0,9 | +11,9 | +4,2 à +19,6 | 357 | neutre |
| volatilité extrême (sans sens) | +9,1 | +9,8 | +0,1 à +19,4 | 214 | neutre |
| pic de volume baissier (baisse) | +7,1 | +9,6 | +0,3 à +19,0 | 400 | neutre |
| accord des unités (hausse) | +2,5 | −6,2 | −12,3 à −0,1 | 536 | neutre |

- Au contrôle, 6 % des cas passent sous p = 5 %. Le hasard seul en donne autant.
- **Une piste, pas une preuve** : après une panique (RSI bas, volume, volatilité), le cours monte un peu plus souvent. Même signe sur les deux périodes, mais l'apprentissage ne suffit pas (p = 0,17 pour le RSI). En 4 h, l'écart du RSI tombe à +3,7 et touche zéro.
- Double creux, croisement doré et la plupart des figures : trop peu de cas en jour.
- Sans BTC ni ETH, ou sans les paires imposées : toujours rien.
- Preuves datées : à aucun des 29 arrêtés, de 2020 à 2026, un indice n'était prouvé.

## 2. Confluence
Hausse à 10 jours, 35 684 lignes de contrôle.

| Modèle | Gain de Brier contre la normale (millièmes) | AUC (0,5 = hasard) | Mélanges aussi bons | Bat la normale |
|---|---|---|---|---|
| Régression | −0,4 (−2,3 à +1,5) | 0,523 (0,499 à 0,547) | 49 % | non |
| Arbres boostés | −0,6 (−3,9 à +2,7) | 0,537 (0,510 à 0,564) | 0 sur 10 | non |

La normale seule fait 0,517 d'AUC. Avec 177 types au lieu de 11, le gain n'est pas meilleur.

## 3. Force du mouvement
Écart-type des 10 jours suivants, 35 668 lignes de contrôle. Gain = erreur quadratique retirée, sur le logarithme.

| Contre | Toutes les paires | BTC et ETH seuls |
|---|---|---|
| l'habitude de la paire | +0,088 (0,055 à 0,122) | +0,113 (0,054 à 0,172) |
| la volatilité à 20 jours | +0,066 (0,045 à 0,087) | +0,049 (0,018 à 0,080) |
| l'EWMA | +0,029 (0,013 à 0,046) | **+0,008 (−0,017 à 0,033)** |

- **Verdict du protocole : bat les références**, pour l'écart-type et pour l'étendue. Le gain est positif contre les trois, chaque année de 2020 à 2026.
- Placebo : sur 40 mélanges, le meilleur gain est −0,010. Le vrai est +0,088.
- **Intervalle honnête** : 79 % des cas tombent dans l'intervalle prévu pour 80 % (78 % pour BTC et ETH).
- Cours final à moins d'une fois l'écart-type prévu : 68 % des cas. À moins de deux fois : 92 %. Les grands chocs sont donc plus fréquents que dans une courbe en cloche (95 %).

| Mot annoncé | Part des jours | Mouvement réel / habitude | Écart-type médian |
|---|---|---|---|
| calme | 37 % | 0,70 (0,65 à 0,77) | 9,5 % |
| normal | 44 % | 0,85 (0,80 à 0,91) | 11,3 % |
| agité | 18 % | 1,01 (0,92 à 1,11) | 13,2 % |

« Agité » se lit par rapport aux 365 derniers jours. L'habitude, elle, contient les années folles de 2018 à 2022.

**Ce qui n'a pas marché**
- Sur BTC et ETH, le HAR prévoit environ 13 % trop haut. En QLIKE, il y est même moins bon que l'EWMA (−0,067, de −0,117 à −0,018).
- Les indices du moteur n'ajoutent rien à la force : gain du modèle élargi +0,0004 (−0,0011 à +0,0020).

## 4. Pour le cerveau (T-014)
```python
from etude import avis

a = avis.charger()  # etude/sorties/avis.joblib, 8 Mo, hors Git
a.jour("ETH/USDT", "2026-11-20", eth, btc)  # une fiche, ou None ; 0,2 s
a.jours("ETH/USDT", eth, btc, "2020-01-01")  # {date: fiche}, tout le passé en 1 s
a.preuves("2026-11-20", "1d")  # {"arrete", "unite", "preuves"}
```
`eth`, `btc` : bougies **jour** clôturées de Freqtrade, depuis le début de l'historique.

```
fiche
├─ date, paire, regime
├─ modele      trimestre, appris_avant, perime
├─ prevision   proba_hausse, normale, intervalle, contributions (somme = proba − normale),
│              bat_la_normale
└─ mouvement   rang (0 à 1), niveau (calme / normal / agité)
   ├─ ecart_type  pct, intervalle_pct (8 cas sur 10), habitude_pct, ewma_pct,
   │              source (har / ewma), bat_les_references
   └─ etendue     les mêmes champs ; plus haut contre plus bas
```
- `bat_la_normale` est **non à toutes les dates**. La probabilité s'affiche ; elle ne décide pas.
- La source passe de l'EWMA au HAR le 2022-10-01, avec un retour d'un trimestre le 2023-10-01.
- Conseil après lecture, à décider avant tout backtest : pour la taille sur BTC et ETH, prendre `ewma_pct`. C'est plus simple, et rien ne montre que le HAR y soit meilleur.
- Rien avant 2020-01-01 : il n'y a pas encore de modèle. Prévoir un repli, par exemple l'EWMA brute.
- Pas de fiche en 4 h ; seulement des preuves.
- Après le 2026-12-31, `perime` devient vrai : lancer `.venv/bin/python scripts/modeles.py`. Il avance `FIN_DONNEES`, télécharge et rejoue l'étude.

## Le harnais est-il honnête ?
- **Indices déplacés au hasard**, 200 fois : 6,0 % des tests passent sous p = 5 % en jour, 5,5 % en 4 h (attendu : 5 %). Aucun indice confirmé à tort.
- **Sans futur, moteur** : historique coupé à 12 dates, sur 3 paires et 2 unités. Le passé ne change pas.
- **Sans futur, prévisions** : tout refait sans les bougies d'après le 2024-05-15. 1 523 382 valeurs identiques.
- Une fiche demandée pour un jour égale celle du rejeu complet (25 dates au hasard, vraies bougies).
- Course lancée deux fois : résultats identiques.

## Rejouer
```
uv run python -m etude.tout     # 6 à 8 minutes, 6 processus, 8,5 Go de mémoire au plus
```
Dans Git : `preuves.json`, `preuves_4h.json`, `resultats.json`, `univers.json`. Hors Git : `donnees/`, `images/`, `sorties/`. La mémoire additionne les processus, donc compte plusieurs fois ce qu'ils partagent.

## Limites
- **Un petit effet reste invisible.** Au contrôle, l'effet minimal visible est d'environ 11 points en jour et 6 en 4 h (médianes). Neutre ne veut pas dire inutile.
- 2022-2026 est déjà lu. Le verdict sur la force aussi reste à vérifier en direct.
- Les preuves viennent de 31 paires réunies, pas de BTC ou d'ETH seuls.
- `preuves.json` connaît toute la période : pour rejouer le passé, utiliser `a.preuves(jour)`.
- Le moteur est étudié sans bougies 4 h dans l'étude en jour. Un film qui les ajoute change « accord des unités » : sa preuve ne s'applique plus tout à fait.
- Prévoir la force ne donne pas de gain en soi. Cela sert à choisir la taille.
- Sans frais (environ 0,7 % par aller-retour). Une seule bourse.

## Écarts avec le schéma
- Preuves 4 h dans un fichier séparé, car la clé n'a pas d'unité.
- `trop_peu` : `ic` est null ; sans aucun cas au contrôle, `n` vaut 0.
