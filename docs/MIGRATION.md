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


## Évolution additive après M2

Les ajouts M4 à M24 restent dans la version SQLite 3. Sur cette branche, une base v3 sans table market_bar déclenche aussi une copie avant migration. Les tables des comptes, du journal, des rappels, des objectifs, des plans, des cotations et des performances sont créées dans la transaction de démarrage. Aucun historique de soldes, de flux ou de cours manquant n’est reconstitué. Les restaurations régénèrent le secret de session. Les clés des comptes de service Google transmises ponctuellement ne font pas partie des archives.

Après migration, vérifier le profil actif, les valorisations et la séparation entre comptes complémentaires et anciens portefeuilles. Dans Sources de données, les recherches OpenFIGI et la conservation des séries demandent un accord explicite. Contrôler les planifications Sheets et les autorisations avant de les reprendre.

Les archives locales de migration restent sensibles et ne remplacent pas une sauvegarde chiffrée hors machine. Le fichier transfer.bin est remplacé par la sauvegarde suivante. Copier chaque version à conserver dans un emplacement distinct avant de relancer la commande.

## Schéma v4 — lecture limitée à un profil

Cette version remplace le mécanisme de repérage v3 décrit plus haut. Une base v1, v2 ou v3 est sauvegardée dans /data/before-v4-*.sqlite avant modification. La colonne nullable login_user.access_profile conserve les comptes existants comme administrateurs. Les nouveaux lecteurs ne peuvent voir que le profil lié. Les anciens programmes ne comprennent pas ce rôle. Ne jamais abaisser user_version. Pour revenir à l’ancienne version, utiliser exclusivement une sauvegarde créée avant le passage en v4, sur un volume séparé.
M17 — tables fund_report et constituent avec copie préalable sur les bases v4 qui ne les possèdent pas.
M21 — issuer_record est le repère cumulatif de sauvegarde sur une base v4 antérieure. Les relevés et leurs sources sont inclus dans le transfert.
M13 — copie avant création du groupe whole_security, conversion_note, share_split sur les premières bases v4. Transfert de ces trois tables vérifié.
