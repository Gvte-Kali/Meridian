# Performance observée

Analyses conserve des relevés déclaratifs distincts des soldes et du registre de titres. Entrer le portefeuille complet en euros, espèces comprises, net de frais et dividendes inclus. Une correction de même date conserve les versions et utilise la dernière. La première valeur est le capital initial. Les autres relevés doivent couvrir chaque flux externe, valorisation immédiatement après flux. Les opérations internes au portefeuille ne sont pas des apports. Un flux omis fausse les résultats.

Pour chaque intervalle, le facteur net est (valeur finale − flux externe signé de fin) / valeur initiale. Le TWR est le produit des facteurs moins un. Pour le TWR avant frais, ajouter les frais déclarés au numérateur de chaque période. Sans montant de frais sur chaque intervalle, il reste indisponible. Les dividendes ne sont jamais ajoutés une deuxième fois. Le profit net est la dernière valeur moins la première et moins la somme des flux.

Le XIRR annualisé résout la somme des flux investisseur actualisés à zéro, convention jours réels / 365. Capital initial et apports négatifs, retraits positifs et liquidation fictive à la dernière valeur. Dichotomie sur 1 + taux entre 0,000001 et 1001, seulement pour un changement de signe et une racine encadrée. Une base nulle en cours de série empêche le calcul de l’ensemble des ratios.

Repli maximal sur la série chaînée divisée par son maximum courant moins un. Volatilité par intervalle égale à l’écart-type échantillonnal sur au moins deux rendements espacés du même nombre de jours. Pas d’annualisation implicite. Benchmark égal au rapport des niveaux final et initial moins un. Performance réelle égale au facteur TWR divisé par le rapport des indices de prix moins un. Utiliser des séries cohérentes. Taux arrondis au centième de point, demi au supérieur en valeur absolue. Ces mesures décrivent la période observée.

## Allocation

Les titres valorisés du profil sont regroupés par ISIN, même si plusieurs portefeuilles les détiennent. Chaque poids divise la valeur connue par la somme valorisée. Un cours absent est signalé, sans valorisation au PRU. Les cibles en pourcentage restent mémorisées par profil et ISIN. Seuls les titres présents et valorisés participent au total des cibles. Le pays ne décrit pas les composants sous-jacents des ETF. Aucune composition de fonds ou exposition de change n’est supposée.

## Simulation par apport

Cibles des titres détenus totalisant 100 %, aucune valorisation absente. Déficit par titre égal au maximum entre zéro et la valeur cible après apport moins la valeur actuelle. Le plafond de chaque achat est proportionnel au déficit, arrondi vers le bas au centime. Retirer les frais fixes déclarés avant de diviser par le prix. Arrondir la quantité vers le bas à l’unité ou à dix décimales si les fractions sont cochées. Arrondir le coût vers le haut au centime. Aucun frais si quantité nulle. Le reliquat reste liquide sans redistribution. Le poids final est calculé sur les titres seuls. Cette méthode indicative ne garantit pas une répartition optimale. Elle ne modifie aucune position.

## Simulations

Simulations compare trois taux annuels saisis, y compris des hypothèses négatives. Le moteur de projection existant applique chaque mois le facteur (1 + taux annuel) à la puissance 1/12 puis le versement mensuel. La valeur réelle divise le capital final par (1 + inflation) à la puissance du nombre d’années. Scénarios indépendants du portefeuille, sans promesse de résultat. Le simulateur public reste autonome.

## Évolution du patrimoine et attribution

Le nuage de points est ordonné par saisie, pour les 50 derniers relevés disponibles toutes devises confondues. Une devise nécessite au moins deux valeurs. Un cercle vide signale une valorisation partielle. L’écart entre les deux derniers nets connus n’est pas assimilé à un gain.

La ventilation du portefeuille reprend ses relevés déclarés, en utilisant la dernière correction pour chaque date. Le premier relevé établit la base. Pour les suivants, le résultat hors flux est la variation des valeurs nettes moins les apports plus les retraits. Cette ventilation n’est pas additionnée au niveau du patrimoine. Une opération entre deux enveloppes peut être un flux pour chacune sans être un nouvel apport global.

## Positions manuelles, devises et titres entiers

Depuis une position PEA ou CTO, choisir Titres entiers uniquement pour bloquer les fractions sur les saisies ultérieures. Un solde déjà fractionnaire empêche cette activation. Pour saisir un coût moyen ou une opération étrangère, indiquer le prix dans sa devise d’origine, le nombre d’euros par unité de devise, la date et la source du taux. Ne saisir aucune référence personnelle dans la source. La conversion unitaire est arrondie à dix décimales au plus proche, demi au supérieur. Les frais séparés restent en EUR. Les conversions sont conservées dans la position. La date du taux ne réordonne pas les mouvements. Les cours de référence et le registre courtier restent en EUR, sans taux implicite.

Division ou regroupement applique la quantité actuelle × nouveaux / anciens à une position manuelle, à capital investi inchangé. Le PRU est recalculé. N’utiliser que si aucun mouvement postérieur n’a été enregistré. La quantité doit être représentable à dix décimales, sans soulte ni changement d’ISIN. Une seule opération par date et par position. Reporter l’opération séparément sur chaque position concernée. Les clôtures antérieures et les cours saisis avant ajustement sont écartés. Un cours manuel partagé par ISIN affecte également les autres positions. Les lots CSV, paliers de vente et séries de marché ne sont jamais réécrits.
