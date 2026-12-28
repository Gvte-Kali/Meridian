# Recette de fin de refonte

Ces vérifications sont prévues pour la fin de la refonte. La branche de développement reste séparée de main. Aucune bascule de production n’est prévue.

## Contrôles automatisés

Sur une installation isolée construite selon le README, lancer sous Linux

```bash
tests/run_review.sh
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml ps
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml restart app
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml up -d --wait --no-build
```

Le script de test emploie la commande Docker de l’hôte et une base éphémère. Aucun socket Docker dans le service. Pour les développeurs, tests/verify_wealth.py exécute le parcours HTTP et la comparaison de 25 tables après restauration dans un répertoire temporaire, avec les dépendances Python de requirements.txt et httpx de test. Lancer depuis la racine avec PYTHONPATH=. et les assertions actives.

## Contrôles restants

- [ ] Confirmer l’architecture ARM64 sur Pi 64 bits, la création des volumes et le fonctionnement du tunnel SSH du README. Une image de base et des paquets ARM64 disponibles ne prouvent pas le fonctionnement complet.
- [ ] Vérifier installation, mise à jour et reprise sur un hôte vierge avec une copie chiffrée fictive selon [MIGRATION.md](MIGRATION.md). Ne jamais exécuter down -v sur des volumes à conserver.
- [ ] Contrôler le navigateur mobile physique, l’accès au menu inférieur, au thème, au formulaire d’import, aux filtres et à la cloche. Confirmer le réveil après arrêt de l’interface et la disparition des rappels lus.
- [ ] Rejouer un chevauchement de CSV, une annulation, un compte joint, un virement interne puis comparer budget et échéances. Qualifier les variantes de formats à partir d’exemples anonymisés autorisés.
- [ ] Comparer PRU, ventes partielles, frais, dividendes, apports et rendements à une source indépendante. Vérifier la couverture des cours et des informations d’instruments. Ne pas activer les fournisseurs sans droit d’utilisation.
- [ ] Vérifier les onglets et la révocation Sheets sur classeur privé de test, notamment la conservation d’Analyses. Vérifier la copie locale du texte ChatGPT.
- [ ] Rejouer les parcours précédents sous Docker Desktop, NAS et UmbrelOS lorsque ces systèmes sont disponibles. Aucun de ces environnements n’est certifié ici.

En cas d’erreur de démarrage, contrôler l’espace disque, le port, les droits du volume pour UID 10001 et les journaux du projet de recette. Ne pas communiquer les fichiers SQLite, clés ou relevés.

Exécuter également `python tests/verify_readers.py` dans le même environnement pour contrôler le cloisonnement des lecteurs et la révocation. Pour Docker avec le pilote vfs, prévoir plusieurs Gio libres avant de reconstruire. Contrôler avec `df -h .` et `docker system df`. Conserver les volumes de données et de sauvegarde.

## Checklist M10 sur Raspberry Pi

- [ ] Vérifier le système 64 bits, l’espace libre, Docker et Compose v2. Suivre la [recette isolée](MIGRATION.md) et vérifier le statut healthy.
- [ ] Ouvrir un tunnel depuis le poste de test avec `ssh -N -L 8117:127.0.0.1:8117 utilisateur@adresse-du-pi` puis http://127.0.0.1:8117. Utiliser uniquement des exemples synthétiques.
- [ ] Créer un compte joint et vérifier sa part. Tester un CSV, son réimport, sa référence de fin de journée et l’annulation du lot.
- [ ] Configurer le salaire au 28 en fin de mois. Vérifier le cycle de janvier 2027, du 28/12/2026 au 27/01/2027.
- [ ] Sur une enveloppe de 200 €, rapprocher 80, 35 et 42 €. Contrôler les 43 € restants puis le dépassement de 30 € après 73 € supplémentaires. Vérifier les rappels après redémarrage.
- [ ] Vérifier les réserves, le premier découvert, les virements reçus puis associés et les soldes en devises séparées.
- [ ] Vérifier les dialogues, la barre du bas, les thèmes et le lecteur limité sur téléphone.
- [ ] Vérifier la restauration dans un projet vierge. Sur une installation de test disposant de Tailscale, contrôler meridian url sans modifier Serve. Tester la mise à jour de la CLI uniquement dans une installation système de test.
