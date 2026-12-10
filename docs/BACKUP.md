# Sauvegarder Meridian

Depuis **Sauvegarde**, un administrateur choisit le périmètre et saisit deux fois un mot de passe de 12 caractères minimum. Le navigateur télécharge une archive `.meridian` chiffrée.

| Export | Contenu |
|---|---|
| Application Meridian | Compte Meridian, instruments, cours, snapshots, portefeuilles, imports Trade Republic, rapports, activités, configuration fournisseur et clés Alpha Vantage/n8n enregistrées dans Meridian. |
| Données de marché | Watchlist, cours, snapshots d’analyse et rapports. |
| Portefeuilles et Trade Republic | Cotations référencées, portefeuilles et opérations manuelles, événements Trade Republic et provenance des lots. |
| Watchlist | Référentiel de cotations et état du suivi. |

Les archives Web sont limitées à 8 Mio et excluent les sessions, les aperçus d’import non confirmés et le flux de démonstration. La restauration Web prend en charge les archives **Application Meridian** sur une base vierge. Les exports partiels servent à conserver ou examiner un périmètre de données.

## Sauvegarde d’exploitation à plus grande échelle

`./scripts/backup.sh` crée des dumps logiques avec `pg_dump -Fc` pour les bases Meridian et n8n. Les dumps restent en clair dans un répertoire privé. Pour reprendre n8n, sauvegarder également son volume persistant, les fichiers de configuration et la clé `N8N_ENCRYPTION_KEY`, en coordonnant les sauvegardes pendant un arrêt de n8n. Conserver le tout chiffré sur un support séparé selon [MIGRATION.md](MIGRATION.md). Les documents Google restent dans le compte Google existant.

Les sauvegardes automatiques, la rétention, les archives Web de grande taille et l’export n8n intégré au navigateur restent en M23. L’installateur actuel ne dispose pas d’une clé de récupération pour tâches automatiques.
