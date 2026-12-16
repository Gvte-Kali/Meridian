# Plan Meridian

Chaque étape inclut tests automatisés, recette manuelle, documentation, commit et validation humaine avant la suivante.

| Phase | Résultat attendu | État |
|---|---|---|
| M00 | Audit, architecture Lite et preuve de précision | Recette humaine attendue |
| M01 | Application native, migrations SQLite et première navigation française | Planifiée |
| M02 | Authentification locale, sessions, profils et portefeuilles isolés | Planifiée |
| M03 | Saisie manuelle, positions initiales et cours horodatés | Planifiée |
| M04 | Imports Trade Republic réversibles avec aperçu, contrôles et historique | Planifiée |
| M05 | Patrimoine consolidé, liquidités, frais, opérations et allocations | Planifiée |
| M06 | Assistant de revente, objectifs, paliers et suivi manuel des ordres | Planifiée |
| M07 | Tarification et fiscalité sourcées, PEA et CTO, simulations | Planifiée |
| M08 | Performances TWR et XIRR, projections et inflation | Planifiée |
| M09 | Fournisseurs autorisés, cache et budgets de requêtes | Planifiée |
| M10 | Sauvegarde chiffrée, migration et reprise interplateforme | Planifiée |
| M11 | Sheets par profil, export unidirectionnel vers ChatGPT | Planifiée |
| M12 | PWA, accessibilité, Compose privé, HTTPS et Tailscale Serve | Planifiée |
| M13 | Qualification matérielle Pi 3, 4 et 5, portabilité et sécurité | Planifiée |

## Mission Codex M01 proposée

Après validation M00, créer dans portfolio/ les adaptateurs SQLite, les migrations Alembic, l’entrée FastAPI et les templates. Ajouter les dépendances épinglées et la CI de test Linux, Windows et macOS. Lancer localement sur la boucle locale avec un processus. Fournir une page de diagnostic /api/v1/health sans donnée personnelle. Préparer les quatre entrées Patrimoine, Revente, Activité et Paramètres, en français par défaut, avec navigation tactile et thème clair ou sombre. Seules les actions implémentées seront activables.

Vérifier sur une base temporaire l’installation neuve, deux démarrages, la conservation de données synthétiques et la réponse HTTP. Exécuter pytest, les tests M00 et une recette Playwright mobile et bureau. Documenter les commandes par système et les résultats. Préserver les données de l’ancienne édition et le domaine financier. Reporter l’accès distant et la saisie de données personnelles à la mise en place de l’authentification.
