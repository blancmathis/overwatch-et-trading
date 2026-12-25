# La stratégie possible

Première proposition, écrite le 2026-12-24. Les outils comparés sont dans [CONCURRENTS.md](CONCURRENTS.md).

## En bref

Nous construisons le bot **sur Freqtrade**, un bot open source existant. Nous n’écrivons pas de moteur. Nous écrivons la stratégie, les limites de risque et des tests sévères. Le bot démarre en simulation, sans argent.

```text
 Bourse --> Données --> Stratégie --> Risque --> Ordres
 [ Freqtrade ]          [ nous ]    [ nous,     [ Freqtrade ]
                                     réglages ]
```

## 1. Pourquoi se baser sur Freqtrade

- **Complet :** [backtest, simulation et réel](https://github.com/freqtrade/freqtrade#readme) sont dans le même dépôt ouvert.
- **Vivant :** 58 305 étoiles, dernière version le 2026-11-30, commits le jour du relevé.
- **Simple :** une stratégie est une classe Python avec trois méthodes : [indicateurs](https://github.com/freqtrade/freqtrade/blob/98b7264b67284b0d5b50d6886e88d46528e5be31/freqtrade/strategy/interface.py#L247), [entrée](https://github.com/freqtrade/freqtrade/blob/98b7264b67284b0d5b50d6886e88d46528e5be31/freqtrade/strategy/interface.py#L265), [sortie](https://github.com/freqtrade/freqtrade/blob/98b7264b67284b0d5b50d6886e88d46528e5be31/freqtrade/strategy/interface.py#L284).
- **Prudent :** il fournit des [protections](https://github.com/freqtrade/freqtrade/blob/98b7264b67284b0d5b50d6886e88d46528e5be31/freqtrade/plugins/protections) (pause, perte maximale) et un outil qui [cherche l’usage de données futures](https://github.com/freqtrade/freqtrade/blob/98b7264b67284b0d5b50d6886e88d46528e5be31/docs/lookahead-analysis.md?plain=1#L15).
- **Reprise après panne :** au démarrage, il [relit ses ordres ouverts et interroge la bourse](https://github.com/freqtrade/freqtrade/blob/98b7264b67284b0d5b50d6886e88d46528e5be31/freqtrade/freqtradebot.py#L576).

**Ses limites**
- Crypto seulement.
- Son backtest [ignore le glissement](https://github.com/freqtrade/freqtrade/blob/98b7264b67284b0d5b50d6886e88d46528e5be31/docs/backtesting.md?plain=1#L562), c’est-à-dire l’écart entre le prix prévu et le prix obtenu. Nous ajouterons une marge aux frais.
- Licence GPL-3.0 : [usage privé libre](https://www.gnu.org/licenses/gpl-faq.html#GPLRequireSourcePostedPublic). Si nous distribuons un bot dérivé, il doit rester sous GPL, avec ses sources.

**Pourquoi pas les autres ?** NautilusTrader a la meilleure architecture, mais il est complexe et sa [version 2 n’est pas stable](https://github.com/nautechsystems/nautilus_trader/blob/develop/MIGRATION_V2.md). LEAN est lourd, mais utile si nous visons les actions. Hummingbot vise surtout le market making. Tout écrire nous-mêmes coûterait cher avant de savoir si la stratégie marche.

## 2. La stratégie de départ : suivre la tendance

Le bot achète quand le prix monte depuis longtemps. Il vend quand cette hausse s’arrête.

```text
 prix            /\
                /  \        prix sous la moyenne
              _/    \___    --> le bot vend
      _______/__________\____ moyenne longue
  ___/      ^            \
            prix au-dessus de la moyenne
            --> le bot achète
```

- **Marché :** BTC et ETH, au comptant, sans levier.
- **Rythme :** lent, avec peu d’ordres, donc peu de frais.
- **Réglages :** peu de paramètres. La durée de la moyenne sera choisie par les tests, pas fixée ici.
- **IA :** elle aide à la recherche et au code. Elle ne décide pas des ordres.

### Pourquoi la tendance

| Famille | Preuve de rentabilité pour un particulier | Pourquoi |
|---|---|---|
| Trading actif de particuliers | **Solide, et négative** | États-Unis, Brésil, Taïwan, UE, Inde : même sens |
| Bot de règles, en général | **Mitigée** | Mieux que le manuel en Inde, mais toujours sous le marché |
| Tendance, panier large | **Solide en backtest**, mitigée en réel | Plus d'un siècle de données, mais simulées et publiées par un vendeur de fonds |
| Tendance ou momentum, crypto | **Mitigée** | Effet publié, mais un facteur majeur disparaît après audit |
| Grid | **Absente** | Espérance presque nulle en théorie ; un seul backtest favorable, par ses auteurs |
| DCA | **Absente comme avantage** | Utile pour la discipline ; perd contre l'investissement immédiat deux fois sur trois (hors crypto) |
| Arbitrage crypto | **Solide sur l'existence, mitigée sur l'accès** | Les écarts existent ; capital, vitesse, marge et transferts limitent le gain |
| Market making crypto | **Mitigée, plutôt négative** | Sélection adverse mesurée en réel ; perte globale sur Uniswap v3 |
| Copy trading | **Absente** | Aucune preuve de gain pour les copieurs ; hausse du risque prouvée en laboratoire |
| Agents LLM | **Absente, plutôt négative** | Essais réels courts, surtout perdants ; backtests faussés par la mémoire du modèle |
| Renforcement et apprentissage automatique | **Absente en réel** | Outils sérieux, mais pas de résultat réel vérifié trouvé |

Sources principales :
- Tendance : [un siècle de données, par un vendeur de fonds](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing) ; [momentum en crypto](https://www.nber.org/papers/w24877) ; [une étude crypto dont le gain disparaît après correction du code](https://arxiv.org/abs/2611.01951).
- Backtests : sur [888 stratégies](https://quantpedia.com/quantopians-academic-paper-about-in-vs-out-of-sample-performance-of-trading-alg/), le score passé ne prédit presque rien.
- Particuliers actifs : [11,4 % par an contre 17,9 % pour le marché](https://faculty.haas.berkeley.edu/odean/papers%20current%20versions/individual_investor_performance_final.pdf), États-Unis, 1991-1996.
- Grid : [espérance presque nulle](https://arxiv.org/abs/2506.11921). DCA : [l’investissement immédiat gagne 67 % du temps](https://corporate.vanguard.com/content/dam/corp/research/pdf/lump_sum_vs_cost_averaging.pdf), hors crypto.
- Market making : [pertes mesurées en réel](https://arxiv.org/abs/2502.18625). Arbitrage : [écarts réels entre plateformes](https://eprints.lse.ac.uk/100409/).
- Copy trading : [prise de risque en hausse, en laboratoire](https://econpapers.repec.org/RePEc:inm:ormnsc:v:66:y:12:i:2020:p:5608-5622). Agents IA : [l’avantage fond quand le test s’élargit](https://arxiv.org/abs/2505.07078).

Cette piste est la mieux documentée. Elle ne garantit aucun gain.

## 3. Le plan

| Étape | Ce que nous faisons | Condition pour continuer |
|---|---|---|
| 1. Backtest | Tester sur le passé, avec frais et marge de glissement | Battre « acheter et garder », ou réduire nettement la perte maximale |
| 2. Contrôle | Chercher les données futures, tester sur une période jamais vue, noter chaque essai | Le résultat tient |
| 3. Simulation | Faire tourner le bot en direct, sans argent, plusieurs mois | Résultat proche du backtest |
| 4. Argent réel | Petit montant | Décision humaine seulement |

Si une condition échoue, nous changeons d’idée. Nous n’ajustons pas les réglages jusqu’à obtenir un beau score.

## 4. Les règles de sécurité

- Montant maximal par ordre, perte maximale et arrêt d’urgence, dans du code fixe.
- Stop posé sur la bourse quand c’est possible.
- Clés API sans droit de retrait, jamais dans Git.

## 5. La bourse

| Bourse | [Liste AMF](https://www.data.gouv.fr/datasets/liste-blanche-des-prestataires-de-services-sur-crypto-actifs-psca) du 2026-12-24 | [Freqtrade, au comptant](https://github.com/freqtrade/freqtrade#supported-spot-exchanges) |
|---|---|---|
| Kraken | agréée MiCA | oui |
| Bybit EU | agréée MiCA | oui |
| OKX Europe | agréée MiCA | oui, sous le nom `myokx` |
| Binance France | radiée le 2026-07-02 | à écarter |

L’accès à l’API depuis la France et les frais restent à tester. La simulation n’attend pas ce test.

## 6. À décider

1. Valider Freqtrade, la crypto et la tendance simple.
2. Dire si l’argent réel est un but. Si oui : montant et perte maximale acceptée.
