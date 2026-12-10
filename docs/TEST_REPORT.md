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
