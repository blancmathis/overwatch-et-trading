# Protocole de l'étude des indices

Écrit le 2026-12-25, **avant** le premier score. Un changement ultérieur se note en bas, avec sa date et sa raison.

## 1. Ce que nous cherchons
1. Après un indice confirmé, le cours monte-t-il plus souvent que d'habitude ?
2. Plusieurs indices ensemble (la confluence) donnent-ils une meilleure probabilité que « d'habitude » ?

« D'habitude » = **la normale** : la part de hausses de la même paire, dans le même régime, sur la même période.

```
 indice confirmé      achat fictif                    mesure
 à la clôture de t -> ouverture de t+1 -> ... -> clôture de t+10 -> hausse ou baisse ?
                                                                    contre la normale
```

## 2. Paires : règle de choix
- Source : archives publiques Binance au comptant, paires en USDT, mortes et retirées comprises.
- Chaque 1er janvier, de 2018 à 2026, nous classons toutes les paires alors cotées selon leur volume en USDT de décembre précédent. Les K premières entrent.
- K est le plus petit nombre qui donne au moins 30 paires au total. Le volume seul compte. Aucun gain n'est regardé.
- Exclus : monnaies stables, monnaies d'État, or, copies d'une autre crypto, jetons à levier.
- Une paire compte **à partir de son 1er janvier d'entrée**, jamais avant : son succès passé explique sa sélection. Elle reste ensuite jusqu'à sa mort ou jusqu'à la fin.
- FTT et LUNA sont demandées par le contrat. Si la règle ne les prend pas, elles sont ajoutées au 1er janvier qui suit leur cotation et marquées « imposée ». Ce choix connaît la suite : les verdicts sont aussi donnés sans les paires imposées.
- Fin des données : 2026-11-30 (dernier mois complet).

## 3. Bougies
- Jour (étude principale) et 4 h (étude secondaire). Heure UTC.
- Un trou de plus de 3 jours coupe la série. Rien ne traverse la coupure : ni indicateur, ni rendement (LUNA a changé de jeton ainsi).
- Il faut 60 jours d'historique dans la série avant de compter une bougie.
- Si la série meurt avant l'horizon, le rendement s'arrête à la dernière clôture. La ligne est **gardée** : la retirer cacherait les pertes. Si ce sont les données de l'étude qui s'arrêtent, la ligne est retirée.

## 4. Mesure d'un indice
- Un évènement = la date où l'indice devient confirmé. Achat à l'ouverture suivante, valeur à la clôture 5, 10 et 20 jours après le signal. Sans frais ; un aller-retour coûte environ 0,7 %.
- **Horizon principal : 10 jours. Mesure principale : part de hausses.** Le reste est secondaire.
- Écart = part de hausses après l'indice − normale moyenne des mêmes évènements.
- Second critère : rendement moyen, plafonné à +100 %, moins sa normale.
- Régimes : haussier, baissier, stagnant, et tous ensemble.

## 5. Périodes
| Période | Dates | Rôle |
|---|---|---|
| Apprentissage | 2018-01-01 → 2022-08-11 | trouver des candidats |
| Contrôle 1 | 2022-08-12 → 2024-09-30 | confirmer |
| Contrôle 2 | 2024-10-01 → 2026-11-30 | confirmer encore |

- Un évènement dont la fenêtre de 20 jours dépasse la fin de sa période est retiré.
- **Attention : 2022-08 → 2026 a déjà été vu pour BTC et ETH** (versions A à D). Pour ces deux paires, ce n'est pas un vrai contrôle. Les verdicts sont donc aussi donnés sans BTC ni ETH. Pour les autres paires, elles bougent avec BTC : le contrôle est plus propre, pas vierge.

## 6. Incertitude
- Les paires bougent ensemble et les fenêtres se chevauchent. Nous tirons des **blocs de 40 jours de calendrier**, toutes paires ensemble (2 000 tirages), et non des lignes.
- L'écart est linéarisé (contribution de chaque jour, normale comprise), puis rééchantillonné. Intervalle à 95 % et valeur p : loi de Student, degrés de liberté = blocs contenant un évènement − 1.
- Tests multiples : Benjamini-Hochberg à 10 % sur **tous** les tests d'apprentissage à la fois (types × régimes × horizons × 2 mesures × 2 unités).
- Vérification du procédé : nous décalons le calendrier des indices au hasard (200 fois). Il ne doit presque plus rien rester.

