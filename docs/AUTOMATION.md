# n8n, rapports et Google Sheets

Importer les JSON depuis l’éditeur n8n et associer le credential Header Auth aux nœuds HTTP internes. L’activation dépend d’un premier test manuel et du succès du diagnostic. Le workflow d’import relit à H+5 le CSV disponible. Programmer en amont un export autorisé si nécessaire. Les HTTP 4xx/5xx produisent des exécutions en erreur dans n8n. Pour une notification externe, configurer localement un workflow Error Trigger avec le canal de destination choisi.

Le workflow de rapports appelle l’Engine à 08h00, 15h00 et 22h30 Europe/Paris. Ses sorties sont disponibles dans les exécutions n8n selon les paramètres de conservation. Chaque sortie inclut l’édition, l’heure à Paris, la dernière date de prix connue et le nombre de cotations. Les champs constituent les métadonnées du rapport, que l’utilisateur peut partager avec ChatGPT pour compléter le contexte.

## Snapshot Google Sheets

1. Créer un classeur privé et un onglet dédié vide, suffisamment grand pour les cotations. Le workflow remplacera les valeurs des colonnes A à F sur tout cet onglet. Le formatage et les autres onglets sont préservés.
2. Configurer un credential **Google Sheets OAuth2 API** dans n8n avec une autorisation d’écriture et l’API Google Sheets activée. Dans le workflow `sheets.json`, associer ce credential au dernier nœud, puis renseigner l’identifiant du classeur et le `gid` numérique de l’onglet dans le nœud de configuration.
3. Exécuter manuellement. Vérifier les six colonnes `source`, `ticker`, `venue`, `currency`, `as_of`, `observations`. Le nombre de lignes doit correspondre à la réponse `/v1/listings`, plus l’en-tête. Le remplacement des anciennes lignes s’effectue par une unique requête Google Sheets `batchUpdate`.

Le périmètre actuel couvre l’inventaire et la fraîcheur des cours. Les tableaux de portefeuille PEA/CTO, signaux, valorisations et alertes nécessitent les modèles et les données correspondantes. PostgreSQL reste la source de vérité.

## Couverture Trade Republic

`sheets-tr-coverage.json` suit la configuration Sheets ci-dessus avec son propre onglet. Le workflow appelle `/v1/trade-republic-summary` et exporte uniquement les colonnes `active_events`, `from`, `to`. Les rapports JSON incluent le même objet `trade_republic`. L’import de relevés reste dans Meridian Web.

## Rapports et Sheets par profil

Dans le profil, renseigner l’autorisation d’export, puis importer `reports-profiles.json` ou `sheets-profiles.json`. Remplacer `REPLACE_WITH_PROFILE_ID` dans chaque URL Engine par l’identifiant du profil. Associer le credential Header Auth habituel. Le premier workflow prépare les éditions à 08h00, 15h00 et 22h30 Europe/Paris. Le second met à jour manuellement un onglet ou un classeur dédié au profil avec les paramètres OAuth habituels. Répéter la configuration du workflow pour chaque profil autorisé. Les deux utilisent les données déjà disponibles et ne déclenchent aucune collecte supplémentaire.

Les sorties transportent des identifiants de profil et de portefeuille. Seuls les portefeuilles réels sont exportés. L’autorisation **Totaux** omet les positions. Aucun relevé, identifiant bancaire, secret ou historique brut ne figure dans les sorties. La consolidation extérieure nécessite une sélection explicite des profils et reste à configurer séparément.
