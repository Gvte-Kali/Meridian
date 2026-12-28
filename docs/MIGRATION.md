# Migration de recette

Utiliser un clone séparé et un projet Compose distinct. Conserver la version du code et une sauvegarde chiffrée hors machine avant tout essai. La commande meridian update cible main et le déploiement historique. Utiliser uniquement le mode de recette décrit dans le README pour les essais isolés sur main.

M2 — une base v1 à v3 ou v4 sans share_split est copiée dans /data/before-v4-*.sqlite avant modification. Copie locale sensible en clair, permissions 0600. En cas d’échec de la copie ou de son contrôle, le démarrage échoue. La migration et les tables supplémentaires sont protégées par une transaction immédiate. La commande de restauration accepte aussi v3.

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


## Cycle UI sur main

Aucun changement de schéma depuis 0463e48. Relever le commit courant avec git rev-parse HEAD avant mise à jour. Pour revenir à ce code, créer un clone distinct et utiliser git switch --detach avec cet identifiant avant la restauration ci-dessus. Ne jamais retirer les volumes.

## Évolution additive après M2

Les tables des comptes, du journal, des rappels, des objectifs, des plans, des cotations et des performances sont créées dans la transaction de démarrage. Aucun historique de soldes, de flux ou de cours manquant n’est reconstitué. Les restaurations régénèrent le secret de session. Les clés des comptes de service Google transmises ponctuellement ne font pas partie des archives.

Après migration, vérifier le profil actif, les valorisations et la séparation entre comptes complémentaires et anciens portefeuilles. Dans Sources de données, les recherches OpenFIGI et la conservation des séries demandent un accord explicite. Contrôler les planifications Sheets et les autorisations avant de les reprendre.

Les archives locales de migration restent sensibles et ne remplacent pas une sauvegarde chiffrée hors machine. Le fichier transfer.bin est remplacé par la sauvegarde suivante. Copier chaque version à conserver dans un emplacement distinct avant de relancer la commande.

## Schéma v4 — lecture limitée à un profil

Cette version remplace le mécanisme de repérage v3 décrit plus haut. Une base v1, v2 ou v3 est sauvegardée dans /data/before-v4-*.sqlite avant modification. La colonne nullable login_user.access_profile conserve les comptes existants comme administrateurs. Les nouveaux lecteurs ne peuvent voir que le profil lié. Les anciens programmes ne comprennent pas ce rôle. Ne jamais abaisser user_version. Pour revenir à l’ancienne version, utiliser exclusivement une sauvegarde créée avant le passage en v4, sur un volume séparé.

La présence de share_split sert de repère cumulatif sur les premières bases v4. Le transfert inclut fund_report, constituent, issuer_record, whole_security, conversion_note et share_split.

## M10 — Essai et retour arrière

Rester dans un clone de recette distinct. La CLI meridian update cible main et ne doit pas servir à installer cette branche. Le démarrage sur une base v4 dépourvue de share_split, bank_balance_mark, partial_payment, recurrence_override ou budget_cycle crée une copie locale 0600 avant ajout des tables. Le numéro de version reste 4. La copie locale est en clair.

Pour une première recette sur Pi, choisir un port libre et un nom de projet inutilisé. Ces commandes n’utilisent ni le répertoire ni les volumes historiques.

```bash
git clone --branch fix/m10-financial-validation https://github.com/Gvte-Kali/Meridian.git meridian-m10
cd meridian-m10
export MERIDIAN_PORT=8117
docker compose -p meridian-m10 -f compose.yaml -f compose.review.yaml up -d --build --wait
docker compose -p meridian-m10 -f compose.yaml -f compose.review.yaml exec -T app python -m portfolio.admin setup
```

Avant une mise à jour de cette recette, relever le commit par git rev-parse HEAD et suivre la sauvegarde chiffrée ci-dessus en remplaçant meridian-review par meridian-m10. Vérifier la copie hors machine, puis git pull --ff-only et répéter la commande up. Pour revenir en arrière, arrêter ce projet par la commande Compose stop. Repartir du commit précédent avec son archive antérieure dans un projet de restauration distinct comme indiqué plus haut. Ne jamais présenter le volume migré à un ancien programme. Ne pas supprimer les volumes.
