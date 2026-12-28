# Simplification de Meridian

M0 — Audit de main 0463e48. FastAPI et Jinja servent les vues HTML, CSS et JS natifs. SQLite v4, comptes administrateurs partagés et lecteurs limités. Le contrôle du profil à la validation doit rester côté serveur. Les aperçus banque et titres utilisent deux circuits de confirmation différents. Les réunir visuellement en gardant leurs protections. Aucun besoin de migration pour la navigation.

La vue patrimoine répète les onglets du menu, le titre reste identique entre pages, les liens mobiles imposent deux gestes et les actions de session sont dupliquées. Les formulaires du compte courant masquent la lecture du solde. Conserver les liens directs aux portefeuilles, les vues historiques, les commandes Docker et la résolution Tailscale. Les tests de domaine ne mesurent pas la lisibilité mobile.
M1 IMPLEMENTED — neuf destinations, quatre raccourcis et Plus, profil et session regroupés, historique distinct du dépôt. Parcours ASGI verify_wealth réussi.
M2 TESTED — typographie, couleurs, tailles et surfaces communes. Chromium, dix routes sur huit largeurs, aucun débordement global détecté.
M3 IMPLEMENTED — recette Playwright tests/ux.cjs, menus courts défilables, accès aux paramètres par Plus vérifié par clic Chromium sur six largeurs mobiles.
M4 TESTED — parcours ASGI réussi après ajout du résumé par devise, échéances du mois et accès aux comptes. Sélection de période du graphique et autres pages encore partielles.

M5 TESTED sur un CSV à la fois. Un seul champ de fichier, détection locale indicative puis vérification côté serveur. Les choix en cas de plusieurs portefeuilles sont explicites. Le compte bancaire doit toujours être confirmé. Conservation du parcours de validation distinct et de l’annulation par lot. Les requêtes multipart restent limitées à 4 Mio, en-têtes compris. Pas de sélection multiple.

M6 et M7 BLOCKED pour la validation des véritables formats. Aucun classeur comptes_credit_mutuel.xlsx ni relevé_revolut.csv dans les pièces jointes disponibles. Ne pas déduire le traitement des frais depuis les tests synthétiques. Aucun relevé à déposer dans Git.
M8 TESTED pour l’aperçu de la fixture native uniquement. Pas de changement de politique pour les opérations inconnues.

M9–M13 — Parcours ASGI verify_wealth réussi. Journal et rapprochements dans Budget, vues mensuelle et réelle séparées. Positions avant instruments. Projection repliée, rappels personnalisables avec suggestions. Fréquences de charges non mensuelles et notifications téléphoniques non validées. Calculs existants conservés.
M14–M15 — tests de syntaxe Bash, docker compose config et filtrage Tailscale JSON synthétique réussis. L’installateur indique architecture et accès. Les URL CSS et JS changent avec leur contenu. Aucun service worker dans portfolio/static. Installation réelle et résolution sur tailnet à vérifier.
M4 TESTED — choix 1, 3 ou 12 mois calendaires ou historique complet par devise. Variation entre premier et dernier relevés de la période. Les points restent discrets et les montants incomplets sont signalés. M17, contrôle Chromium supplémentaire de la fiche instrument, du thème et de l’aperçu bancaire.
