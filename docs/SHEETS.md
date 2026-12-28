# Google Sheets facultatif

Activer Google Sheets API pour un compte de service et partager en écriture un classeur privé dédié par utilisateur et profil. Vérifier les droits dans la console Google. Ne pas publier le classeur. Créer les onglets choisis parmi Positions, Patrimoine, Comptes, Plans, Instruments, Statistiques, Watchlist, Allocations, Synchronisation, Budget et Transactions. Créer Analyses séparément pour les rapports. Meridian interdit son écriture.

Dans Paramètres → Google Sheets, sélectionner les onglets et fournir le JSON du compte de service. Seules les positions sont présélectionnées. Les transactions du journal exigent un accord supplémentaire. Les colonnes A à F des onglets cochés sont remplacées ensemble par des cellules texte. Décocher un onglet ne supprime pas les données envoyées auparavant. Les opérations du courtier ne sont pas incluses dans Transactions. Limite interne de 2 Mo pour la requête. Le dernier envoi réussi est mémorisé par utilisateur et profil. Vérifier dans le classeur avec des exemples fictifs avant envoi réel.

Pour une répétition quotidienne, cocher la planification avant un premier envoi réussi. Depuis le répertoire du projet, programmer cette commande avec le planificateur de l’hôte en remplaçant les deux numéros par utilisateur et profil affichés. Conserver le JSON hors dépôt avec accès restreint au propriétaire. La clé transite sur l’entrée standard et n’est pas écrite en base.

```bash
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml exec -T app python -m portfolio.exports 1 1 < /chemin/prive/google.json
```

Révoquer dans les paramètres et retirer la tâche pour arrêter. Un échec renvoie un statut non nul. Attendre le prochain cycle ou relancer manuellement, sans boucle de tentatives. Une requête distante peut bloquer temporairement les écritures SQLite. Aucun envoi réel effectué en recette.

Dans Investissements → Fiche instrument, choisir le titre, la série et la période. Ouvrir Préparer une analyse ChatGPT, sélectionner le type d’analyse et copier le texte après relecture. Le texte mentionne les onglets du dernier envoi de cet utilisateur pour ce profil. Aucun accès Google ou ChatGPT n’est déduit. Le navigateur propose la sélection manuelle si le presse-papiers est indisponible.