## 7. Verdicts (horizon 10 jours, part de hausses)
1. **trop_peu** : moins de 80 évènements en apprentissage ou 40 en contrôle, ou moins de 12 mois distincts en apprentissage ou 8 en contrôle.
2. Un indice est **candidat** si son q de Benjamini-Hochberg est ≤ 10 % en apprentissage.
3. Un candidat est **confirmé** si, sur les deux contrôles réunis : même signe, écart d'au moins 2 points, q ≤ 5 % (unilatéral, Benjamini-Hochberg entre candidats) ; et même signe dans chaque contrôle.
4. Confirmé dans le sens annoncé : **utile**. Confirmé en sens contraire : **trompeur**. Indice sans sens annoncé et confirmé : **utile**, le signe de l'écart donne le sens.
5. Tout le reste : **neutre**. Neutre veut dire « pas de preuve », pas « preuve d'absence » ; l'effet minimal détectable est donné.

Les chiffres de `preuves.json` viennent des **contrôles**, car ceux de l'apprentissage sont embellis par le tri.

## 8. Confluence
- Une ligne = une paire et un jour. Cible : hausse à 10 jours (même définition).
- Entrées : contexte (tendance, volatilité, volume, marché) et indices actifs. Un indice s'éteint en ligne droite sur 10 jours. Un type vu moins de 30 fois dans le passé disponible est ignoré ce trimestre-là.
- Normale connue ce jour-là : part de hausses passée de la paire dans ce régime, ramenée vers celle du régime avec un poids de 200 jours.
- Modèle 1 : régression logistique avec pénalité quadratique, qui part de la normale. Pénalité forte = retour exact à la normale. Elle est choisie parmi 100, 1 000, 10 000, 100 000, 1 000 000 sur la dernière année du passé disponible.
- Modèle 2 : arbres boostés, réglages fixes (profondeur 3, 150 arbres, pas 0,03, feuilles d'au moins 500 lignes). Aucun réglage après lecture des scores.
- Apprentissage glissant : premier test 2020-01-01, réapprentissage chaque trimestre sur tout le passé. **Purge** : les 10 derniers jours, dont le résultat n'est pas connu. **Embargo** : 10 jours de plus.
- Mesures : Brier (principale), AUC, calibration. Intervalles par blocs de 40 jours. Période jugée : les deux contrôles réunis.
- Le modèle **bat la normale** si l'intervalle à 95 % de son gain de Brier est entièrement au-dessus de zéro contre la normale **et** contre la simple part de hausses passée de toutes les paires.
- Placebo : résultats mélangés par blocs de 40 jours, toutes paires ensemble, puis tout est réappris (40 fois pour la régression, 10 fois pour les arbres). Le gain doit disparaître.

## 9. Ce que l'étude ne peut pas dire
- Un écart prouvé n'est pas un gain net : frais, glissement et taille des ordres restent à tester.
- Les archives viennent d'une seule bourse.
- Le choix des types d'indices vient de gens qui connaissent le passé.

## 10. Course avec le vrai moteur (T-013)
Écrit le 2026-12-25, **avant** de lancer l'étude avec `analyse/`.

- Rien ne change dans les parties 1 à 8 : mêmes paires, périodes, seuils, verdicts et placebos. Seul le détecteur change.
- Le moteur a été dessiné sans regarder un seul résultat d'indice. Ses seuils viennent des définitions classiques.
- Il reçoit les bougies du BTC (`reference`), coupées à la même date que la paire. Sans bougies 4 h en plus : l'accord des unités se limite à la semaine et au jour (à la semaine, au jour et à 4 h pour l'étude en 4 h).
- Seuls les évènements `confirmee` comptent. Une forme encore en formation ne compte pas.
- Environ 177 types × 4 régimes × 3 horizons × 2 mesures × 2 unités : des milliers de tests. Ils passent **tous ensemble** dans la même correction. Un effet doit donc être plus net qu'avec 11 indices pour être vu.
- **2022-2026 est déjà lu** : par les versions A à D pour BTC et ETH, puis par le détecteur provisoire pour toutes les paires. Un indice « confirmé » ici reste donc **à vérifier en direct** avant d'être cru.

## 11. Force du mouvement
Écrit le 2026-12-25, **avant** le premier score. Question : à défaut du sens, l'amplitude des 10 prochains jours se prévoit-elle ?

**Cibles**, bougies jour, sur les bougies t+1 à t+10 :
- principale, l'**écart-type** : racine de la somme des carrés des 10 rendements logarithmiques quotidiens ;
- secondaire, l'**étendue** : logarithme de (plus haut / plus bas).
- Série morte avant 10 jours : gardée s'il reste au moins 5 bougies, écart-type ramené à 10 jours. Plancher : 0,1 %.

