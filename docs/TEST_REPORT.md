# Résultats de recette

M0 — Linux AMD64, dépendances installées dans un dossier temporaire. Sur la base distante, python3 -m unittest discover exécute 59 tests avec une erreur de libellé et un échec de licence Creative Commons. La découverte séparée avec -s tests réussit les 20 tests. Le premier lancement sans Jinja2 a aussi échoué au chargement du test de gabarit.

Après correction du repli sur le type de portefeuille sans nom et de l’expression de licence CC BY-SA, les deux découvertes passent (59 et 20 tests). Aucun test initial modifié.

M1 — Docker Linux x86_64, démarrage du projet meridian-review, health HTTP 200, UID 10001, écriture possible dans /data et /backups, commande accounts réussie. Le proxy Cloud nécessite le certificat CA local transmis à BuildKit par secret proxy_ca. ARM64, UmbrelOS, NAS et Docker Desktop à tester.
M2 — 59 + 21 tests réussis, dont échec simulé de copie, reprise v1, second démarrage et intégrité des clés étrangères.
M3 — 59 + 21 tests et contrôle ASGI temporaire avec initialisation, connexion et cinq vues du patrimoine sous localhost. Affichage mobile à qualifier.

M4 — 59 + 24 tests réussis, dont quote-part, dette, devises séparées, relevés antidatés, archivage, contrôle du profil et entrées invalides. Contrôle ASGI temporaire avec échappement du nom et création de compte. Après reconstruction Docker AMD64, Playwright Chromium 375 × 812 sur localhost, création du premier accès, Menu → Comptes → saisie synthétique jointe, net 60,25 EUR. Après restart, nouvelle connexion et lecture réussies, un seul relevé en base, largeur de document 375 pixels. Contrôles navigateur ponctuels hors CI, aucun téléphone physique testé.
M5 TESTED — 59 + 28 tests et parcours ASGI synthétique de confirmation. Limites de déduplication sans ID dans BANKING.md.
M6 TESTED — 59 + 29 tests. Validation réelle Revolut et Crédit Mutuel BLOCKED faute de relevés autorisés.
M7 TESTED — 59 + 30 tests dont liaison, isolation, refus d’annulation et dissociation. Parcours ASGI de M5 rejoué. Registre courtier encore séparé.
M8 TESTED — 59 + 31 tests et rendu ASGI. Budget du journal bancaire, sans consolidation du courtier.
M9 TESTED — 59 + 32 tests dont février bissextile, versions, rapprochement et écarts. Paiements du même mois uniquement.
M10 TESTED — 59 + 33 tests, ASGI et Chromium 375 px. Image AMD64 isolée sans réseau, deux démarrages du cycle ASGI et un seul rappel. Pas de test sur téléphone ni redémarrage matériel.
M11 IN_PROGRESS — 59 + 34 tests et contrôle ASGI de création et lecture de relevé. Attribution des variations entre flux et performance en attente de M15.
M12 TESTED — 59 + 35 tests et parcours ASGI. Deux places distinctes, source PEA requise et liste de suivi isolée. Cours actifs limités à la référence EUR existante.
M13 IN_PROGRESS — 59 + 36 tests et vente partielle ASGI sur 2,5 titres. Conversion multidevise, contraintes de lots entiers et opérations sur titres restent ouvertes.
M14 TESTED — 59 + 38 tests, achats simulés et création ASGI. Première attente hebdomadaire erronée corrigée après vérification des quatre mercredis de février 2024. Aucun courtier contacté.

