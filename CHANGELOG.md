# Journal des modifications

## 2026-12-10 · Socle et première chaîne de cours

- Compose PostgreSQL 17 et n8n, projet Engine privé distinct et procédure d’adoption pour le Pi déjà installé.
- API Python avec Bearer, migration PostgreSQL et rôle d’application limité, import CSV transactionnel et provenance.
- Adaptateur Alpha Vantage compact à la demande avec clé locale facultative.
- Indicateurs de prix, benchmarks dans une devise commune et métadonnées de rapports.
- Workflows n8n pour diagnostic, import horaire, trois rapports et un snapshot Sheets.
- Scripts d’installation et d’administration, sauvegarde et restauration en base de recette, fixtures et tests hors ligne.
- Calculs JSON locaux pour ratios fondamentaux, valorisation DCF et par multiples, score versionné et backtest exploratoire mono-cotation.

## 0.2.0 · Meridian Web et Trade Republic

- Ajout du conteneur Web, de l’administration protégée, des graphiques et des portefeuilles manuels.
- Ajout du coffre chiffré, des quotas et de la collecte périodique Alpha Vantage. Les workflows n8n peuvent être consultés et activés via l’API Community configurée.
- Publication de rapports structurés en base et d’un export Sheets facultatif des données de couverture.
- Import natif Trade Republic FR avec prévisualisation, validation transactionnelle, annulation préservant les chevauchements, positions et flux par compte.
- Les données du relevé restent dans PostgreSQL après élimination des descriptions et coordonnées de tiers. Les exports de couverture contiennent uniquement des dates et un nombre d’opérations.
- Bootstrap de configuration portable, installateur PowerShell, profils Server et Desktop et limites de ressources Docker configurables.
- Archives Meridian v1 chiffrées, exports sélectifs et restauration d’amorçage sur base vierge après vérification.
- Interface Meridian Web en anglais par défaut, choix English / Français dans la configuration et au premier accès, avec préférence enregistrée par installation.
- Saisie manuelle des positions initiales par ISIN, quantité totale, prix moyen et date, sans données personnelles de courtage. Ajout du prix moyen et du nombre de lignes détenues au tableau des portefeuilles.

## M24–M25

- Calculateur Web/Engine en Decimal avec seuils, objectifs, coûts détaillés, comparaisons et simulations par profil. Versions de frais et de fiscalité configurables avec sources.
- Profils financiers, sélecteur, données des portefeuilles cloisonnées par périmètre, watchlists personnelles, copies de portefeuilles fictifs et consolidation sélectionnée.
- Correspondances Trade Republic par profil, protection contre les doublons interprofils, export CSV des positions et archive intégrale étendue.

## M26 à M33 — Première chaîne Financial Intelligence

- Ajout des observations sourcées et de l’historique des évaluations par profil dans PostgreSQL.
- Ajout du consensus, des zones DCF et de la vigilance dans Meridian Engine. La synthèse express et l’analyse approfondie partagent la même évaluation.
- Ajout de la veille instruments, du flux des sources, des alertes et des dossiers JSON et Markdown, avec interface française et anglaise.
- Ajout d’une collecte BCE limitée et d’un workflow n8n de recalcul avec rotation des profils. Extension de l’archive Web complète au schéma 8.
