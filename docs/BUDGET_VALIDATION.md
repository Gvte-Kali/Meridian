# Recette du budget et des échéances

Branche fix/budget-validation issue de 68dfe56. **NO-GO pour une mise à jour immédiate du Pi.** Données synthétiques uniquement, aucune intervention sur la production.

## Dernier mois de prélèvement (inclus)

Budget → Budget prévisionnel → Échéances ou Virements internes → Gérer → Modifier la durée. Pour une échéance terminée, revenir à son dernier cycle. Les plans d’épargne ont aussi ce réglage dans leur détail. Choisir le mois civil ou « Sans date de fin ». Le sélecteur natif suit la langue du navigateur. La date prévue s’affiche dynamiquement. Suspensions, exceptions et cadences hebdomadaires, bimensuelles ou trimestrielles restent prioritaires.

Le serveur conserve la fin du mois civil. Le 15 mars reste dû si mars est inclus. Un 31 devient le 28 février 2027 ou le 29 février 2028. Avec un salaire le 28, le 31 décembre 2026 figure dans le cycle de janvier 2027 (28 décembre au 27 janvier). Durée modifiable sans changer identifiant, versions futures, exceptions ni rapprochements. Refus des formulaires obsolètes, réductions rétroactives et suppressions de paiements rapprochés, partiels ou confirmés. Une prolongation peut réactiver des versions conservées.

La migration transactionnelle crée une copie locale avant modification sur base existante concernée. Elle conserve les dates initiales modifiées dans recurring_end_migration et saving_plan_end_migration. Les dates supplémentaires restent prévisionnelles. Cas synthétique vérifié, fin au 10 février 2028 et jour 31 donnent le 29 février 2028. Contrôler les avertissements du prévisionnel et des plans. Le nombre réel sur le Raspberry Pi est inconnu. Inspection locale sur copie uniquement, par identifiant.

    SELECT * FROM recurring_end_migration WHERE extra_dates <> '';
    SELECT * FROM saving_plan_end_migration WHERE extra_dates <> '';

## Anomalies et corrections

- Initialement 54 succès et 4 échecs dans tests/. Fixtures comptes remises dans l’ordre réel des migrations. Distinction entre règlement fixe et reste variable de 7,50 € après paiement de 92,50 € sur 100 €. Tests HTTP et Chromium adaptés aux nouveaux onglets.
- Conservation de l’historique à l’arrêt d’une série, protections des paiements, rappels partiels, transferts en transit, contributions, épargne, cycle dans les vues lecteur et patrimoine. Gestion des filtres de dates invalides et contrôles XLSX renforcés.
- Une dépense du jour est incluse par défaut dans la référence. Cocher la case si elle en est absente. La correction est liée à cette valorisation et intervient une seule fois après rapprochement du même jour. Une nouvelle référence la remplace. Une écriture sans déclaration reste soumise à la convention de fin de journée.
- Journal bancaire et déclarations en attente réunis en SQL, classement décimal et pagination de 50 lignes. Titres séparés. Test Docker AMD64 de 10 000 écritures plus une déclaration, tri par montant en page profonde puis recherche en 124 ms en mémoire. Mesure hors rendu HTTP, non extrapolable au Pi.
- Contrôles CSV et XLSX synthétiques, doublons, chevauchements, récupération de libellés, profils, règles exactes et ambiguïtés. Les déclarations sont rapprochées avant les règles. Une correspondance unique de même montant à trois jours près peut rester fortuite.
- Sécurité vérifiée sur des cas ciblés de CSRF, isolation lecteur et profils, saisies HTML échappées, filtres invalides, archives et accès sans session. Aucune certification exhaustive de sécurité. Aucune dépendance applicative ajoutée.

| Étape vérifiée en EUR | Connu | Estimé | Courses restantes | Réservé | Disponible |
|---|---:|---:|---:|---:|---:|
| Solde de départ | 680,60 | 680,60 | 200 | 473 | 207,60 |
| Déclaration de 80 | 680,60 | 600,60 | 120 | 393 | 207,60 |
| Import rapproché | 600,60 | 600,60 | 120 | 393 | 207,60 |
| Annulation du lot | 680,60 | 600,60 | 120 | 393 | 207,60 |

Réserve initiale de 23 + 150 + 200 + 100. Disponible = solde estimé moins réserve. Les enveloppes sans jour précis restent hors du minimum quotidien. Tests complémentaires sur dépassement, remboursement, dépenses non provisionnées, changement de salaire de 1 980 à 2 100 en mars 2027 et changement de cycle.

## Exécutions

