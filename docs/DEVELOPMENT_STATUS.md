# État de la refonte
## M10 — Prêt sous réserves pour recette isolée

Branche fix/m10-financial-validation. Cycles, paiements, trésorerie, migrations et UI TESTED sur données synthétiques en AMD64. Validation humaine en attente. Aucun déploiement. [Rapport M10](M10_REPORT.md) · [Checklist](VALIDATION.md).


## Cycle UI/UX sur main

TESTED dans les limites du [rapport UX](UX_REVIEW.md) — M0–M5, M8–M13 et M17 sur données synthétiques. Parcours partiels. M6–M7 BLOCKED sur fichiers réels absents. M14–M16 IMPLEMENTED partiellement, vérification matérielle et audit complet en attente. M18 captures automatisées, aucune validation humaine. Priorités restantes — multifichier, formats réels, tables mobiles avec données denses, paramètres, assistant de première installation et mise à jour réelle.

## Cycle patrimonial précédent

## Situation actuelle

| Statut | Modules et portée |
|---|---|
| IMPLEMENTED | M0 audit, M29 documentation de recette |
| TESTED | M1–M2 sur AMD64, M3 sur Chromium (largeurs), M4–M18 sur données synthétiques et saisies manuelles, M20, M21 sur relevés manuels, M22 hors ligne, M23–M25, M26 lecteurs limités, M28 |
| IN_PROGRESS | M3 ergonomie tactile, M11 automatisation des flux, M13 imports hors EUR, M19 fournisseurs, M26 audit complet, M27 déploiement matériel |
| BLOCKED | Validation sur exports réels autorisés, Google Sheets réel, matériel ARM64 et autres systèmes absents de la recette |
| NOT_STARTED | Recette humaine finale et mise en production |
| VALIDATED | Aucun module déclaré validé par l’utilisateur |

Tous les accès de connexion historiques sont administrateurs. Les profils séparent les données financières logiquement. Les préférences, autorisations de synchronisation et rappels sont individuels. Pour un partage limité, créer un lecteur lié à un profil. Les administrateurs restent de confiance et partagent tous les patrimoines. Les adaptateurs bancaires et les calculs doivent être confrontés à des relevés autorisés avant toute bascule.

Priorité de reprise — compléter les limites des modules en cours, notamment la séparation des accès, les historiques de portefeuille et les titres non EUR. Ne pas demander de recette intermédiaire. Voir [preuves](TEST_REPORT.md) et [protocole](VALIDATION.md).

## Journal chronologique

M0 IMPLEMENTED — audit de la base distante 1874a44. Les preuves automatisées sont consignées dans TEST_REPORT.md. Aucune validation humaine.

M1 TESTED — Docker AMD64 et aide CLI. Portabilité matérielle en attente.

M2 TESTED — migration transactionnelle et copie protégée. Retour sur machine distincte à qualifier.

M3 IN_PROGRESS — vues et navigation testées côté serveur. Budget, cloche et recette mobile restent ouverts.

M4 TESTED — sous-total manuel par profil et devise. Parcours mobile Chromium testé. Aucun statut VALIDATED. M5 à M29 NOT_STARTED pour la refonte, y compris les extensions des fonctions héritées. Reprendre par M5 en réutilisant les lots Trade Republic. Isolation stricte entre administrateurs et restauration hors machine à traiter avant utilisation réelle.

M5 TESTED — 59 + 28 tests et parcours ASGI synthétique de confirmation. Limites de déduplication sans ID dans BANKING.md.

M6 TESTED — 59 + 29 tests. Validation réelle Revolut et Crédit Mutuel BLOCKED faute de relevés autorisés.

M7 TESTED — 59 + 30 tests dont liaison, isolation, refus d’annulation et dissociation. Parcours ASGI de M5 rejoué. Registre courtier encore séparé.

M8 TESTED — 59 + 31 tests et rendu ASGI. Budget du journal bancaire, sans consolidation du courtier.

M9 TESTED — 59 + 32 tests dont février bissextile, versions, rapprochement et écarts. Paiements du même mois uniquement.

M10 TESTED — 59 + 33 tests, ASGI et Chromium 375 px. Image AMD64 isolée sans réseau, deux démarrages du cycle ASGI et un seul rappel. Pas de test sur téléphone ni redémarrage matériel.

M11 IN_PROGRESS — 59 + 34 tests et contrôle ASGI de création et lecture de relevé. Attribution des variations entre flux et performance en attente de M15.

M12 TESTED — 59 + 35 tests et parcours ASGI. Deux places distinctes, source PEA requise et liste de suivi isolée. Cours actifs limités à la référence EUR existante.

Les statuts M5 et suivants remplacent la mention initiale NOT_STARTED du jalon M4. Les statuts TESTED sont limités aux parcours décrits dans TEST_REPORT.md. Aucune validation utilisateur sollicitée avant la fin de la refonte.

M13 IN_PROGRESS — 59 + 36 tests et vente partielle ASGI sur 2,5 titres. Conversion multidevise, contraintes de lots entiers et opérations sur titres restent ouvertes.

M14 TESTED — 59 + 38 tests, achats simulés et création ASGI. Première attente hebdomadaire erronée corrigée après vérification des quatre mercredis de février 2024. Aucun courtier contacté.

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

M25 TESTED — 104 tests en conteneur et contrôles archive et Sheets hors réseau. Test ASGI supplémentaire avec httpx temporaire.

M26 IN_PROGRESS — 104 tests, ASGI et archives avec contrôles 0600, CSRF, XSS, Host, 413 et session anonyme. Administrateurs partagés et audit des dépendances restent ouverts.

M27 IN_PROGRESS — mise à jour Docker AMD64 testée. ARM64, UmbrelOS, migration intermachine et retour arrière physique non exécutés.

M28 TESTED — 104 tests et microtest XIRR sur AMD64. Charge en conditions réelles sur Pi à qualifier.

M26 IN_PROGRESS — audit pip-audit des 20 paquets Python sans avis connu après correction. Politique de partage des administrateurs inchangée.

M29 IMPLEMENTED — liens relatifs vérifiés dans 10 documents. Simulateur public inchangé. Pas de publication ni de validation humaine.

M26 TESTED — 105 tests, isolation lecteur ASGI, patrimoine ASGI, transfert chiffré et Sheets simulé. Les administrateurs historiques gardent accès à tous les profils.

M17 TESTED — 107 tests, chevauchement partiel, doublons et dates contrôlés, 21 tables restaurées. Exposition économique et change couvert non déduits.

M21 TESTED — 109 tests, formulaire ETF et lecture ASGI, 22 tables restaurées. Saisie documentaire manuelle. Aucune vérification externe des données.

M11 TESTED — 110 tests, dont dates, retraits, valeurs négatives, devises et couverture. Rendu ASGI et transferts vérifiés. Flux déclarés dans Analyses.

M13 TESTED — 111 tests et contrôle ASGI de division, ancien cours écarté et nouveau cours valorisé. 25 tables restaurées. Imports courtier en EUR, pas de soulte ni de changement d’ISIN.

M3 TESTED — montant net et devise séparés sur la synthèse. Migration v4 et contrôle Chromium sur 12 pages en deux largeurs. Recette tactile en attente.
