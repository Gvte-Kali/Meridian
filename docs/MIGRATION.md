# Migration de recette

Utiliser un clone séparé et un projet Compose distinct. Conserver la version du code et une sauvegarde chiffrée hors machine avant tout essai. La commande meridian update cible main et le déploiement historique. Utiliser uniquement le mode de recette décrit dans le README pour cette branche.

M2 — une base v1 ou v2 est copiée dans /data/before-v3-*.sqlite avant modification. Copie locale sensible en clair, permissions 0600. En cas d’échec de la copie ou de son contrôle, le démarrage échoue. La migration et les tables supplémentaires sont protégées par une transaction immédiate. La commande de restauration accepte aussi v3.

Pour une sauvegarde indépendante depuis le clone de recette, exécuter dans Bash

```bash
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml exec app python -m portfolio.admin backup
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml cp app:/data/transfer.bin ./transfer.bin
```

Conserver ce fichier chiffré hors du serveur et sa phrase séparément. Pour revenir en arrière, utiliser le commit initial et une archive générée par cette version avant migration. Dans un clone propre de cette version, avec transfer.bin, sur une machine isolée et des volumes vierges, lancer

```bash
docker compose -p meridian-reprise build
docker compose -p meridian-reprise run --rm -T --no-deps app python -c "import sys,pathlib; pathlib.Path('/data/transfer.bin').write_bytes(sys.stdin.buffer.read())" < transfer.bin
docker compose -p meridian-reprise run --rm --no-deps app python -m portfolio.admin restore
```

Vérifier comptes, profils, positions et lots avant toute bascule. Conserver les volumes originaux. Une ancienne version ne sait pas lire les archives plus récentes.

M4 — création additive de manual_account et manual_mark dans v3. Une base de recette v3 sans manual_account déclenche également une copie préalable. Garder les copies sous contrôle d’accès strict. Ne pas importer de données réelles tant que le partage entre administrateurs ne convient pas.
M5 — Copie préalable v3 si bank_batch manque. Les nouvelles tables sont incluses dans les archives SQLite.
M10 — Les copies v3 antérieures à la table reminder sont également sauvegardées avant ajout des tables. Les modèles M5 à M10 restent dans la même archive SQLite.

M11 — wealth_mark sert désormais de repère de migration additive pour la copie préalable v3. Les relevés du tableau de bord sont inclus dans la sauvegarde de la base.
M12 — La présence de watch_item indique désormais que les ajouts cumulés M5 à M12 sont installés. Copie avant création pour les bases v3 précédentes.
M14 — Le repère cumulatif v3 devient plan_fill. Copie avant création du module de plans. Tables incluses dans les archives SQLite, restauration spécifique à requalifier.
M15 — performance_mark devient le repère de sauvegarde préalable v3. Les relevés déclaratifs sont distincts des positions et du patrimoine.
M16 — goal_source sert de repère de sauvegarde v3. Les associations et objectifs ont été vérifiés après transfert.
M17 — target_weight est le repère v3 de la copie cumulative avant migration.
M19 — Copie cumulative avant création de market_bar. Réactiver les recherches de métadonnées uniquement après accord dans Sources de données.