**Références à battre** (en logarithme, chacune remise au bon niveau par une constante apprise sur le passé) :
1. l'habitude : moyenne passée de la paire, ramenée vers celle de toutes les paires avec un poids de 200 jours ;
2. la volatilité des 20 derniers jours ;
3. la moyenne mobile exponentielle des carrés, λ = 0,94 (valeur usuelle, non réglée).

**Modèle HAR** : régression linéaire du logarithme de la cible sur quatre mesures passées en logarithme : amplitude du jour (haut-bas, Parkinson), volatilité à 5, 20 et 100 jours. Un seul modèle pour toutes les paires. Aucun réglage.

**Modèle élargi**, question secondaire : les indices du moteur aident-ils ? Il part du HAR et corrige son erreur avec la volatilité du BTC et les indices actifs. Pénalité quadratique choisie comme en partie 8 ; pénalité forte = retour au HAR. Il ne sert pas au cerveau, quel que soit son score.

**Apprentissage** : glissant, comme en partie 8 (premier test 2020-01-01, chaque trimestre, purge de 10 jours, embargo de 10 jours).

**Mesure principale** : erreur quadratique sur le logarithme, aux deux contrôles réunis, blocs de 40 jours. Secondaires : QLIKE (chaque prévision remise au bon niveau sur le passé), par année, BTC et ETH seuls, sans BTC ni ETH.

**Verdict.** Le HAR **bat les références** si l'intervalle à 95 % de son gain est entier au-dessus de zéro contre les trois, sur la cible principale. S'il ne bat pas la troisième, le cerveau utilise la troisième, plus simple. L'étendue a son propre verdict, donné à part.

**Placebo** : cibles mélangées par blocs de 40 jours, toutes paires ensemble, tout réappris, 40 fois. Il se lit contre l'**habitude** : une fois les cibles mélangées, la volatilité récente n'est plus une référence juste. Le gain doit disparaître.

**Intervalle** : quantiles 10 % et 90 % des erreurs passées, soit 8 cas sur 10. Il est jugé bon si 75 à 85 % des cas de contrôle tombent dedans. Nous donnons aussi la part des cours finaux à moins d'une et de deux fois l'écart-type prévu.

**Rang** : place de la prévision parmi celles des 365 derniers jours de la même paire, avec le même modèle. Moins de 25 % : calme. Plus de 75 % : agité. Sinon : normal. Il faut 100 jours. Contrôle : l'amplitude réelle, rapportée à l'habitude, doit monter de calme à agité.

## 12. Rejouer le passé sans tricher
Pour le cerveau (T-014). Écrit le 2026-12-25, avant tout score.

- **Prévisions** : au jour t, le modèle du trimestre de t, appris 20 jours avant le début du trimestre ou plus tôt. Rien avant 2020-01-01.
- **Preuves datées** : arrêtées au début de chaque trimestre T, et à la fin des données. Le passé connu (2018-01-01 → T − 1) est coupé dans les **mêmes proportions** que la partie 5 : 1 684 jours d'apprentissage, 781 de contrôle 1 et 791 de contrôle 2 sur 3 256. Mêmes seuils, même correction. À la fin des données, c'est exactement l'étude principale.
- **« Bat la normale » au jour t** : même règle qu'en parties 8 et 11, sur la part « contrôle » du passé connu à T, avec les seules prévisions glissantes dont le résultat est connu. Il faut au moins 365 jours jugés ; sinon la réponse est non.
- Regarder une preuve à chaque trimestre donne au hasard plusieurs chances de briller. Un verdict qui n'apparaît qu'à un trimestre ne vaut rien.

## Changements
- 2026-12-25, avant tout score, après lecture des volumes seuls : K = 9, soit 30 paires. LUNA passe la règle (2022). FTT ne la passe pas : imposée au 2020-01-01. Détail dans `univers.json`.
- 2026-12-25, avant tout score : seuil de 30 évènements pour qu'un type entre dans le modèle.
- 2026-12-25, après la première lecture : aucun seuil ni verdict changé. Présentation seulement : l'intervalle d'un `trop_peu` devient vide.
- 2026-12-25, T-013, avant tout score du vrai moteur : ajout des parties 10, 11 et 12. Les parties 1 à 9 ne changent pas.
- 2026-12-25, T-013, après lecture des scores : aucun seuil, modèle ni verdict changé. Ajouts de présentation : l'image des preuves montre d'abord les indices qui ont assez de cas ; la fiche du cerveau donne aussi la valeur de l'EWMA (`ewma_pct`), car le HAR ne la bat pas sur BTC et ETH seuls.