Contrôle transversal M5–M14 — python3 tests/verify_wealth.py avec PYTHONPATH=. et httpx de test. Base temporaire, scénario ASGI, refus CSRF, transfert chiffré sur une base vierge, comparaison de 14 tables et vérification des clés étrangères. Exécution réussie. Avertissement de dépréciation Starlette TestClient/httpx. verify_archive.py exécuté séparément en Docker AMD64 sans réseau avec refus de remplacement et de fichier altéré. Nouveau contrôle Chromium 375 px de la vue Comptes après reconstruction. Pas de restauration physique sur un autre ordinateur.
Contrôles M5–M14 TESTED — 97 tests unitaires après formatage et transfert sur base vierge vérifié. Recette physique différée.
M15 TESTED — 59 + 40 tests et 15 tables restaurées. TWR, XIRR, frais, repli et indices sur relevés déclarés. Pas de reconstitution automatique des flux manquants.
M16 TESTED — 99 tests et contrôle ASGI de déduplication des sources sur deux comptes. Restauration de 17 tables vérifiée.
M17 IN_PROGRESS — 100 tests et contrôle ASGI de cible, transfert sur 18 tables. Chevauchement des ETF et exposition économique aux devises indisponibles.
M18 TESTED — 59 + 42 tests et simulation ASGI avec contrôle des titres inchangés. Répartition proportionnelle, reliquat liquide.
M19 IN_PROGRESS — 102 tests, isolation et déduplication sur séries synthétiques. Fournisseurs distants et droits de stockage non validés.
M20 TESTED — 103 tests dont séries croissantes, décroissantes, stables et incomplètes. Formules dans MARKET.md.
M21 IN_PROGRESS — 103 tests et rendu ASGI de 21 observations synthétiques, graphique et indicateurs. 19 tables restaurées. Fondamentaux et composition ETF restent incomplets.
M22 TESTED — 103 tests et contrôles hors ligne verify_sheets et verify_wealth, planification et révocation simulées. Google réel BLOCKED sans identifiants. Aucun export envoyé.
M23 TESTED — 103 tests, syntaxe JavaScript et contrôle ASGI de la demande sans identifiant Sheets ni nom de compte. Presse-papiers physique non vérifié.
M24 TESTED — 104 tests et rendu ASGI de scénarios négatif, nul et positif. Simulateur public inchangé.

M25 — Construire avec le projet meridian-review puis exécuter tests/run_review.sh. Le montage direct des tests a initialement échoué sur un CSV synthétique local en 0600. Extraction temporaire dans un conteneur sans réseau, sans changement des droits des fichiers d’origine. 59 + 45 tests et contrôles verify_archive et verify_sheets réussis. Parcours HTTP complémentaire avec PYTHONPATH=. python3 tests/verify_wealth.py et httpx de test (0.29.0 ici). Ces contrôles ne contactent ni Google ni un courtier.
M25 TESTED — 104 tests en conteneur et contrôles archive et Sheets hors réseau. Test ASGI supplémentaire avec httpx temporaire.
M26 IN_PROGRESS — 104 tests, ASGI et archives avec contrôles 0600, CSRF, XSS, Host, 413 et session anonyme. Administrateurs partagés et audit des dépendances restent ouverts.

M27 — Reconstruction Compose de recette sur volume existant, unique relevé synthétique préservé, mode de la base 0600, quick_check ok et aucune erreur de clé étrangère. 104 tests et vérifications d’archives et Sheets hors réseau sur l’image finale M26. Chromium connecté en 375 × 812 et 1280 × 812, 12 routes par largeur, 24 réponses HTTP 200 avec en-tête et largeur du document sans dépassement. Contrôle automatisé ponctuel, sans revue visuelle exhaustive. Après saturation du disque Cloud, seuls les caches et images intermédiaires de cette recette ont été libérés. Le manifeste python:3.12.12-slim-bookworm annonce linux/amd64 et linux/arm64/v8. Exécution de l’application uniquement AMD64.
M27 IN_PROGRESS — mise à jour Docker AMD64 testée. ARM64, UmbrelOS, migration intermachine et retour arrière physique non exécutés.

M28 — Mesure ponctuelle Python 3.12 AMD64, 120 flux de −100 espacés de 30 jours à partir du 1er janvier 2010 et 18 000 au 1er janvier 2020, précision 42. Une exécution avant puis après optimisation donne 7,77 % dans les deux cas, 0,5500 s puis 0,0323 s. Ce microtest ne mesure pas un Raspberry Pi. Les exposants en jours entiers utilisent désormais un facteur journalier calculé une fois par itération. Les entrées courtier déjà décodées sont réutilisées pour les positions, les transferts et la présentation. Suite 104 tests et parcours ASGI réussis après modification.
M28 TESTED — 104 tests et microtest XIRR sur AMD64. Charge en conditions réelles sur Pi à qualifier.