- python3 -m pytest -q sur les 36 fichiers de tests suivis, **155 réussis, 0 échec, 0 ignoré** et 4 sous-tests réussis. La première collecte globale rencontrait 20 erreurs dans des copies privées hors Git. pytest.ini cible portfolio et tests. Aucun test suivi désactivé.
- python3 -m unittest discover et python3 -m unittest discover -s tests donnent 59 et 92 succès. Mêmes résultats via bash tests/run_review.sh meridian-budget-check-app en Docker sans réseau. Les 21 tests de la commande CI passent localement. Ces exécutions recouvrent pytest.
- Compilation Python, analyse syntaxique de 30 templates Jinja, node --check sur app.js et les deux scripts Chromium, configuration Compose et cinq scripts tests/verify_*.py réussis. Archive chiffrée avec comparaison de 13 tables alimentées et vérification distincte du patrimoine. Sheets simulé uniquement.
- Playwright Chromium, tests/ux.cjs et tests/browser.cjs réussis. 13 routes sur 320, 360, 375, 390, 430, 768, 1024, 1440 et 1920 px, sans débordement global détecté. Navigation, tri, recherche, thèmes, aperçu d’import, positions, enveloppe, déclaration, modification, suppression, fin et prolongation sans terme. Une capture intermédiaire a échoué avant stabilisation de la page. Relance complète réussie. Tous les dialogues, combinaisons de thèmes, contrastes et navigateurs mobiles réels ne sont pas couverts.
- [Journal](budget-validation/390-11.png) · [Dépenses](budget-validation/expenses.png) · [Dernier prélèvement](budget-validation/term.png).
- GitHub Actions sur main, exécutions 52306750851 et 52306742852 interrompues à la récupération de la référence Git avant Python.

## Déploiement et limites

Image AMD64 construite, projet Compose isolé meridian-budget-check sur 127.0.0.1:8117, santé HTTP OK. Volume initialisé avec l’image antérieure ae080dfc2ffb, compte de 680,60 et débit de 80 retrouvés après migration et redémarrage, résultat 600,60. Copie avant migration présente, intégrité SQLite OK, aucune violation de clé étrangère. UID 10001, base 0600. Création vierge, migrations répétées, échec de sauvegarde et préservation de l’administrateur testés. Instance arrêtée, volumes conservés.

CLI start, stop, restart et status sur le projet temporaire au moyen d’un chemin de recette. URL Serve avec réponse Tailscale simulée et parseur réel. Update avec Git et installateur simulés. Gestion utilisateur Python en conteneur sur base temporaire, ajout, renommage, désactivation, activation, mot de passe, liste et suppression avec saisies simulées. Pas de test de l’installation privilégiée dans /opt/meridian-lite, du réseau Tailscale réel, d’ARM64 ni d’un retour complet vers l’ancienne image sur Pi.

## Avant toute mise à jour

1. Relever le commit installé. Conserver la configuration et une copie hors machine. Depuis /opt/meridian-lite, avec un nom disponible, exécuter les deux commandes ci-dessous. Garder la phrase séparément. La copie SQLite automatique en clair reste sensible.

       docker compose -p meridian-lite exec app python -m portfolio.admin backup
       docker compose -p meridian-lite cp app:/data/transfer.bin ./meridian-avant.bin

2. Tester la restauration avec le code initial dans un projet distinct selon [MIGRATION.md](MIGRATION.md), en utilisant le fichier sauvegardé comme transfer.bin. Vérifier utilisateurs, soldes, positions, échéances et lots. Ne jamais écraser le volume initial.
3. Sur un clone ARM64 isolé, construire la branche, vérifier la santé puis les anciennes fins et les dates supplémentaires. Tester les rapprochements à cheval sur deux cycles et les règles de commerçants. Rejouer les quatre lignes du tableau et vérifier la persistance après redémarrage.
4. Essayer mars inclus, février bissextile et Sans date de fin. Vérifier le téléphone, les notifications et l’URL privée. Attendre la revue humaine et la fusion autorisée avant meridian update.
5. En cas d’écart, arrêter l’instance mise à jour, conserver ses volumes et restaurer l’archive antérieure avec le commit d’origine sur volume vierge. Ne basculer qu’après comparaison des données.

La première exécution de la PR (52309911402) échouait aussi avant Python. La référence de fusion existe bien sur le serveur. Le dépôt utilise le format Git SHA-256. Remplacement de checkout v4 par v7.0.1 épinglée, qui détecte le format avant git init. Consulter le dernier contrôle de la PR pour le résultat distant.

## Inventaire de la branche

- .github/workflows/meridian-tests.yml
- docs/BUDGET_VALIDATION.md
- docs/budget-validation/390-11.png
- docs/budget-validation/expenses.png
- docs/budget-validation/term.png
- portfolio/accounts.html
- portfolio/accounts.py
- portfolio/admin.py
- portfolio/app.py
- portfolio/bank_csv.py
- portfolio/banking.py
- portfolio/budget.html
- portfolio/budget.py
- portfolio/duration.html
- portfolio/envelopes.html
- portfolio/envelopes.py
- portfolio/evolution.html
- portfolio/fund.html
- portfolio/fundamentals.html
- portfolio/goals.html
- portfolio/inbox.html
- portfolio/index.html
- portfolio/journal.py
- portfolio/operations.html
- portfolio/plans.html
- portfolio/plans.py
- portfolio/quick_expense.html
- portfolio/reader.html
- portfolio/reader.py
- portfolio/reminders.py
- portfolio/rule.html
- portfolio/schedule.html
- portfolio/schedule.py
- portfolio/static/app.js
- portfolio/static/style.css
- portfolio/terms.py
- portfolio/wealth.py
- pytest.ini
- tests/browser.cjs
- tests/run_review.sh
- tests/test_accounts.py
- tests/test_banking.py
- tests/test_budget_validation.py
- tests/test_duration.py
- tests/test_m10.py
- tests/test_m10_imports.py
- tests/ux.cjs
- tests/verify_m10_archive.py
- tests/verify_wealth.py
