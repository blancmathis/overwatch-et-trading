# Règles des bots E et F

Fixées à l'avance, copiées ici **avant le premier backtest**. Elles ne changent plus après lecture des résultats.

## Communes
- BTC et ETH au comptant, moitié du portefeuille chacune, 2 000 USDT fictifs.
- Signal à la clôture, ordre à l'ouverture suivante. Stop -20 %. Coût 0,35 % par ordre.
- **Taille (E et F)** : part = min(1 ; 40 % / volatilité annuelle).
- Volatilité : EWMA des carrés des rendements log quotidiens, lambda 0,94, × racine(365).
- Rééquilibrer seulement si l'écart entre part voulue et part tenue est d'au moins 0,20.
- Source EWMA : choisie après lecture des scores de force (le HAR ne la bat pas sur BTC et ETH), avant tout backtest de stratégie.

## E, Prudent
Direction de la version A : clôture contre moyenne 200 jours. Taille ci-dessus.

## F, Trader graphique
- Pour chaque famille : s = (somme sens × force) / (somme force) × min(1, somme force), sur les observations confirmées et actives de sens non nul.
- Poids : tendance 3, structure 3, niveau 2, ligne 2, figure 2, unites 2, elan 1, volume 1, bougie 1, relatif 1 ; volatilite 0.
- score = somme(poids × s) / 18.
- Entrée si score >= +0,25. Sortie si score <= 0.
- Avis : hausse si score >= +0,25, baisse si score <= -0,25, sinon partagé.

## Critère
Un bot est « meilleur que A » si, sur 2018-04 → 2022-08 **et** 2022-08 → 2026-12, sa perte maximale est plus faible et son rapport gain annuel / perte maximale plus élevé. Sinon, le dire. Les deux périodes sont déjà vues.

## Précisions choisies par l'agent, aussi avant tout backtest
- **Moitié chacune** : chaque crypto a sa propre poche, 1 000 USDT au départ. Une poche ne prête rien à l'autre. La part, de 0 à 1, se mesure dans la poche.
- **Part tenue** : valeur de la position à la clôture, divisée par 99 % de la poche. Le 1 % qui reste paie les frais, comme pour A.
- **Stop** : 20 % sous le prix d'achat moyen. Un renfort plus cher le remonte, il ne redescend jamais (règle de Freqtrade).
  - Correction du 2026-12-25 : ce texte disait « 20 % sous le premier prix d'achat, un renfort ne le déplace pas ». C'était une description fausse, pas un autre réglage. Freqtrade a toujours fait ce qui est écrit maintenant. Aucun ordre et aucun chiffre de TABLEAU.md ne change.
- **Historique** : le moteur lit tout depuis le 2017-08-17, en test, en direct et dans les films. Des bougies en moins changent le score.
- **Unités** : semaine et jour. Pas de bougies 4 h, comme dans l'étude.
- **BTC** : la famille « relatif » est vide, car le BTC ne se compare pas à lui-même. Le diviseur reste 18.
- **Gain annuel** : (valeur finale / 2 000) puissance (365,25 / jours) - 1. Perte maximale : aux clôtures.
- A garde ses propres règles et son code : tout investi, sans rééquilibrage.
