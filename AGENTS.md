# Meridian — Personal Wealth Intelligence

Suivre docs/ROADMAP.md, docs/ARCHITECTURE.md et docs/DEVELOPMENT_STATUS.md pour la refonte. Travailler sur refactor/personal-wealth-intelligence. Ne pas pousser sur main ni fusionner. Tests automatisés par module et recette humaine différée à la fin. Préserver les volumes et données existants. Aucun déploiement sur le Raspberry Pi sans instruction. Tous les scripts Bash commencent par #!/usr/bin/bash.

Cible minimale Raspberry Pi 3 de 1 Go, SQLite, un processus. Domaine Python indépendant, Decimal, entrées datées et sourcées, budget supplémentaire nul. Aucune exécution d’ordre, aucun identifiant Trade Republic. Ne jamais fabriquer de cours, de transactions ou de tests réussis. Fixtures synthétiques uniquement. Français par défaut, navigation à neuf rubriques et rappels de dépenses dans la cloche, bénéfices en bleu et pertes en orange accompagnés de signes et libellés. Accès local par défaut. Sheets en écriture sortante facultative.

Consigner les preuves automatisées et les validations humaines séparément dans docs/TEST_REPORT.md. L’ancienne édition et ses tests restent consultables au commit 30ecb67.
