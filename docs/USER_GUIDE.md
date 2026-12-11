# Guide Meridian Web

## Installer sur Linux

Prérequis : Docker avec le plugin Compose, Git, flock et un serveur AMD64 ou ARM64. L’installateur vérifie l’architecture, l’accès à Docker et l’espace du checkout. Vérifiez aussi l’espace du démon Docker, surtout s’il stocke ses images sur un autre système de fichiers. Le Compose neuf réserve jusqu’à 1 Go pour PostgreSQL et 1,5 Go pour n8n.

Sur un serveur vierge, après avoir cloné le dépôt, lancer depuis sa racine :

```bash
./scripts/install.sh --fresh
./scripts/setup-code.sh
```

Ouvrir `http://localhost:8088` sur le serveur ou au travers d’un tunnel SSH vers son loopback. Créer le compte Meridian avec le code affiché puis se connecter. Les tâches facultatives du tableau de bord restent disponibles après fermeture de la session.

Pour le Raspberry Pi déjà équipé, suivre [la migration](MIGRATION.md). Depuis un checkout phase 1 déjà déployé, reprendre le `.env` existant et utiliser le mode `--engine-only`.

## Accès privé

Meridian Web écoute par défaut sur `127.0.0.1:8088`. Garder cette liaison pour Tailscale Serve et activer les cookies sécurisés dans le `.env` de Meridian :

```dotenv
WEB_BIND_IP=127.0.0.1
WEB_PORT=8088
WEB_SECURE_COOKIE=true
```

Vérifier la configuration Serve existante avant de choisir un chemin ou un listener. Sur un tailnet sans listener HTTPS sur 443, la commande suivante publie uniquement vers le tailnet :

```bash
tailscale serve --bg --https=443 http://127.0.0.1:8088
./scripts/start.sh
tailscale serve status
```

Utiliser le nom HTTPS fourni par Tailscale et conserver Funnel désactivé. En LAN privé, renseigner l’adresse locale explicite dans `WEB_BIND_IP` avec TLS via un reverse proxy. Si le proxy réécrit l’en-tête `Host`, le configurer pour préserver le nom auquel le navigateur soumet le formulaire. L’accès HTTP initial sert au loopback ou au tunnel SSH. Les ports PostgreSQL et Engine restent internes à Docker.

## Utilisation quotidienne

1. **Watchlist** : saisir un ticker, un MIC et une devise vérifiés. Un ISIN valide ne désigne pas à lui seul une place. La recherche porte sur les entrées enregistrées.
2. **Importer** : déposer un export CSV de cours autorisé depuis la Watchlist. Vérifier la correspondance exacte source, ticker, MIC et devise. Le mode Démonstration affiche une série synthétique séparée.
3. **Fournisseurs** : enregistrer la clé facultative et le quota Alpha Vantage. Pour les cotations de source `alpha_vantage`, renseigner leur symbole fournisseur à la création, puis tester et importer. La collecte périodique vérifie l’intervalle par cotation et le quota global par jour UTC. Une tentative échouée consomme aussi une réservation du quota.
4. **Fiche et comparateur** : consulter la provenance, la fraîcheur, les rendements et les indicateurs. Importer des hypothèses de calcul dans la fiche avec le [format JSON](MODELS.md) documenté. Les valeurs estimées et les scores sont datés.
5. **Portefeuilles** : créer un PEA ou un CTO, puis saisir ou importer des opérations manuelles au format de l’export Web. La base du prix moyen inclut les frais. Le taux de change saisi s’applique aux opérations en devise et la valeur de marché actuelle en EUR nécessite des cours EUR. Un second import du CSV de portefeuille manuel ajoute les opérations une seconde fois. L’import Trade Republic a son propre écran et gère la déduplication.
6. **Trade Republic** : déposer le relevé privé et contrôler son aperçu avant validation. Voir [le format et les limites](TRADE_REPUBLIC.md).
7. **Rapports** : générer les éditions à la demande ou activer les horaires n8n. Les archives sont exportables en JSON.

## Configurer n8n et Sheets

Créer le compte propriétaire dans l’éditeur n8n. Importer les JSON depuis `workflows/` via l’interface d’import prise en charge, puis créer un credential **Header Auth** avec la valeur du jeton `ENGINE_API_TOKEN` du serveur. L’installateur ne crée pas de compte n8n. Créer une clé dans les paramètres personnels de l’éditeur, puis l’enregistrer sur la page **Automatisation** de Meridian pour afficher les workflows disponibles, les activer et consulter leurs exécutions. Déclenchement manuel et changements des horaires s’effectuent dans l’éditeur n8n. L’[API publique](https://docs.n8n.io/api/api-reference/) fournit ces opérations pour les workflows installés.

Pour Sheets, associer un credential Google OAuth dans les workflows d’export, conformément à [AUTOMATION.md](AUTOMATION.md). Choisir un onglet dédié par export. L’export Trade Republic est limité au nombre d’opérations actives et aux dates de couverture.

## Sauvegardes et accès

Utiliser `./scripts/backup.sh` depuis le serveur et conserver le fichier `.env` séparément, avec des droits stricts. La clé maîtresse du `.env` est nécessaire pour déchiffrer les clés sauvegardées dans la base. Les exports CSV bancaires n’ont pas à rester sur le serveur après validation. Pour une restauration d’essai, suivre [MIGRATION.md](MIGRATION.md).

## Langue de l’interface

Meridian s’affiche en anglais au premier accès. Dans **System → Settings**, choisir **Français** dans le menu **Interface language**, puis cliquer sur **Save language**. Une fois l’interface en français, le même menu se trouve dans **Système → Configuration → Langue de l’interface**. Pendant le premier démarrage, le menu sert à choisir la langue avant de créer le compte. La préférence est ensuite enregistrée dans la base Meridian et s’applique aussi à la connexion, après un redémarrage ou depuis un autre navigateur. Seul un administrateur connecté peut la modifier dans la configuration.

### Déclarer ses positions sans CSV

Dans **Portefeuilles → Ajouter une position existante**, choisissez le portefeuille et indiquez l’ISIN, la quantité totale détenue, le prix moyen d’achat par unité frais inclus et la date à laquelle ces données sont valables. La saisie se fait sans nom de titulaire, relevé ou fichier CSV.

Sélectionnez une cotation correspondant à cet ISIN ou ajoutez-en une dans le même formulaire avec son nom, son ticker, sa place et sa devise. Le pays et le secteur restent facultatifs. Pour une cotation hors EUR, indiquez le taux de conversion du prix de revient en euros. Meridian affiche le nombre de lignes détenues, la quantité, le prix moyen et le coût par ligne. La valorisation de marché dépend des cours disponibles.

Cette saisie représente un solde d’ouverture. Meridian refuse une deuxième position initiale pour la même cotation dans le même portefeuille et les opérations datées d’avant son ouverture. Enregistrez ensuite les achats, ventes et dividendes dans **Saisir une opération**.
