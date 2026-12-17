---
title: Guide technique — Configuration
layout: default
nav_exclude: true
search_exclude: true
permalink: /configuration/technique/
---
# Configuration

## OpenFIGI (gratuit, clé facultative)

1. Ouvrir [OpenFIGI — créer un compte](https://www.openfigi.com/user/signup).
2. Créer le compte et suivre les indications de validation éventuelles.
3. Se connecter sur [OpenFIGI](https://www.openfigi.com/user/login), puis ouvrir la page Account.
4. Créer ou consulter la clé API depuis cette page.
5. Dans Meridian, ouvrir Profils et paramètres → Sources de données.
6. Coller la clé dans le champ OpenFIGI, puis enregistrer. Laisser vide pour conserver la configuration existante ; cocher Supprimer pour revenir au mode sans clé.
7. Ouvrir Instruments et cliquer sur Synchroniser. Actualiser la page pour suivre le résultat.

L'API v3 est gratuite : 25 requêtes/minute et 10 ISIN/requête sans clé ; 250 requêtes/minute et 100 ISIN/requête avec clé. Meridian applique des limites plus conservatrices. Les correspondances multiples restent consultables et doivent être validées avant de choisir une cotation. Les données sont conservées dans SQLite. Aucun cours ni logo n'est fourni par OpenFIGI.

[Documentation officielle](https://www.openfigi.com/api/documentation).

## Cours horaires (facultatif)

OpenFIGI ne fournit pas de prix. Le connecteur expérimental Twelve Data est distinct et exige sa propre clé. Créer un compte sur [Twelve Data](https://twelvedata.com/), consulter les conditions et la couverture de l'offre gratuite avant activation. La couverture des instruments européens et les droits d'usage ne sont pas garantis. Ne souscrire aucun abonnement pour Meridian.

Dans Sources de données, enregistrer la clé Twelve Data, activer les cours horaires uniquement si l'offre autorise cet usage privé. Dans Instruments, pour chaque instrument, saisir le ticker et le code MIC de la cotation EUR vérifiée. Le serveur tente une collecte toutes les heures, même sans navigateur ouvert. Il ne convertit pas une devise étrangère et conserve le dernier cours en cas d'échec. Le budget local est de 700 tentatives/jour, avec espacement des requêtes. Les limites réelles du fournisseur peuvent être inférieures. Le cours manuel reste disponible sans clé. Le timestamp est celui du fournisseur, pas l'heure de collecte. Ne pas partager les données de cours externes si la licence ne l'autorise pas.

Les clés restent côté serveur dans la base active, en clair comme les autres paramètres privés, et sont incluses dans les sauvegardes chiffrées. Ne jamais les publier ni les envoyer dans une conversation.

## Logos

OpenFIGI ne fournit pas de logos. Leur récupération automatique et les licences des images restent à traiter.

Le référentiel recherche automatiquement les instruments inconnus au démarrage et après import, puis réactualise les entrées de plus de 30 jours. Les échecs sont espacés d'au moins 15 minutes en mode automatique. Les cotations de prix restent à confirmer ; le ticker affiché n'est pas une validation de place.

Un ISIN peut renvoyer de nombreuses cotations OpenFIGI. Meridian rapproche les libellés lorsque la classe de titre est commune, et ne déduit pas la place de cotation du seul ticker. Le cache est retraité au démarrage sans requête supplémentaire. Les filtres EUR/MIC de l'API peuvent servir à une future sélection de cotation vérifiée.

### Identités Trade Republic et logos
Réimporter le CSV puis valider même si aucune nouvelle transaction n'est détectée : les noms fournis par le courtier enrichissent le référentiel sans changer les UUID. Dans Instruments, importer un logo PNG ou WebP (512 Kio maximum) dont vous disposez légalement. Il est conservé dans SQLite et servi localement. Aucun téléchargement automatique de logos à ce stade. Dans Transactions et imports, Réinitialiser les imports supprime uniquement les lots du profil actif après confirmation SUPPRIMER ; sauvegarder avant cette opération.

## Résolution EUR et logos automatiques
Meridian recherche les ISIN exacts sur Xetra, Euronext et d'autres places EUR de référence, sans clé obligatoire. Une référence OpenFIGI n'est pas une cotation de cours vérifiée chez Twelve Data. Les logos sont cherchés par ISIN exact dans Wikidata et mis en cache si Commons fournit un PNG/WebP de domaine public ou CC0. Les logos manuels restent prioritaires. Yahoo Finance n'est pas activé : ses conditions exigent une permission préalable pour la collecte automatisée. Le cours horaire Twelve Data reste facultatif avec clé et le cours manuel reste disponible.

Le moteur EUR explore aussi les places allemandes supplémentaires. Les logos peuvent être associés à l'émetteur d'un ETF reconnu par son préfixe et sa classe d'actif ; cette association est affichée. Pour une action, l'ISIN Wikidata reste obligatoire. La couverture des logos n'est pas garantie. Les résultats négatifs sont mis en cache et une synchronisation complète permet de les retenter. Les cours restent distincts des références EUR.

### Logos — catalogue de marques
Le moteur essaie des associations de marques connues vers des fichiers Commons avant Wikidata. Les noms de fichier sont des candidats, pas des garanties. Licence et provenance restent vérifiées, avec attribution et lien de licence pour CC BY/CC BY-SA. Les marques restent protégées par leurs règles propres ; usage informatif privé uniquement. Le cache conserve les logos manuels et les références EUR existantes. Aucun fournisseur payant ajouté.

## Logo.dev (offre Community)
1. Créer un compte gratuit sur https://www.logo.dev/ et conserver l'offre Community, sans achat de crédits ni paiement à l'usage.
2. Ouvrir https://www.logo.dev/dashboard/api-keys et copier la **Secret key** (`sk_…`), pas la clé publique `pk_…`.
3. Dans Meridian : Profils et paramètres → Sources de données → Logo.dev → Enregistrer la clé. La clé reste dans SQLite côté serveur ; protéger les sauvegardes. Ne jamais la publier.
4. Cliquer sur Rechercher les logos manquants si nécessaire. Les ETF utilisent une icône locale ; les actions sont recherchées par ISIN exact via l'API REST de téléchargement autorisée pour l'auto-hébergement. Aucun téléchargement massif depuis le CDN. Plafond local de 80 tentatives par mois, sans garantie du quota restant du compte. Les logos existants sont conservés.
Documentation : https://www.logo.dev/docs/platform/self-hosting ; https://www.logo.dev/docs/platform/api-keys ; https://www.logo.dev/pricing . Les marques restent la propriété de leurs titulaires.

### Portefeuille et simulateur
Le prix moyen des achats est pondéré par les quantités de tous les achats CSV, hors frais ; le PRU restant inclut les frais. La clôture précédente provient du champ previous_close du fournisseur (relative à sa séance de référence), ou d'une saisie manuelle datée ; aucune donnée n'est inventée. Le simulateur vise un bénéfice avant impôt mais après frais ; PFU CTO 2026 de 31,4 %, vente interne PEA sans imposition immédiate, hors retrait. Références : https://www.impots.gouv.fr/particulier/questions/jai-realise-une-plus-value-mobiliere-comment-est-elle-imposee et https://www.impots.gouv.fr/particulier/questions/jai-un-plan-depargne-en-actions-pea-les-retraits-sont-ils-imposables .

### Clôtures quotidiennes EODHD
Créer un compte gratuit personnel sur https://eodhd.com/ ; copier le jeton du tableau de bord. Dans Sources de données, saisir la clé EODHD puis activer les clôtures. Aucun abonnement payant. Recherche exacte ISIN et EUR via https://eodhd.com/financial-apis/search-api-for-stocks-etfs-mutual-funds ; historique quotidien non ajusté, dernière séance antérieure à la date locale. À 7 h Paris, rattrapage si démarrage plus tard. 20 appels par jour UTC (recherche + prix), mutualisés entre profils ; le premier jour peut nécessiter deux appels par instrument. Les références déjà résolues sont prioritaires. Le camembert exclut compte courant, autres enveloppes et espèces non certifiées. Pas de pourcentages si valorisation incomplète. Marge de simulation par défaut 0,50 € avant impôt sur la transaction ; arrondi indicatif au centime.

### Épargne incomplète et transferts
Le dashboard propose un solde Livret A manuel (prioritaire) ou une estimation des flux nets par association explicite des transferts CSV existants. Un réimport sans doublon enrichit les indices de destination ; aucune affectation sur le seul montant. Le solde initial et les intérêts ne sont pas déduits. Les titres sans cours sont estimés au PRU dans les graphiques uniquement. Les pourcentages partiels excluent les données inconnues. L'objectif de simulation peut être avant ou après impôt ; vente PEA interne sans impôt immédiat.

### Navigation patrimoine
Mon patrimoine → Dashboard → Épargne affiche la répartition des portefeuilles d'épargne ; chaque portefeuille possède son onglet propre, son résumé et ses positions dépliables. Les comptes courants sont séparés. Les filtres des transactions affichent des libellés français et un sens entrant/sortant ; les codes CSV restent inchangés.

### Camemberts et simulation
Cliquer sur une ligne de la légende ou sur une part met en évidence la sélection ; cliquer de nouveau, Échap ou Réinitialiser la retire. Les logos proviennent du cache existant. Le simulateur ouvre une page dédiée à la position choisie ou à la simulation libre, avec retour à la liste. Les résultats proposent la copie du prix cible et de la quantité (notation française). Aucun ordre transmis ; anciens paliers conservés à /revente, hors navigation principale.

Le simulateur ne présente que le résultat de l’objectif choisi ; le tableau des objectifs de rendement prédéfinis a été retiré. Modifier le bénéfice souhaité pour comparer un autre scénario.

## Configuration rapide des API
Dans Meridian, ouvrir Profils et paramètres → Sources de données. Les clés ne sont jamais réaffichées. Un champ vide conserve la clé. Les dix derniers appels sont visibles sous chaque fournisseur, sans clé ni corps de réponse.

### OpenFIGI
1. Facultatif : créer un compte sur https://www.openfigi.com/ et récupérer la clé dans le compte.
2. Coller dans OpenFIGI et enregistrer. Sans clé, l’identification fonctionne avec les limites anonymes.

### EODHD
1. Créer un compte gratuit sur https://eodhd.com/ ; copier le jeton API du tableau de bord.
2. Coller dans EODHD, cocher Activer, choisir l’heure (07:00 par défaut), enregistrer. Ne souscrire aucun abonnement.
3. Le bouton Actualiser les clôtures manquantes permet une reprise manuelle dans le quota. Une actualisation automatique par jour, rattrapée après démarrage.

### Logo.dev
1. Ouvrir https://www.logo.dev/dashboard/api-keys avec un compte gratuit Community.
2. Copier la clé secrète sk_ et enregistrer dans Meridian. Ne pas activer de paiement.
3. Les nouveaux actifs déclenchent une recherche lors de la validation du CSV. Les logos conservés et les échecs déjà traités ne sont pas redemandés automatiquement. Réessayer manuellement si nécessaire.

### Twelve Data
1. Facultatif : créer un compte gratuit sur https://twelvedata.com/ puis copier la clé du tableau de bord.
2. Coller la clé, activer seulement si les marchés et l’usage sont couverts par l’offre, choisir l’heure et enregistrer. EODHD prioritaire ; les cotations doivent être confirmées dans Instruments.

## Projection d’épargne
Mon patrimoine → Projection d’épargne. Saisir la durée, l’inflation (0 % pour neutraliser), puis le capital initial, le versement mensuel et le rendement annuel effectif de chaque portefeuille. Le bouton exemple remplit des données fictives sans modifier le patrimoine. Le graphique compare les apports, le capital nominal et le pouvoir d’achat en euros d’aujourd’hui ; le tableau détaille chaque portefeuille et chaque année. Versements en fin de mois, rendements constants, gains réinvestis, hors fiscalité, frais supplémentaires, plafonds et volatilité. Aucune donnée ni transaction réelle modifiée.

## Accès au référentiel Instruments

Le référentiel se trouve désormais dans **Paramètres > Paramètres avancés**.
