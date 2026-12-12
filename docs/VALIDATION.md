# Recette Raspberry Pi 5

Après lecture de la [migration](MIGRATION.md), vérifier l’architecture et l’état initial depuis le Pi :

```bash
uname -m
docker compose version
docker ps --filter network=meridian_net --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

Attendu : `aarch64`, Compose disponible, PostgreSQL et n8n actifs avec les mêmes volumes et ports qu’avant la migration, Engine en état `healthy`. Engine et PostgreSQL n’ont aucun port hôte publié.

## Recette sur une instance isolée

Sur une instance de recette fraîche ou une copie isolée de l’installation :

```bash
install -m 644 tests/fixtures/prices.csv private/imports/prices.csv
docker compose -f compose.engine.yaml exec -T engine python - < tests/smoke_api.py
./scripts/diagnostic.sh
./scripts/backup.sh
```

Attendu : API et PostgreSQL prêts, requête sans jeton refusée, trois séances synthétiques, zéro changement au réimport, analyse et rapport lisibles. Vérifier les droits SQL limités et effectuer une restauration vers une autre base de recette selon [MIGRATION.md](MIGRATION.md). Pour une instance de données réelles, utiliser un CSV autorisé à la place du fichier synthétique.

## Recette dans n8n

- Accéder à l’éditeur par la connexion privée existante et confirmer que les workflows et credentials historiques s’ouvrent. Pour une nouvelle instance, configurer le propriétaire en local. Pour un accès distant, utiliser Tailscale Serve avec HTTPS sur le tailnet et les cookies sécurisés, ou la configuration LAN privée validée. Conserver Funnel désactivé.
- Importer `diagnostic.json`, configurer le credential puis lancer le déclencheur manuel. Attendu : `{"status":"ready"}`. Vérifier qu’un mauvais jeton renvoie HTTP 401.
- Importer `import-prices.json`, configurer le même credential et exécuter manuellement deux fois. Attendu : CSV accepté lors de la première exécution, `changed: 0` lors de la seconde à contenu identique.
- Importer `reports.json`, vérifier les trois heures Europe/Paris. Consulter l’exécution après chaque échéance activée.
- Si l’export Sheets est souhaité, suivre [AUTOMATION.md](AUTOMATION.md) avec un onglet dédié et vérifier le remplacement des lignes après deux exécutions.

Pour Alpha Vantage, essayer une seule cotation avec une clé gratuite et vérifier la source, le MIC, la devise et la fraîcheur avant élargissement.

## Meridian Web et Trade Republic

Après migration, lancer `./scripts/setup-code.sh` et ouvrir Meridian Web sur le port configuré. Créer le compte, ajouter une cotation vérifiée, importer le CSV de recette sur une instance isolée et ouvrir sa fiche. Créer un portefeuille PEA ou CTO et enregistrer un achat fractionnaire. Vérifier la déconnexion et le blocage des pages authentifiées.

Dans **Trade Republic**, importer `tests/fixtures/trade_republic_fr.csv` sous un alias de recette, vérifier l’aperçu puis valider. Attendu : dix opérations, comptes DEFAULT et PEA séparés, un transfert interne rapproché, frais et taxes visibles. Réimporter le même fichier sous le même alias. Les dix UUID doivent être reconnus et la couverture inchangée. Annuler l’un des imports. L’autre garde les opérations actives. Vérifier l’agrégat exporté depuis un rapport. L’essai réel s’effectue uniquement sur le serveur privé avec un autre alias.

## Migration d’une archive

Depuis l’instance de recette source, télécharger une archive **Application Meridian** avec un mot de passe réservé à la recette. Sur une VM ou un Docker indépendant avec la même version et une base vierge, choisir **Restaurer une archive Meridian** au premier accès. Vérifier le refus d’un mot de passe erroné, prévisualiser avec le bon, confirmer le même fichier puis se connecter avec le compte source. Contrôler les cours, positions et rapports et vérifier que la collecte Alpha Vantage n’a pas démarré automatiquement. Reprendre n8n et OAuth selon [RESTORE.md](RESTORE.md).

## Recette M24–M25

Après migration, vérifier que les portefeuilles historiques sont visibles sous **Meridian**. Créer un deuxième profil et vérifier que les portefeuilles, simulations et alias du premier ne s’y affichent pas. Créer une copie fictive et vérifier son exclusion de **Patrimoine consolidé**. Avec la fixture Trade Republic, configurer un portefeuille PEA et un CTO dans un même profil puis vérifier l’aperçu, la validation et l’annulation.

Dans le calculateur, saisir 10 unités à 10 EUR, une vente à 12 EUR et 1 EUR de frais fixes par sens, sans fiscalité. Le seuil avant impôt est de 10,20 EUR et le bénéfice de 18 EUR. Enregistrer et rouvrir le scénario. Pour la fiscalité et le courtage, sélectionner la version adéquate et vérifier ses sources et dates avant une analyse réelle.

## Recette M26 à M33 sur Raspberry Pi 5

1. Sauvegarder PostgreSQL et les secrets, puis exécuter `./scripts/update.sh` sur la branche de développement. Vérifier la migration 008 puis `docker compose -f compose.engine.yaml ps`.
2. Dans Veille instruments, ouvrir un instrument et vérifier les deux onglets. Sur une cotation dépourvue de fondamentaux récents, vérifier le signal Données insuffisantes en synthèse et la famille manquante dans les détails. Basculer l’interface entre français et anglais.
3. Ajouter un consensus synthétique sourcé sur une installation de recette, puis vérifier les objectifs et leur devise. Enregistrer un risque, actualiser la synthèse, ouvrir Alertes et vérifier que deux actualisations identiques créent un seul état.
4. Changer de profil et vérifier que la position, les frais, le seuil et l’historique correspondent au périmètre sélectionné. Télécharger le Markdown et le JSON et vérifier que le dossier standard ne contient ni la position ni les notes sans autorisation de partage.
5. Ouvrir Sources et événements → Macroéconomie, actualiser deux fois et contrôler l’horodatage et le cache. Importer le workflow n8n, affecter le Header Auth interne et lancer une exécution de recette. Vérifier la supervision et laisser le workflow désactivé jusqu’à validation locale.
6. Faire une archive complète sur une instance de recette, la restaurer sur une destination neuve et contrôler les volumes et identifiants des deux nouvelles tables. Pour Windows et macOS, refaire la recette sous Docker Desktop. Vérifier ARM64 sur le Raspberry Pi et AMD64 sur une instance distincte.
