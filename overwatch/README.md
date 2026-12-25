# L’Album des héros

Un coach pour Overwatch, en français. Il t’aide à choisir ton héros et à bien le jouer.

Site de fans, non affilié à Blizzard Entertainment.

![Page d’accueil](captures/accueil.jpg)

## Ouvrir le site
1. Télécharge le dossier complet. Si tu as un fichier `.zip`, décompresse-le d’abord. Sous Windows : clic droit, puis « Extraire tout ».
2. Ouvre le dossier et double-clique sur `index.html`. Le site s’ouvre dans ton navigateur, sous Windows, Mac ou Linux.

Il n’y a rien à installer. Une connexion Internet est utile : les images et les vidéos viennent d’Internet.

## Ce que fait le site
- **Match** : indique ta carte, ton rang et les héros en jeu. Le site propose cinq héros, des bannissements et des conseils.
- **Héros** : une fiche pour chacun des 55 héros. Capacités, vidéos, atouts, plan de jeu, erreurs à éviter.
- **Duels** : choisis deux héros et lis quoi faire de chaque côté.
- **Cartes** : les 31 cartes, avec les héros qui y gagnent le plus.

Ton rang et tes héros favoris restent dans ton navigateur. Le site n’envoie rien sur toi.

![Fiche d’un héros](captures/fiche-ana.jpg)

## D’où viennent les informations
- [Statistiques de Blizzard](https://overwatch.blizzard.com/fr-fr/rates/) : taux de victoire, de sélection et de bannissement.
- [OverFast API](https://overfast-api.tekrop.fr) : héros, textes des capacités, images et vidéos de Blizzard.
- [Wiki Overwatch](https://overwatch.fandom.com) sur Fandom : chiffres des capacités, triés et traduits. Licence [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/deed.fr).
- [overwatchmaps.gg](https://overwatchmaps.gg) et le wiki : description des cartes.
- Les conseils sont des avis écrits pour ce site.

La page « Sources et méthode » donne les dates des relevés et le calcul du score.

Overwatch, ses héros, ses images et ses vidéos appartiennent à Blizzard Entertainment. Les polices sont sous licence SIL Open Font ; les textes des licences sont dans `polices/`.

## Ce que cette version n’a pas
Cette version publique n’a ni notes de duel, ni synergies entre héros, ni atouts les plus choisis, car Counterwatch réserve ses données à un usage personnel et OWPerks refuse les relevés automatiques.

## Pour modifier le site
Il faut [Node.js](https://nodejs.org). Lance ces commandes dans le dossier du site :
- `node outils/construire.mjs` : reconstruit les données après un changement dans `data/editorial`.
- `node outils/actualiser.mjs` : relit les sources, puis reconstruit. Avec `--voir`, il montre les changements sans rien écrire.
- `node outils/tests.mjs` : vérifie le calcul et les données.
- `node outils/tests-gestes.mjs` et `node outils/verifier-pages.mjs` : ouvrent les pages dans un navigateur de test. Ils ont besoin de Playwright.
