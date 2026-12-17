# Meridian Lite — état de la version de recette

Les phases sont regroupées pour la recette demandée. La validation humaine et matérielle reste ouverte.

| Phase | Disponible | Reste à faire |
|---|---|---|
| M00 | Calcul des seuils, audit, copie SQLite | Validation du modèle de règlement |
| M01 | Application FastAPI, SQLite versionnée, diagnostic et interface française | Distribution native et migrations Alembic |
| M02 | Administrateur local, profils, archivage et portefeuilles | Permissions multi-utilisateurs, gestion avancée des enveloppes |
| M03 | Instantanés, achats, ventes, dividendes, cours manuels | Places, cotations multiples et autres devises |
| M04 | CSV Trade Republic FR en EUR, aperçu, déduplication et annulation | XLSX après confirmation du format, autres courtiers, correspondances personnalisées |
| M05 | Titres, coût, gains, concentration par position et récapitulatif des profils | Liquidités certifiées, historique patrimonial, ventilation géographique et sectorielle |
| M06 | Objectifs par paliers, simulation partielle, suivi manuel | Réconciliation des exécutions, réservations de quantités |
| M07 | Frais fixes et proportionnels saisis | Grilles datées, fiscalité sourcée, change et spread |
| M08 | Épargne programmée, capital cible et inflation | TWR, XIRR, simulations de dividendes et renforcement |
| M09 | Cours manuels partagés par ISIN | Fournisseurs, licences, cache et cotations horodatées |
| M10 | Copie SQLite chiffrée, restauration sur base neuve | Test interplateforme, migration de l’ancienne édition |
| M11 | Export manuel des positions d’un profil vers Sheets | Validation Google, autres onglets, planification et historique complet |
| M12 | Interface responsive, thème, manifeste, Compose et guide Tailscale | Installation PWA complète et recette HTTPS |
| M13 | Tests Linux AMD64 et Chromium | CI multiplateforme et qualification Pi 3/4/5 |

Évolution : CTO/PEA/Livret A par profil, compte courant optionnel, solde manuel, simulateur libre et ordres séparés. Recette et tests à effectuer ; les flux bancaires CSV ne certifient pas un solde.

GUI : navigation secondaire, tableaux filtrables, simulation par enveloppe, métadonnées locales. À faire : fournisseur fiable de noms/tickers/logos par ISIN et place ; backfill automatique des anciens imports ; test navigateur et Pi. Frais PEA à confirmer sur grille spécifique au courtier.

Référentiel instruments : étudier OpenFIGI pour la correspondance ISIN/place/ticker, sources émetteurs pour les noms et logos autorisés, cache SQLite local et synchronisation explicite. Aucun fournisseur retenu ni quota validé à ce stade.

IR01/IR02 : cache OpenFIGI v3, choix des correspondances et configuration GUI implémentés. Cours horaires : connecteur Twelve Data expérimental sur cotation EUR confirmée, clé distincte ; couverture/licence et recette à valider. Logos automatiques non implémentés.

Résolution EUR OpenFIGI et logos Commons exact ISIN/CC0 ou domaine public : implémentation initiale à tester. Yahoo automatique non retenu sans permission préalable ; cours sans clé non résolus.

Dashboard épargne et clôtures EODHD quotidiennes : implémentation à valider sur Pi et avec clé gratuite. Marge de sécurité par transaction.

M08 — Projection multi-portefeuilles : onglet dédié, intérêts composés, inflation, graphique annuel et tableaux. Recette humaine et automatisée à effectuer.

### Refonte interface et importations
- [x] Code : identité SVG, navigation, paramètres avancés, historique et suppression sélective, compte courant et calendriers.
- [ ] Recette automatisée et manuelle sur données fictives.
- [ ] Captures réelles et révision complète de la documentation.

- [ ] Recette ergonomie des imports, projection et heure locale.
- [ ] Gestion multi-utilisateurs : authentification, révocation, migration et tests de sécurité.

- [x] Implémentation gestion des administrateurs web/CLI et migration.
- [ ] Recette de migration, révocation, accès CLI hors service et préservation des patrimoines.
