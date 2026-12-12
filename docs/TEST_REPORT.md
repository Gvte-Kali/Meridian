# Rapport de tests Meridian

## Exécuté dans Codex Cloud sur AMD64

| Vérification | Résultat |
|---|---|
| `python -m pytest -q` avec pytest 8.4.2 | 33 tests réussis. CSV, Alpha Vantage simulé, indicateurs, ratios, valorisation, score et backtest sur entrées synthétiques. |
| Analyse statique n8n sous Node.js | Quatre JSON chargés, connexions internes valides, fuseau Paris, workflows inactifs à l’import. Le code de préparation Sheets refuse une configuration vide et construit une requête avec les valeurs synthétiques attendues. |
| `bash -n` sur les scripts et le bootstrap PostgreSQL | Réussi. |
| `docker compose config --quiet` sur les deux fichiers avec secrets locaux générés pour l’essai | Réussi. |
| Construction de l’Engine et démarrage PostgreSQL 17.12 | Réussi sur AMD64. Le build Cloud a utilisé le certificat du proxy comme secret BuildKit via un Dockerfile temporaire, hors du dépôt. |
| Migration SQL lancée deux fois | Réussie. Le rôle d’application lit, insère et met à jour les cours. Les assertions confirment l’absence des droits DELETE, CREATE dans le schéma et CONNECT à la base n8n. |
| `docker compose -f compose.engine.yaml exec -T engine python - < tests/smoke_api.py` | Réussi. Santé, refus sans jeton, trois cours synthétiques, zéro changement au réimport, analyse et rapport JSON. |
| Appel HTTP depuis un autre conteneur sur `meridian_net` | HTTP 200 sur `engine:8765/readyz` avec le jeton, depuis le conteneur PostgreSQL de recette. |
| Sauvegarde des deux bases et restauration du dump Meridian | Réussies avec `pg_dump` et `pg_restore`. Trois lignes retrouvées dans une nouvelle base de recette. |
| Compatibilité des dépendances ARM64 | Manifestes des trois images inspectés avec plateformes AMD64 et ARM64. Les wheels Python 3.12 ciblées Linux ARM64 ont été téléchargées. |
| Contrôle Git | `.env` et `private/` ignorés. Relecture de la liste des fichiers indexés et `git diff --check`. |

## Recettes à réaliser

- Le téléchargement de l’image n8n 3.5.6 a échoué deux fois à l’extraction avec `no space left on device` dans le stockage Docker Cloud. L’import et l’exécution des workflows dans n8n, la chaîne complète n8n → Engine → PostgreSQL et l’installation fraîche des trois services en une commande restent à tester.
- ARM64 : démarrage et fonctionnement sur matériel réel, sauvegarde de l’état n8n existant et comparaison avant/après. Suivre [VALIDATION.md](VALIDATION.md).
- Alpha Vantage : appel réel et quotas avec clé utilisateur. Google Sheets : OAuth, écriture et remplacement des lignes dans un classeur de recette.
- Données privées : fondamentaux, dividendes, splits et historiques réels pour analyser la pertinence des scores et backtests.

## Phase 2 et M21–M23 · 11 décembre 2026

| Vérification réellement exécutée | Résultat |
|---|---|
| `python -m pytest -q` | 55 tests réussis. Une dépréciation AnyIO remontée par Starlette TestClient. |
| Construction des images Web et Engine Linux AMD64 | Réussie avec un certificat proxy fourni comme secret BuildKit à la recette Cloud. Les deux images et PostgreSQL en état healthy. |
| Migration des schémas 002, 003 et 004 | Réussie sur la base Cloud existante, plusieurs passages sur source et bases vierges. |
| Chromium avec Playwright à 1 400 px puis 390 px | Connexion et déconnexion, cotation, import de cours, graphique, portefeuille fractionnaire, pages, rapport, import Trade Republic avec chevauchement, rejet d’un conflit UUID, annulation et téléchargement d’une archive chiffrée. Le compte a été créé lors du premier passage navigateur. |
| Cycle d’archive logique vers une nouvelle base | Comptages comparés table par table, secret fictif rechiffré avec une autre clé maîtresse, génération d’un nouvel identifiant SQL et refus de restauration sur une base remplie. |
| Deux applications Web indépendantes sur le Cloud | Export depuis la source, aperçu et restauration dans un deuxième processus Engine/Web sur une autre base PostgreSQL, connexion avec le compte restauré et affichage des données Trade Republic récupérées. Les processus partagent le démon Docker et le serveur PostgreSQL de recette. |
| Dumps opérateur des deux bases et restauration financière | Dumps contrôlés par `pg_restore -l`. Base financière restaurée vers une nouvelle base et événements Trade Republic présents. |
| Confidentialité Trade Republic | Contrôle du contenu Web synthétique et requête SQL sur PostgreSQL confirmant l’absence des marqueurs de noms, IBAN et références bancaires factices. |
| n8n/Google Sheets | Cinq JSON et leurs connexions validés statiquement. Les deux nœuds de préparation Sheets testés sous Node.js avec des données synthétiques, dont exclusion d’une valeur privée injectée. |
| Bash, Compose, fichiers Git | Syntaxe Bash, validation des deux Compose, `git diff --check`, exclusion du `.env` et du répertoire d’import. |
| Linux ARM64 | Dépendances Python des deux images résolues en wheels Linux ARM64 ; images du socle vérifiées dans les manifestes. Pas de démarrage ARM64. |

