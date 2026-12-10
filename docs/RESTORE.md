# Restaurer sur une autre machine

1. Installer la même version de Meridian sur une machine ou VM distincte avec une base vierge. Garder les nouvelles adresses, ports, secrets SQL et jetons internes locaux.
2. Ouvrir le premier démarrage, choisir **Restaurer une archive Meridian**, puis choisir l’archive Application Meridian. Saisir son mot de passe et le code d’installation de la destination.
3. Vérifier la version, les composants et leurs compteurs dans l’aperçu. Sélectionner à nouveau le même fichier et confirmer la restauration.
4. Se connecter avec le compte de l’instance source. Contrôler watchlist, cours, portefeuilles et historique Trade Republic. Les clés externes récupérées sont rechiffrées avec la clé maîtresse de destination. La collecte Alpha Vantage reste en pause jusqu’à décision de l’administrateur.
5. Pour reprendre n8n, restaurer séparément sa base et son volume via une procédure opérateur sur une instance isolée et remettre la clé de chiffrement d’origine. Vérifier les credentials OAuth, les URI de callback et les workflows avant de réactiver les déclenchements. Certains jetons Google nécessitent une nouvelle autorisation. Garder une seule instance d’automatisation active pendant la bascule.

La validation et l’insertion suivent une transaction PostgreSQL. Une destination contenant des données applicatives est refusée. Pour revenir en arrière, rediriger l’accès utilisateur vers l’instance précédente et suspendre les tâches de la destination. Ne supprimer la sauvegarde et l’ancienne instance qu’après vérification de la reprise.

La restauration d’une base de recette à partir d’un dump émis par un opérateur suit [MIGRATION.md](MIGRATION.md). La Web accepte uniquement le format chiffré Meridian au manifeste compatible.
