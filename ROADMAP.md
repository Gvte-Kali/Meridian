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

Les preuves et limites d’exécution figurent dans [TEST_REPORT.md](docs/TEST_REPORT.md).
