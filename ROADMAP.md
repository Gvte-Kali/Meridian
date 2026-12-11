# Roadmap Meridian

| Phase | État de cette livraison | Reste à faire |
|---|---|---|
| M00–M02 · Socle | Audit Pi consigné dans AGENTS.md. Compose neuf et adoption séparée, Engine, API authentifiée, migration et diagnostic n8n. | Recette sur le Pi, avec ses fichiers historiques et ses secrets. |
| M03–M06 · Données | CSV validé, adaptateur Alpha Vantage compact manuel, provenance par série, import idempotent et univers de 24 exemples. | Test avec une clé et des données autorisées, ISIN et référentiel, suivi des quotas multi-instruments, intrajournalier, fondamentaux, dividendes, splits et PEA/CTO. |
| M07–M08 · Prix | Rendements bruts 1/3/5/10 ans et MAX, CAGR, drawdown, volatilité, RSI, MACD, SMA, Bollinger, ATR, bêta, corrélation, extrêmes, niveaux de prix et variation exceptionnelle. | Rendement total, ajustements et validation sur des séries financières complètes. |
| M09–M12 · Fondamentaux, valorisation, score, backtest | Modules JSON locaux testés sur entrées synthétiques : ratios, DCF à trois scénarios, multiples, score versionné et simulation SMA mono-cotation. | Sources et datation des états financiers, calibration sectorielle, backtests multi-actifs avec délistages, intégration PostgreSQL et n8n. |
| M13 · Sheets | Export de l’inventaire des cotations dans un onglet dédié, sur déclenchement manuel. | Recette OAuth utilisateur et tableaux métier. |
| M14 · Rapports | Trois workflows planifiés dans un export n8n et métadonnées JSON. | Vérifier les déclenchements sur le Pi et enrichir les charges avec les analyses et positions pertinentes. |
| M15 · Exploitation | Scripts d’administration, recette, sauvegarde et restauration vers une base neuve. | Charge, restauration complète sur hôte séparé et revue de la configuration réseau du Pi. |

| M16 · Meridian Web | Application FastAPI/Jinja2, thème sombre responsive, graphiques Canvas, compte propriétaire, sessions, CSRF et limites de connexion, interface anglaise ou française. | Recette Pi et HTTPS Tailscale. |
| M17 · Administration | Assistant reconstitué à partir de l’état durable, saisie de cotations vérifiées, clés chiffrées, quotas et collectes périodiques Alpha Vantage. | Validation avec clé réelle, autres fournisseurs et référentiel automatique. |
| M18 · Dashboard financier | Watchlist filtrable, comparateur, fiche avec graphiques, snapshots de score et valorisation, portefeuilles manuels PEA/CTO et CSV. | Conversion FX des valorisations, performance historique de portefeuille, dividendes/splits de marché et intégration des backtests au tableau de bord. |
| M19 · Automatisation | État n8n, API Community pour consultation/activation des workflows Meridian, archives et exports de rapports. | Recette réelle de l’API et OAuth, fréquences et exécutions avancées dans l’éditeur n8n. |
| M20 · Distribution | Images Engine et Web, installateur étendu, contrôles et procédure d’adoption du Pi. | Installation complète avec n8n sur Raspberry Pi et restauration complète de reprise après sinistre. |
| M21 · Trade Republic | Parseur natif FR, aperçu, déduplication et conflit UUID, annulation par lot, couverture, positions et flux, rapprochement prudent des transferts, export des seuls agrégats. | Recette avec le CSV privé sur le Pi, vérification des nouveaux types à leur réception, référentiel de cotations autorisé. |

| M22 · Portabilité multiplateforme | Conteneurs Linux pour les quatre services, bootstrap partagé, script PowerShell, procédure macOS, profils redémarrage Server et Desktop, réglages CPU/mémoire/ports. | Validation Linux ARM64, Windows/WSL2, Mac Intel et Apple Silicon, NAS/UmbrelOS et distribution multiarchitecture. |
| M23 · Backup, Restore & Migration | Export Web Meridian et sous-ensembles, format v1 AES-GCM, aperçu, restauration transactionnelle sur base vierge, conservation des dumps SQL opérateur. | Archive intégrale n8n/volume, transferts volumineux, restauration sélective et bascule sur instance existante, planification, progression, rétention et récupération automatique. |

Les preuves et limites d’exécution figurent dans [TEST_REPORT.md](docs/TEST_REPORT.md).

| Phase | État de cette livraison | Reste à faire |
|---|---|---|
| M24 — Profitability Intelligence | Moteur Decimal, seuils et cibles nets, comparaisons de montants/enveloppes/ordres, renforcement, hypothèses datées, édition et simulations Web. | Grille officielle Trade Republic France, rapprochement automatique des frais historiques Trade Republic avec les simulations, fiscalité individualisée et scénarios d’opportunité en série. |
| M25 — Multi-Profile & Portfolio Management | Migration vers profil par défaut, sélection et administration de profils, portefeuilles manuels par périmètre, copie fictive, consolidation, watchlists, import Trade Republic avec destinations, archive intégrale et CSV de positions. | TWR/XIRR, trésorerie virtuelle, allocation et signaux personnalisés, tâches n8n/Google Sheets personnalisées et import sélectif de profil avec résolution des conflits. |