**Recette restante** : n8n réel et OAuth sont hors recette Cloud. L’image n8n n’a pas été retéléchargée durant les phases suivantes à cause du manque d’espace constaté. Le Raspberry Pi, Windows/WSL2, macOS Intel et Apple Silicon, NAS et UmbrelOS n’ont pas été exécutés. La migration de deux machines physiques et la reprise des credentials n8n restent à vérifier. L’archive Web est limitée aux données Meridian et à 8 Mio ; la reprise n8n utilise les sauvegardes opérateur séparées.

## Interface bilingue

59 tests pytest réussis. Les tests de localisation couvrent toutes les routes de l’interface dans les deux langues, l’anglais par défaut, le changement de langue avec CSRF, la persistance du choix, les erreurs de connexion et le format des nombres. Chromium a exécuté le parcours fonctionnel en français après bascule depuis l’anglais et a vérifié le retour à l’anglais depuis Système → Configuration.

## M24–M25

- 70 tests pytest réussis dans le conteneur Engine. Cas synthétiques : petites sommes et fractions, frais fixes dans les deux sens, plans programmés, spread, change, taxe de transaction, coût historique, vente partielle, renforcement, objectifs nets, CTO et PEA, arrondis et données manquantes.
- Chromium sur la pile Compose AMD64 : parcours Trade Republic, calcul des frais et du bénéfice, sauvegarde de simulation et absence de la simulation et du portefeuille dans un autre profil. Parcours antérieurs réexécutés.
- PostgreSQL : migrations 006 et 007 appliquées et relancées. Test transactionnel du périmètre, rapport externe soumis à autorisation, copie fictive exclue de la consolidation, rattachement Trade Republic, interdiction d’annulation interprofil, détection des UUID sous différents alias, transfert chiffré, remappage et refus de réimport.
- Restauration intégrale vers une base PostgreSQL vierge, puis restauration d’une archive synthétique antérieure (schéma 5) vers une autre base. Profils, coût et opérations récupérés. Une restauration vers une installation remplie reste refusée par le chemin intégral.
- Sept workflows analysés sous Node.js, dont réécriture Sheets par profil sur données synthétiques et vérification de la liste de champs exportés. Validation statique des deux Compose. Aucune exécution n8n ou Google OAuth, ni recette Raspberry Pi ARM64.
- La grille officielle Trade Republic France n’a pas pu être confirmée depuis l’environnement de développement. Les règles générales fiscales sont documentées et restent configurables. Les cas fiscaux particuliers, l’historique bancaire réel et la recette n8n/Google Sheets demandent des données et accès utilisateur.

## M26 à M33 — 12 décembre 2026

- Suite pytest dans le conteneur Engine AMD64 avec les dépendances Web, 80 tests réussis. Une dépréciation de l’alias AnyIO est signalée par le client de test Starlette.
- Migration PostgreSQL 008 appliquée sur la base de recette et sur une destination neuve. Le test `tests/intelligence_db_smoke.py` vérifie la déduplication, l’historique isolé par profil et l’exclusion des notes non partageables. Ses écritures sont annulées.
- Restauration logique chiffrée vers `meridian_intel_restore` exécutée avec une observation et un checkpoint synthétiques en source. Les comptages des tables restaurées et les contrôles d’intégrité du test d’archive concordent.
- Recette restant à exécuter sur matériel Raspberry Pi ARM64, Docker Desktop, n8n réel et Google Sheets. Les autres fournisseurs d’intelligence sans connecteur actif sont limités à des validations documentaires ou de normalisation synthétique.
- Chromium, parcours ciblé sur viewport mobile réussi. Ouverture des deux onglets, note privée visible uniquement dans l’interface, téléchargements JSON et Markdown, pages veille filtrée, cartes, sources et alertes.
- L’endpoint Engine utilisé par n8n a répondu avec un lot borné de huit instruments. La collecte réelle BCE et le quota journalier ont été vérifiés avec le certificat de confiance du proxy Cloud monté dans le conteneur de recette. Sans ce certificat, la connexion était refusée par la validation TLS et la nouvelle tentative était mise en cache.
- Recette Chromium complète `tests/web_e2e.mjs` réussie sur une base de recette isolée après correction du débordement de la navigation. Elle a couvert la connexion, les imports de cours et Trade Republic, les deux onglets d’intelligence, l’export JSON, les portefeuilles, les profils et le mode mobile.
- Test PostgreSQL final réussi avec un achat fractionnaire Trade Republic synthétique. Le solde est visible uniquement dans le profil cible et le seuil réutilise le coût d’acquisition complet, frais inclus une seule fois.
