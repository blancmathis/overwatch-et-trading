# Les bots de trading existants

71 outils relevés le 2026-12-24 : 35 projets au code public, 12 projets IA, 24 produits commerciaux. Le choix qui en découle est dans [STRATEGIE.md](STRATEGIE.md).

**À savoir avant de lire**
- Aucun produit commercial ni bot IA ne montre ici de gain durable vérifié par un tiers.
- Les étoiles GitHub mesurent l’intérêt, pas la rentabilité.
- Les fonctions viennent surtout des documentations. Aucun bot n’a été lancé.
- « ? » ou « non trouvé » : absent des pages lues. « [déclaré par le vendeur] » : chiffre non contrôlé.

## 1. Projets au code public

État : « vivant » = plusieurs commits en 90 jours ; « ralenti » = moins d’un an, mais 0 ou 1 commit en 90 jours ; « en sommeil » = environ un an sans commit ; « abandonné » = plus d’un an sans commit, ou arrêt déclaré.

### 1.1 Bots prêts à l’emploi

| Projet | Ce qu’il fait | Marchés | Technos | Backtest / simulation / réel | Étoiles | Licence | Dernier commit | État |
|---|---|---|---|---|---|---|---|---|
| [freqtrade](https://github.com/freqtrade/freqtrade) | Bot directionnel. Stratégies en Python, optimisation, Telegram et interface web | Crypto spot et futures (Binance, Bybit, OKX, Kraken, Hyperliquid…) | Python | oui / oui (dry-run) / oui | 58 305 | GPL-3.0 | [2026-12-24](https://github.com/freqtrade/freqtrade/commits) | vivant |
| [OctoBot](https://github.com/Drakkar-Software/OctoBot) | Bot avec interface web et mobile. Grille, DCA, paniers | Crypto, 15+ plateformes via CCXT et connecteurs propres | Python | oui / oui (démo) / oui | 7 071 | GPL-3.0 | [2026-12-22](https://github.com/Drakkar-Software/OctoBot/commits) | vivant |
| [jesse](https://github.com/jesse-ai/jesse) | Cadre pour écrire, tester, optimiser et exécuter ses stratégies | Crypto spot, futures, DEX | Python | oui / oui (licence) / oui (licence) | 8 941 | MIT | [2026-12-18](https://github.com/jesse-ai/jesse/commits) | vivant |
| [passivbot](https://github.com/enarjord/passivbot) | Teneur de marché à contre-courant, grille et ordres suiveurs. Optimiseur intégré | Crypto, futures perpétuels, 10 plateformes | Python + cœur Rust | oui / rejeu hors ligne / oui | 2 217 | Unlicense | [2026-12-24](https://github.com/enarjord/passivbot/commits) | vivant |
| [bbgo](https://github.com/c9s/bbgo) | Cadre et bot avec plus de 50 dossiers de stratégies (grille, tenue de marché, croisé) | Crypto, 8 grandes plateformes annoncées | Go | oui (bougies) / oui (testnet Binance seulement) / oui | 1 686 | AGPL-3.0 | [2026-12-23](https://github.com/c9s/bbgo/commits) | vivant |
| [binance-trading-bot](https://github.com/chrisleekr/binance-trading-bot) | Tableau de bord et stratégies au choix : trailing-trade, momentum, rééquilibrage | Crypto, Binance seulement | TypeScript, Postgres/TimescaleDB, Redis | oui / oui (testnet) / oui | 5 644 | Apache-2.0 | [2026-12-05](https://github.com/chrisleekr/binance-trading-bot/commits) | vivant |
| [gocryptotrader](https://github.com/thrasher-corp/gocryptotrader) | Bot et bibliothèque multi-plateformes. Le README dit : « not ready for production » | Crypto, 20+ plateformes | Go | oui / ? / oui, non prêt pour la production | 3 469 | MIT | [2026-12-23](https://github.com/thrasher-corp/gocryptotrader/commits) | vivant |
| [crypto-trading-bot](https://github.com/Haehnchen/crypto-trading-bot) | Bot à profils avec interface web, achat et vente à découvert | Crypto via CCXT | TypeScript, SQLite | oui (contrôleur dans le code) / ? / oui | 3 556 | MIT | [2026-12-22](https://github.com/Haehnchen/crypto-trading-bot/commits) | ralenti |
| [thetagang](https://github.com/brndnmtthws/thetagang) | Exécution lente d’un portefeuille et d’options | Actions et options US via Interactive Brokers | Python | ? / oui (dry-run, compte papier) / oui | 2 781 | AGPL-3.0 | [2026-11-24](https://github.com/brndnmtthws/thetagang/commits) | vivant |
| [Superalgos](https://github.com/Superalgos/Superalgos) | Conception visuelle de stratégies, collecte de données, tutoriels | Crypto | JavaScript / Node.js | oui / ? / oui | 5 869 | Apache-2.0 | [2026-05-07](https://github.com/Superalgos/Superalgos/commits) | ralenti |
| [opentrader](https://github.com/Open-Trader/opentrader) | Bot auto-hébergé, grille et DCA, interface web | Crypto, 100+ plateformes annoncées | TypeScript | oui / oui / oui | 2 987 | Apache-2.0 | [2025-06-29](https://github.com/Open-Trader/opentrader/commits) | abandonné de fait |
| [gekko](https://github.com/askmike/gekko) | Bot d’analyse technique, historique | Crypto (Bitcoin) | JavaScript / Node.js | oui / ? / oui | 10 180 | MIT | [2020-02-16](https://github.com/askmike/gekko/commits) | abandonné (déclaré) |
| [zenbot](https://github.com/DeviaVir/zenbot) | Bot en ligne de commande, historique | Crypto | JavaScript / Node.js | oui / oui (paper) / oui | 8 239 | MIT | [2022-02-14](https://github.com/DeviaVir/zenbot/commits) | abandonné (déclaré) |

### 1.2 Moteurs de backtest et d’exécution

| Projet | Ce qu’il fait | Marchés | Technos | Backtest / simulation / réel | Étoiles | Licence | Dernier commit | État |
|---|---|---|---|---|---|---|---|---|
| [nautilus_trader](https://github.com/nautechsystems/nautilus_trader) | Moteur événementiel. Même code en backtest et en réel | Crypto CEX et DEX, Interactive Brokers, Betfair, Polymarket, Kalshi | Rust + Python | oui / ? dans les pages lues / oui | 32 754 | LGPL-3.0 | [2026-12-24](https://github.com/nautechsystems/nautilus_trader/commits) | vivant |
| [Lean](https://github.com/QuantConnect/Lean) | Moteur événementiel professionnel, usage local par Docker et CLI | Actions, options, futures, forex, crypto (Binance, Bybit, Kraken, IB…) | C# + Python | oui / oui (PaperBrokerage) / oui | 23 160 | Apache-2.0 | [2026-12-24](https://github.com/QuantConnect/Lean/commits) | vivant |
| [vnpy](https://github.com/vnpy/vnpy) | Plateforme complète avec modules, dont un module ML | Surtout Chine (CTP) ; Interactive Brokers à l’étranger | Python | oui / oui (paper_account) / oui | 46 861 | MIT | [2026-12-21](https://github.com/vnpy/vnpy/commits) | vivant |
| [StockSharp](https://github.com/StockSharp/StockSharp) | Bibliothèque, éditeur visuel (Designer) et collecte de données (Hydra) | Crypto, actions, futures, options, forex | C# | oui (test de stratégies) / ? / oui | 11 306 | [propriétaire (code visible, pas open source)](https://github.com/StockSharp/StockSharp/blob/HEAD/LICENSE) | [2026-12-19](https://github.com/StockSharp/StockSharp/commits) | vivant |
| [lumibot](https://github.com/Lumiwealth/lumibot) | Une même classe de stratégie pour tester puis exécuter ; met en avant les agents IA | Actions, options, futures, forex, crypto, marchés prédictifs | Python | oui / oui / oui | 2 350 | GPL-3.0 | [2026-12-23](https://github.com/Lumiwealth/lumibot/commits) | vivant |
| [backtrader](https://github.com/mementum/backtrader) | Backtest événementiel classique, très diffusé | Tout marché avec données ; réel via Interactive Brokers | Python | oui / oui (courtier simulé) / oui, intégrations anciennes | 23 971 | GPL-3.0 | [2023-04-19](https://github.com/mementum/backtrader/commits) | abandonné de fait |
| [vectorbt](https://github.com/polakowo/vectorbt) | Backtest vectorisé, balayage de milliers de paramètres | Tout marché avec données | Python, Numba, Rust en option | oui / ? / ? | 10 290 | [Apache-2.0 + Commons Clause (vente interdite)](https://github.com/polakowo/vectorbt/blob/HEAD/LICENSE.md) | [2026-12-24](https://github.com/polakowo/vectorbt/commits) | vivant |
| [backtesting.py](https://github.com/kernc/backtesting.py) | Backtest simple et rapide à apprendre | Tout instrument avec bougies | Python | oui / ? / ? | 9 475 | AGPL-3.0 | [2026-08-05](https://github.com/kernc/backtesting.py/commits) | ralenti |
| [zipline-reloaded](https://github.com/stefan-jansen/zipline-reloaded) | Suite de Zipline (Quantopian). Maintenance seulement ; les nouveautés vont dans ML4T Backtest | Actions (déduit) | Python | oui / ? / ? | 2 054 | Apache-2.0 | [2026-12-24](https://github.com/stefan-jansen/zipline-reloaded/commits) | vivant (maintenance) |
| [barter-rs](https://github.com/barter-rs/barter-rs) | Briques Rust pour moteurs événementiels | Crypto (flux multi-plateformes) | Rust | oui / oui / oui | 2 409 | MIT | [2026-08-20](https://github.com/barter-rs/barter-rs/commits) | ralenti |
| [rqalpha](https://github.com/ricequant/rqalpha) | Moteur Python extensible | Actions et futures (Chine) | Python | oui / oui / annoncé | 6 954 | [Apache-2.0 si non commercial ; accord requis sinon](https://github.com/ricequant/rqalpha/blob/HEAD/LICENSE) | [2026-12-10](https://github.com/ricequant/rqalpha/commits) | vivant |
| [wondertrader](https://github.com/wondertrader/wondertrader) | Plateforme pour professionnels, moteurs séparés selon la vitesse | Tout type d’actif, surtout Chine (déduit) | C++ (Python via wtpy) | oui / ? / oui | 6 495 | MIT | [2026-09-01](https://github.com/wondertrader/wondertrader/commits) | ralenti |

### 1.3 Market making et arbitrage

| Projet | Ce qu’il fait | Marchés | Technos | Backtest / simulation / réel | Étoiles | Licence | Dernier commit | État |
|---|---|---|---|---|---|---|---|---|
| [hummingbot](https://github.com/hummingbot/hummingbot) | Tenue de marché, arbitrage, exécution. Blocs réutilisables (executors, controllers) | Crypto CEX et DEX, spot et perpétuels | Python | oui (controllers) / oui (paper) / oui | 21 874 | Apache-2.0 | [2026-11-18](https://github.com/hummingbot/hummingbot/commits) | vivant |
| [hftbacktest](https://github.com/nkaz001/hftbacktest) | Backtest haute fréquence : latence et place dans la file d’attente | Crypto ; réel sur Binance Futures et Bybit | Rust + Python | oui / ? / oui, Rust seulement | 5 268 | MIT | [2025-12-23](https://github.com/nkaz001/hftbacktest/commits) | en sommeil |
| [Krypto-trading-bot](https://github.com/ctubio/Krypto-trading-bot) | Tenue de marché à très faible latence, interface web | Crypto spot | C++, SQLite | ? / ? / oui | 3 736 | [ISC](https://github.com/ctubio/Krypto-trading-bot/blob/HEAD/LICENSE) | [2024-12-15](https://github.com/ctubio/Krypto-trading-bot/commits) | abandonné de fait |
| [tribeca](https://github.com/michaelgrosner/tribeca) | Tenue de marché à faible latence, historique | Crypto (Coinbase, HitBTC, OKCoin) | TypeScript, MongoDB | oui / oui (plateforme de test en mémoire) / oui | 4 112 | [ISC](https://github.com/michaelgrosner/tribeca/blob/HEAD/LICENSE.md) | [2018-02-26](https://github.com/michaelgrosner/tribeca/commits) | abandonné de fait |
| [kelp](https://github.com/stellar-deprecated/kelp) | Tenue de marché et copie de carnet d’ordres | Stellar et plateformes centralisées | Go | ? / oui (mode simulation) / oui | 1 119 | [Apache-2.0 modifiée](https://github.com/stellar-deprecated/kelp/blob/HEAD/LICENSE) | [2021-11-26](https://github.com/stellar-deprecated/kelp/commits) | abandonné (archivé) |
| [simple-arbitrage](https://github.com/flashbots/simple-arbitrage) | Exemple pédagogique d’arbitrage on-chain. Ses auteurs le disent « very unlikely to be profitable » | Ethereum (DEX) | TypeScript, Solidity | ? / ? / oui | 2 127 | aucun fichier de licence trouvé | [2021-06-21](https://github.com/flashbots/simple-arbitrage/commits) | abandonné de fait |

### 1.4 Bibliothèques de base

| Projet | Ce qu’il fait | Marchés | Technos | Backtest / simulation / réel | Étoiles | Licence | Dernier commit | État |
|---|---|---|---|---|---|---|---|---|
| [ccxt](https://github.com/ccxt/ccxt) | API unique vers les plateformes : prix, ordres, comptes | Crypto, 100+ plateformes, et marchés prédictifs | JS/TS, Python, C#, PHP, Go, Java, Rust | sans objet / sans objet / envoi d’ordres | 45 362 | MIT | [2026-12-24](https://github.com/ccxt/ccxt/commits) | vivant |
| [cryptofeed](https://github.com/bmoscon/cryptofeed) | Flux temps réel normalisés : transactions, carnets | Crypto | Python | sans objet / sans objet / données | 3 121 | [AGPL-3.0](https://github.com/bmoscon/cryptofeed/blob/HEAD/LICENSE) | [2026-12-23](https://github.com/bmoscon/cryptofeed/commits) | vivant |
| [ta-lib-python](https://github.com/TA-Lib/ta-lib-python) | Indicateurs techniques | Tous | Cython sur C | sans objet / sans objet / calcul | 12 570 | BSD-2-Clause | [2026-12-05](https://github.com/TA-Lib/ta-lib-python/commits) | vivant |
| [ib_async](https://github.com/ib-api-reloaded/ib_async) | Client Interactive Brokers | Actions, options, futures, forex | Python | sans objet / compte papier du courtier / envoi d’ordres | 1 841 | BSD-2-Clause | [2026-12-15](https://github.com/ib-api-reloaded/ib_async/commits) | vivant |

**Attention aux licences.** StockSharp est propriétaire, vectorbt interdit la vente, RQAlpha limite l’usage commercial. Pour Jesse, la simulation et le réel passent par un [module sous licence](https://docs.jesse.trade/docs/livetrade).

### 1.5 Comment les cinq meilleurs sont construits

| | Freqtrade | NautilusTrader | Hummingbot | LEAN | Jesse |
|---|---|---|---|---|---|
| Rythme | Boucle ~5 s | Événements | Tics | Tranches de temps | Pas de temps |
| Style naturel | Bougies crypto | Multi-marchés, exécution fine | Market making, exécution | Multi-actifs | Bougies crypto |
| Glissement au départ | Aucun | Réglable | Aucun vu | Nul, réglable | Aucun trouvé |
| Protection anti-futur | Décalage + outil | Date de clôture | Douteuse | Heure d'émission | Annoncée |
| Risque séparé de la stratégie | En partie | Oui | En partie | Oui | Peu |
| Reprise après panne | Base + bourse | Réconciliation continue | Base + bourse | Lecture du courtier | Non vérifiable |
| Stockage | SQLite | Parquet, Redis, PostgreSQL | SQLite | Fichiers | PostgreSQL |
| Trading réel dans le dépôt | Oui | Oui | Oui | Oui | Non |
| Difficulté (avis) | Faible | Forte | Moyenne | Forte | Faible |

Lecture du code du 2026-12-24, sans exécution. Le doute sur Hummingbot (« Douteuse ») vient de cette lecture et n’a pas été testé.

## 2. Projets IA

| Projet | Fonctionnement | Langage | Étoiles | Licence | Dernier commit |
|---|---|---|---|---|---|
| [TradingAgents](https://github.com/TauricResearch/TradingAgents) | À l'origine, [une équipe d'agents LLM](https://arxiv.org/abs/2412.20138) : analystes, débat haussier/baissier, trader, risque. Le README actuel décrit surtout un terminal de recherche financière | TypeScript | 127 247 | Apache-2.0 | 2026-12-23 |
| [ai-hedge-fund](https://github.com/virattt/ai-hedge-fund) | Démonstration d'un fonds piloté par IA. Le README dit : aucun ordre réel, but éducatif | Python | 65 266 | MIT | 2026-12-08 |
| [Qlib](https://github.com/microsoft/qlib) | Plateforme de recherche : apprentissage supervisé, dynamique de marché, renforcement | Python | 51 392 | MIT | 2026-12-07 |
| [Vibe-Trading](https://github.com/HKUDS/Vibe-Trading) | Agent personnel : backtests, trading fictif, et trading réel dans des limites fixées par l'utilisateur | Python | 43 354 | MIT | 2026-12-24 |
| [AI-Trader](https://github.com/HKUDS/AI-Trader) | Plateforme où des agents IA partagent des signaux et se copient ; trading fictif sur Polymarket | Python | 23 725 | non détectée par GitHub | 2026-12-20 |
| [FinGPT](https://github.com/AI4Finance-Foundation/FinGPT) | Modèles de langage pour la finance. Pas un bot complet | Jupyter Notebook | 21 851 | MIT | 2026-12-15 |
| [FinRL](https://github.com/AI4Finance-Foundation/FinRL) | Agents par renforcement (A2C, DDPG, PPO, SAC, TD3), chaîne entraînement-test-trading | Jupyter Notebook | 17 389 | MIT | 2026-12-15 |
| [RD-Agent](https://github.com/microsoft/RD-Agent) | Agents qui automatisent la recherche et le développement | Python | 15 911 | MIT | 2026-09-23 |
| [nofx](https://github.com/NoFxAiOS/nofx) | Terminal assisté par IA, ordres réels. Le README dit que les stratégies IA sont expérimentales et peuvent perdre | Go | 13 478 | AGPL-3.0 | 2026-12-18 |
| [LLM-Trading-Lab](https://github.com/LuckyOne7777/LLM-Trading-Lab) | ChatGPT gère un petit portefeuille réel de micro-capitalisations | Python | 7 572 | non détectée par GitHub | 2026-06-23 |
| [TensorTrade](https://github.com/tensortrade-org/tensortrade) | Cadre d'apprentissage par renforcement | Python | 7 373 | Apache-2.0 | 2026-02-09 |
| [TradeMaster](https://github.com/TradeMaster-NTU/TradeMaster) | Plateforme par renforcement, peu active | Jupyter Notebook | 3 164 | Apache-2.0 | 2025-06-04 |

FreqAI, le module d’apprentissage de Freqtrade, est compté avec Freqtrade.

### Résultats de bots IA en argent réel

| Essai | Période et échantillon | Résultat | Limites |
|---|---|---|---|
| [Alpha Arena, saison 1](https://forklog.com/en/four-out-of-six-ai-models-suffer-losses-in-trading-tournament/) | 18 octobre - 3 novembre 2025, 6 modèles, 10 000 $ chacun, crypto | 4 sur 6 perdent. Qwen3 Max premier (12 231 $), DeepSeek 10 489 $, Claude Sonnet 4.5 5 799 $, Gemini 2.5 Pro 5 445 $, Grok 4 208 $, GPT-5 4 126 $. Total : 42 298 $ sur 60 000 $, soit −29,5 % (notre calcul) | Un seul tirage, 17 jours. L'ordre peut venir du hasard. Chiffres de l'organisateur nof1, repris par la presse |
| [Alpha Arena, saison 1.5](https://forklog.com/en/ai-model-grok-4-2-triumphs-in-trading-tournament/) | Deux semaines, fin le 5 décembre 2025 environ, quatre épreuves | Grok 4.20 : +12 % en moyenne. Le 8 décembre, c'est le seul modèle encore en gain | Mêmes limites. nof1 écrit que les LLM actuels sont [« shockingly bad »](https://nof1.ai) sur les marchés |
| [DX Terminal Pro et DXAP](https://arxiv.org/abs/2609.05663) | Février-mars 2026 : 3 505 coffres, ETH réel, 21 jours. Juin-août 2026 : 500 à 599 agents sur Hyperliquid | Aucun avantage directionnel. La flotte DXAP n'est pas rentable : 41 % d'allers-retours gagnants, contre 50 % pour des particuliers comparables | Prépublication. Les réglages du système pèsent plus que le texte de la stratégie |
| [ChatGPT, micro-capitalisations](https://github.com/LuckyOne7777/LLM-Trading-Lab/blob/main/Experiments/chatgpt_micro-cap/evaluation/evaluation_report.md) | Six mois, 2025, environ 100 $ de départ | [84,48 $ le 2025-12-26](https://github.com/LuckyOne7777/LLM-Trading-Lab/blob/main/Experiments/chatgpt_micro-cap/csv_files/Daily%20Updates.csv). 46 ventes, la moitié gagnantes, facteur de profit 0,82, perte maximale d'environ 50 % | Un seul compte, très petit. [déclaré par l'auteur] |

## 3. Produits commerciaux

### 3.1 Crypto

| Produit | Ce qu'il fait, stratégies | Technos vues | Prix officiel ce jour | Statistiques publiées | Accès France, lien |
|---|---|---|---|---|---|
| 3Commas | Bots DCA, grid et signal, sur des bourses tierces par clé API ; spot, marge et futures selon la bourse | Pine Script, API (plan Expert) | Starter 20 $, Pro 50 $, Expert 140 $ par mois ; 15 / 38 / 105 $ par mois à l'année | non trouvé | Absent de la liste AMF. [Prix](https://3commas.io/pricing) |
| Cryptohopper | Bot crypto en ligne ; détail non relevé | non relevé | Non vérifié : page fermée aux robots (403). Un moteur de recherche donne 29 / 69 / 129 $ par mois | non trouvé | Absent de la liste AMF. [Page de prix, non lue](https://www.cryptohopper.com/pricing) |
| Pionex | Bourse avec bots intégrés ; détail non relevé | non relevé | Non relevé : le domaine pionex.com ne répond pas depuis ce poste | non trouvé | « Pionew Ireland Limited » est agréée MiCA ; lien avec Pionex rapporté, non vérifié. [Liste AMF](https://www.data.gouv.fr/datasets/liste-blanche-des-prestataires-de-services-sur-crypto-actifs-psca) |
| Bitsgap | Non relevé | non relevé | Non relevé | non trouvé | **Bloqué** : « not available in your country or jurisdiction ». [Page](https://bitsgap.com/pricing) |
| Coinrule | Règles de trading automatiques ; détail non relevé | non relevé | Non relevé | non trouvé | **Bloqué** : pas encore agréé MiCA en France. [Avis officiel](https://not-available.coinrule.fr/) |
| WunderTrading | Bots signal, DCA et grid ; multi-comptes par API | Pine Script (cours proposé), API | Gratuit, puis 19 / 49 / 99 $ (données de la page) ; frais de 0,035 % via Hyperliquid | non trouvé | Absent de la liste AMF. [Prix](https://wundertrading.com/en/pricing) |
| HaasOnline | Bots crypto, backtest (HaasLabs), version cloud ou installée chez soi | HaasScript, MCP pour agents IA | 11,99 / 29,99 / 59,99 / 149,99 $ par mois, payés un an d'avance en crypto (remise de 40 %) | non trouvé | Absent de la liste AMF. [Prix](https://haasonline.com/pricing) |
| Binance (bots intégrés) | Non relevé : pages protégées | non relevé | Non relevé | non trouvé | **Radiée le 2026-07-02** ([liste AMF](https://www.data.gouv.fr/datasets/liste-blanche-des-prestataires-de-services-sur-crypto-actifs-psca)) ; [comptes français clos au 31/12/2026](https://www.solutions-numeriques.com/faute-dagrement-mica-binance-france-cloture-ses-comptes/) |
| Bybit (bots intégrés) | Spot grid, futures grid, DCA, futures martingale, futures combo | non relevé | Non relevé | non trouvé | Bybit EU agréée MiCA depuis le 2025-05-28. [Aide](https://www.bybit.com/en/help-center/article/Introduction-to-Futures-Grid-Bot-on-Bybit) |
| OKX (bots intégrés) | Plusieurs bots et copy trading ; types non relevés | non relevé | Non relevé | non trouvé | Okcoin Europe agréée MiCA depuis le 2025-02-15. [Page Europe](https://www.okx.com/en-eu/trading-bot) |
| KuCoin (bots intégrés) | Bots et copy trading au menu ; types non relevés | non relevé | Non relevé | non trouvé | KuCoin EU agréée MiCA depuis le 2025-11-27. [Aide](https://www.kucoin.com/support/900004982946) |

### 3.2 Actions et multi-marchés

| Produit | Ce qu'il fait, stratégies | Technos vues | Prix officiel ce jour | Statistiques publiées | Lien |
|---|---|---|---|---|---|
| Composer | Stratégies sans code, créées avec l'IA, testées puis exécutées | Éditeur visuel, IA | 0 $ ; Advanced 10 $ par mois ; Pro 32 $ par mois à l'année ; Business 2 000 $ par an | non trouvé | [Prix](https://www.composer.trade/pricing) |
| Trade Ideas | Scanner d'actions US, signaux de l'IA « Holly », backtest OddsMaker, ordres automatiques | Appli Windows et web ; liens E*TRADE, TradeStation, Alpaca | Standard 127 $, Premium 254 $ par mois ; 89 / 178 $ par mois à l'année | Le site montre des gagnants choisis de Holly [déclaré par le vendeur], sans taux global relevé | [Prix](https://www.trade-ideas.com/pricing/) |
| TrendSpider | Analyse technique, tests de stratégies, alertes et bots sans code | Cloud, assistant IA Sidekick | Quatre plans : 43,20 / 45,50 / 54,90 / 68,48 $ par mois payés à l'année, en promotion la première année ; essai 7 jours de 19 à 49 $ | non trouvé | [Prix](https://trendspider.com/pricing/) |
| Alpaca | Courtier par API : actions, ETF, options, crypto ; compte fictif | API de trading | Commission 0 $ ; données avancées 99 $ par mois | Vendeur : 70 Md+ d'appels API par mois, disponibilité 99,99 % [déclaré par le vendeur], décembre 2026 | [API](https://alpaca.markets/trading-api) |
| QuantConnect (cloud) | Recherche, backtest et trading réel ; actions, forex, options, futures, crypto | Moteur LEAN (ouvert, voir 1.2) | Entrée : 1 $ une fois, 10 $ de crédit ; 0,25 $ par backtest gratuit. Plans payants : non relevé | non trouvé | [Niveaux](https://www.quantconnect.com/docs/v2/cloud-platform/organizations/tier-features) |
| Interactive Brokers | Courtier avec API ; pas de stratégie fournie | Socket TCP ; Python, Java, C++, C#, Visual Basic | Page US : 0 $ sur actions US avec IBKR Lite. Tarif France non relevé | non trouvé | [API](https://www.interactivebrokers.com/campus/ibkr-api-page/twsapi-doc/), [frais](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php) |
| TradingView | Graphiques, scripts, alertes ; exécution automatique non vérifiée | Pine Script | 0 € ; Essential 12,95 €, Plus 29,95 € par mois (« special price ») | 100 millions d'utilisateurs [déclaré par le vendeur] | [Prix](https://www.tradingview.com/pricing/) |
| ProRealTime | Logiciel français d'analyse ; trading automatique non vérifié sur page | non relevé | Complete 24 €, Premium 70 € par mois hors TVA (sous-total affiché) | non trouvé | [Prix](https://www.prorealtime.com/en/prices) |
| Capitalise.ai | Stratégies écrites en texte simple, test et automatisation | Texte vers règles | Non relevé | non trouvé | Racheté par Kraken. [Site](https://capitalise.ai/) |

### 3.3 Forex, CFD et copy trading

| Produit | Ce qu'il fait, stratégies | Technos vues | Prix officiel ce jour | Statistiques publiées | Lien |
|---|---|---|---|---|---|
| MetaTrader 5 et Expert Advisors | Robots créés ou achetés, testeur avec optimisation génétique | MQL5, MetaEditor | Prix fixé par chaque vendeur ; exemple vu : 549 $ | Résultats affichés par les vendeurs [déclaré par le vendeur], non repris | [Trading automatique](https://www.metatrader5.com/en/automated-trading), [testeur](https://www.metatrader5.com/en/automated-trading/strategy-tester), [marché](https://www.mql5.com/en/market) |
| cTrader (cBots) | Robots créés ou achetés ; 1 088 produits affichés | C# / .NET et Python | Exemples vus : 39 $, 89 $, 5 000 $ | Un vendeur annonce « Over 90% rate » [déclaré par le vendeur], sans échantillon | [Boutique](https://ctrader.com/bots), [doc](https://help.ctrader.com/ctrader-algo/) |
| eToro CopyTrader | Copie automatique d'investisseurs | Fermé | Dès 200 $ par investisseur copié ; 1 ou 2 $ par ordre sur actions selon la bourse | 55 % des comptes particuliers perdent sur CFD [déclaré par le vendeur] ; ce n'est pas le résultat du copy trading | Agréée MiCA depuis le 2025-03-22. [CopyTrader](https://www.etoro.com/copytrader/), [frais](https://www.etoro.com/trading/fees/) |
| ZuluTrade | Copie de « leaders » | Fermé | Non relevé | « 73 % » d'investisseurs gagnants s'ils copient « correctement » les meilleurs [déclaré par le vendeur], sans période ni échantillon | [Site](https://www.zulutrade.com/) |

### 3.4 Incidents et sanctions

| Date | Fait | Source |
|---|---|---|
| Déc. 2022 | 3Commas confirme la fuite de clés API, secrets et phrases de passe d'utilisateurs. Vols estimés à environ 6 M$ à ce moment | [TechRadar](https://www.techradar.com/news/crypto-platform-3commas-confirms-major-api-breach-fbi-to-investigate) |
| Oct. 2023 | 3Commas : trades non autorisés sur « quelques » comptes, le plus souvent sans double authentification | [Cointelegraph](https://cointelegraph.com/news/3commas-on-alert-user-accounts-hacked) |
| 2023 | Mirror Trading International : faux bot forex. Restitution de 1,73 Md$ et pénalité égale | [CFTC](https://www.cftc.gov/PressRoom/PressReleases/8696-23) |
| Sept. 2024 | eToro paie 1,5 M$ à la SEC et réduit son offre crypto aux États-Unis | [The Block](https://www.theblock.co/amp/post/316119/etoro-settles-with-sec-for-1-5-million-and-agrees-to-significantly-pare-back-its-crypto-arm) |
| Janv. 2025 | KuCoin plaide coupable (transmission d'argent sans licence), plus de 297 M$ | [Claims Journal / Reuters](https://claimsjournal.com/news/national/2025/01/28/328648.htm) |
| Févr. 2025 | L'opérateur d'OKX plaide coupable (règles anti-blanchiment), près de 505 M$ | [AOL / Reuters](https://www.aol.com/news/us-says-okx-crypto-exchange-214256774.html) |
| Mai 2026 | La SEC poursuit Nathan Fuller (Privvy) : 12,3 M$ levés auprès d'environ 150 personnes avec de faux bots d'arbitrage IA | [The Block](https://www.theblock.co/news/regulation/2026-05-30-sec-sues-privvy-founder-over-12-3-million-crypto-scheme-as-ai-bots-turn-out-to-be-neither-403118) |
| Oct. 2026 (article) | La SEC poursuit Cryptoaiml : environ 12,5 M$ pris à plus de 300 particuliers, faux signaux IA | [InvestmentNews](https://www.investmentnews.com/regulation-legal-compliance/fake-signals-frozen-accounts-sec-sues-crypto-ai-platform-over-125m/268436) |

## 4. Ce qui manque

- Prix : Cryptohopper, Pionex, Bitsgap, Coinrule, bots des bourses, Capitalise.ai, ZuluTrade, plans payants de QuantConnect, licence Jesse.
- Accès réel depuis la France : non confirmé pour la plupart des produits commerciaux.
- Site de l’AMF indisponible le jour du relevé, sauf sa liste blanche.