M26 complément — pip-audit à partir des 20 versions issues de pip freeze dans le conteneur. Avis détectés pour cryptography 46.0.5 et python-multipart 0.0.22. Après passage à 51.0.1 et 0.0.37 respectivement, reconstruction et nouvel audit des 20 paquets, aucun avis connu signalé par cet outil. Le contrôle ne couvre pas les bibliothèques système. Téléchargement de 20 distributions compatibles Python 3.12 Linux aarch64 réussi sans exécution ARM. Sur la nouvelle image AMD64, 104 tests, transfert chiffré, requêtes Sheets simulées et 24 contrôles Chromium réussis. Parcours ASGI avec les deux versions mises à jour réussi.
M26 IN_PROGRESS — audit pip-audit des 20 paquets Python sans avis connu après correction. Politique de partage des administrateurs inchangée.
M29 IMPLEMENTED — liens relatifs vérifiés dans 10 documents. Simulateur public inchangé. Pas de publication ni de validation humaine.
M26 — Le premier test a détecté une erreur de liaison SQL dans la reprise du compte initial. Corrigée. La migration v3 est contrôlée avec copie et conservation du compte. tests/verify_readers.py utilise deux sessions, contrôle les refus, la désactivation, l’archivage et le dernier administrateur.

M26 TESTED — 105 tests, isolation lecteur ASGI, patrimoine ASGI, transfert chiffré et Sheets simulé. Les administrateurs historiques gardent accès à tous les profils.

M17 TESTED — 107 tests, chevauchement partiel, doublons et dates contrôlés, 21 tables restaurées. Exposition économique et change couvert non déduits.

M21 TESTED — 109 tests, formulaire ETF et lecture ASGI, 22 tables restaurées. Saisie documentaire manuelle. Aucune vérification externe des données.

M11 TESTED — 110 tests, dont dates, retraits, valeurs négatives, devises et couverture. Rendu ASGI et transferts vérifiés. Flux déclarés dans Analyses.

M13 TESTED — 111 tests et contrôle ASGI de division, ancien cours écarté et nouveau cours valorisé. 25 tables restaurées. Imports courtier en EUR, pas de soulte ni de changement d’ISIN.

## Recette M3 et migration v4

Après saturation du stockage vfs et libération de caches et d’images de construction Meridian sans étiquette, démarrage sain de la nouvelle image AMD64 sur les volumes de recette conservés. Une valorisation manuelle présente, user_version 4, quick_check ok, aucune violation de clé étrangère, copie préalable en 0600.

Chromium automatisé sur le service de recette connecté, 375 et 1280 px de large, hauteur 812 px. Douze parcours par largeur (sept vues patrimoine, simulateur, activité et trois vues paramètres). Réponses finales 200, en-têtes présents, aucun débordement horizontal du document ni exception JavaScript observée. Ce contrôle accepte les redirections et ne valide ni le tactile ni chaque interaction.

Suite Python hors conteneur de recette, 59 + 52 tests réussis, verify_wealth, verify_archive, verify_readers et verify_sheets réussis. Google simulé. Avertissement de dépréciation Starlette sur httpx dans le client de test. Aucune nouvelle dépendance applicative.

## Cycle de simplification sur main

59 tests portfolio et 54 tests tests/ réussis. Parcours complémentaires verify_wealth, verify_archive, verify_readers, verify_sheets réussis sur environnement Python temporaire, hors Docker. Starlette signale la dépréciation du client httpx. Contrôles de profil, format binaire, destination absente, aperçu bancaire sans écriture au journal et aperçu Trade Republic. Aucun véritable relevé. Bash -n sur install.sh et scripts/meridian-cli.sh, docker compose config --quiet réussis. Filtrage Serve sur JSON synthétique.

Après la dernière correction de l’état vide, tests/ux.cjs sur service ASGI synthétique local 127.0.0.1:8108 avec Chromium et Playwright de test. Utilisateur testuser et mot de passe éphémère UX_PASSWORD. 10 routes × 8 largeurs (320, 360, 375, 390, 430, 768, 1024, 1440), hauteur 830. Contrôle du débordement document et main, accès import, taille des raccourcis et liens d’en-tête. Navigation Plus, journal, dépenses, instrument, aperçu CSV et changement de thème aller-retour réussis. Premier essai de thème corrigé pour attendre le contenu visible dans main sous html.dark, la racine seule étant sans hauteur avec le conteneur mobile fixe. [Captures](UX_REVIEW.md).

Non exécutés dans ce cycle — reconstruction Docker (espace limité), installation et mise à jour réelles, ARM64, restauration sur matériel, Tailscale réel, interactions tactiles physiques, Google réel, audit exhaustif de sécurité. Aucun déploiement.

## M10 — recette financière

[Rapport, preuves et captures](M10_REPORT.md). Base d91195d. 135 tests Python réussis sans échec ni test ignoré sur l’environnement temporaire et dans Docker AMD64. Deux parcours Chromium réussis après adaptation aux écrans en vigueur. Restauration chiffrée supplémentaire de 13 tables remplies. ARM64, Serve réel et installation physique non validés.
