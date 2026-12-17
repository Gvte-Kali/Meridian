# Architecture cible et audit M00

Le dépôt de départ 30ecb67 sépare le rendu FastAPI et un service Engine avec PostgreSQL, workflows n8n et sauvegarde propre à son schéma. Les scripts de démarrage et le dimensionnement de cette pile ne conviennent pas comme base de déploiement Lite. Les chemins du tableau renvoient à [l’archive Git](https://github.com/Gvte-Kali/Meridian/tree/30ecb67).

| Existant | Décision |
|---|---|
| engine/trade_republic.py | Reprendre le contrat CSV français et les tests synthétiques après revue du traitement des montants et des transferts. XLSX attend un format vérifié. |
| engine/profitability.py | Utiliser les cas de référence pour vérifier le calcul de revente. Séparer frais estimés et fiscalité du retrait. |
| engine/workspace.py | Remplacer les agrégations monétaires en float. Séparer le périmètre profil des données de marché communes. |
| engine/archive.py | Prévoir une passerelle explicite avec aperçu et rapprochement des totaux. |
| web et workflows | Remplacer la navigation complexe et les tâches externes par quatre rubriques et des tâches idempotentes internes. |

## Cible Lite

Un processus Uvicorn local. Les vues Jinja2 et HTMX ainsi que REST /api/v1 appellent les mêmes cas d’usage Python. Le domaine ignore HTTP, les fournisseurs et SQLite. Les adaptateurs SQLAlchemy 2 et Alembic assurent la persistance et les migrations. Les écritures sont transactionnelles et les accès filtrés par utilisateur et profil. Un compte utilisateur peut administrer plusieurs profils, chaque portefeuille appartient à un profil.

Le mode natif écoute sur la boucle locale. Le mode serveur cible un conteneur, un volume privé et HTTPS via Tailscale Serve. Les interfaces partagent le même domaine. L’intégration Sheets sera un export facultatif par profil avec permissions explicites. Standard conserve cette architecture. Un changement vers PostgreSQL et des workers dépendra des mesures de concurrence.

[Décision de précision et stockage](docs/adr/0001-lite.md)
