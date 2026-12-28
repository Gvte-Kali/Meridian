# Historique

## Personal Wealth Intelligence — branche de recette non publiée

Comptes complémentaires, mouvements bancaires, budgets, échéances et rappels locaux. Suivi du patrimoine, fiches, plans, objectifs, performances, diversification, rééquilibrage et simulations. Export sélectif Sheets et demandes d’analyse manuelles. Sauvegarde avant migration et autorisation des recherches de métadonnées. Consulter [les limites](docs/DEVELOPMENT_STATUS.md) avant toute bascule.

## M00 — En attente de validation humaine

Nouvelle orientation Portfolio & Investment Management. Audit du dépôt, architecture Lite proposée, premier calcul de revente et essai SQLite sur données synthétiques. L’ancienne édition reste accessible au commit 30ecb67.

Nettoyage de main après M00. Retrait de la pile PostgreSQL et n8n, des anciennes applications, des scripts de déploiement et des guides associés. Le CSV synthétique français reste disponible pour la recette M04.

## Première recette conteneurisée

- Installation Bash et Docker Compose avec volume SQLite, code initial et accès local.
- Quatre rubriques en français, thème clair ou sombre, profils, positions, opérations et CSV réversibles.
- Assistant de revente, paliers manuels et projections d’épargne.
- Export manuel Sheets et transfert chiffré. Voir tests.txt pour les contrôles exécutés.

## 2026-12-17 — Refonte interface (à valider)
- Logo SVG Meridian, navigation et palette indigo.
- Instruments dans les paramètres avancés.
- Importations dédiées, noms de fichiers pour les nouveaux lots et suppression sélective.
- Transactions regroupées dans Compte courant avec filtres calendaires inclusifs.

- Correctif : fermeture du bloc conditionnel des pictogrammes SVG ; contrôle Jinja au déploiement et test de syntaxe ; renouvellement sudo avant mise à jour.

- Tableau paginé des imports, projection restructurée, fuseau d’affichage du navigateur, libellés simplifiés.

- Boutons indépendants pour enregistrer OpenFIGI et Twelve Data ; rappel des crédits Basic et des droits d’usage.

- Gestion des comptes administrateurs indépendants des patrimoines, migration du compte existant, révocation des sessions et CLI de récupération.
