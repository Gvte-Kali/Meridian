# Meridian · Investment Intelligence

Meridian est une application Web auto-hébergée pour suivre les cotations, tenir des portefeuilles manuels et traiter un relevé Trade Republic. PostgreSQL conserve les données et le moteur Python calcule les indicateurs. Il fonctionne sans API OpenAI et sans intégration à un courtier. Les services Engine et PostgreSQL restent sur le réseau Docker privé.

## Démarrer

Sur un hôte **sans installation Meridian** avec Docker Compose, Git et flock :

```bash
./scripts/install.sh --fresh
./scripts/diagnostic.sh
```

Ouvrir Meridian Web à l’adresse `http://localhost:8088`. Exécuter `./scripts/setup-code.sh` sur le serveur pour obtenir le code nécessaire à la création du compte administrateur. Les fournisseurs, l’import CSV et les portefeuilles se gèrent depuis le tableau de bord. L’éditeur n8n reste accessible séparément sur `http://localhost:5678`.

[Guide utilisateur](docs/USER_GUIDE.md) · [Import Trade Republic](docs/TRADE_REPUBLIC.md)

Sur le Raspberry Pi déjà équipé, suivre la [migration](docs/MIGRATION.md), puis la [recette](docs/VALIDATION.md).

## Données et commandes

- Déposer un export CSV autorisé sous `private/imports/prices.csv`. Voir le [format et les fournisseurs](docs/DATA.md). L’univers de 24 instruments est un [exemple](config/universe.example.csv) sans indication d’éligibilité PEA.
- Importer `workflows/diagnostic.json` et `workflows/import-prices.json` dans n8n. Pour chaque nœud HTTP interne, sélectionner un credential **Header Auth** avec le nom `Authorization` et la valeur `Bearer <ENGINE_API_TOKEN>`. Exécuter manuellement avant d’activer l’import horaire.
- Importer facultativement les workflows [rapports et export](docs/AUTOMATION.md).
- `scripts/start.sh` et `scripts/stop.sh` pilotent Meridian Web et l’Engine. `scripts/backup.sh` sauvegarde les deux bases. La [procédure](docs/MIGRATION.md) couvre aussi les secrets, le volume n8n et la restauration de test.
- `scripts/update.sh` récupère une avance rapide avec Git, reconstruit l’Engine et applique les migrations après saisie du mot de passe PostgreSQL. Revoir la [roadmap](ROADMAP.md) et le [journal](CHANGELOG.md) avant déploiement.

## API interne

Toutes les routes sous `/v1/` et `/readyz` requièrent le jeton Bearer. Depuis n8n, le service est joignable à `http://engine:8765`.

| Méthode et route | Résultat |
|---|---|
| `GET /healthz` | L’API répond. |
| `GET /readyz` | La table des prix est accessible. |
| `POST /v1/import` | Importe la totalité du fichier CSV monté et indique le nombre de lignes modifiées. |
| `GET /v1/listings` | Identité, dernière date et nombre d’observations par source et cotation. |
| `GET /v1/analysis?source=…&ticker=…&venue=…&currency=…` | Analyse des prix avec benchmark facultatif via les quatre paramètres préfixés `benchmark_`. |
| `GET /v1/report?edition=morning` | Date de génération à Paris, dernière séance importée et couverture. Éditions possibles : `morning`, `midday`, `closing`. |

Voir la [méthode de calcul](docs/DATA.md) et le [rapport de tests](docs/TEST_REPORT.md).

Les [modules de calcul locaux](docs/MODELS.md) couvrent les fondamentaux, le DCF, les multiples, le score et le backtest simple à partir d’entrées JSON fournies par l’utilisateur.

## Portabilité et restauration

[Linux](docs/INSTALL_LINUX.md) · [Windows Docker Desktop](docs/INSTALL_WINDOWS.md) · [macOS et Compose manuel](docs/INSTALL_MACOS.md)

La rubrique **Sauvegarde** exporte une archive chiffrée des données Meridian. Le premier démarrage d’une installation vierge propose la restauration. Consulter la [sauvegarde](docs/BACKUP.md), la [restauration](docs/RESTORE.md) et la [sécurité](docs/SECURITY.md), notamment pour reprendre n8n séparément.

## Rentabilité et profils

[Calculateur](docs/PROFITABILITY.md) · [Frais](docs/BROKER_FEES.md) · [Fiscalité](docs/TAXATION.md) · [Profils](docs/PROFILES.md) · [Portefeuilles](docs/PORTFOLIOS.md)

### Veille financière

Dans **Veille instruments**, ouvrez une cotation pour lire sa **Synthèse express** ou son **Analyse approfondie**. Les deux vues partagent l’évaluation de Meridian Engine. **Sources et événements** affiche les observations datées et le taux BCE. **Alertes** présente les changements d’évaluation par profil. Depuis la fiche vous pouvez télécharger un dossier de recherche Markdown ou JSON.

- [Interface et périmètre de la veille](docs/DASHBOARD.md)
- [Signaux, zones de prix et frais](docs/DECISION_ENGINE.md)
- [Sources et conditions d’utilisation](docs/DATA_SOURCES.md)
- [Validation sur Raspberry Pi](docs/VALIDATION.md)
