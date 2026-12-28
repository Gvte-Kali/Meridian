# Simplification de Meridian

M0 — Audit de main 0463e48. FastAPI et Jinja servent les vues HTML, CSS et JS natifs. SQLite v4, comptes administrateurs partagés et lecteurs limités. Le contrôle du profil à la validation doit rester côté serveur. Les aperçus banque et titres utilisent deux circuits de confirmation différents. Les réunir visuellement en gardant leurs protections. Aucun besoin de migration pour la navigation.

La vue patrimoine répète les onglets du menu, le titre reste identique entre pages, les liens mobiles imposent deux gestes et les actions de session sont dupliquées. Les formulaires du compte courant masquent la lecture du solde. Conserver les liens directs aux portefeuilles, les vues historiques, les commandes Docker et la résolution Tailscale. Les tests de domaine ne mesurent pas la lisibilité mobile.
M1 IMPLEMENTED — neuf destinations, quatre raccourcis et Plus, profil et session regroupés, historique distinct du dépôt. Parcours ASGI verify_wealth réussi.
M2 TESTED — typographie, couleurs, tailles et surfaces communes. Chromium, dix routes sur huit largeurs, aucun débordement global détecté.
M3 IMPLEMENTED — recette Playwright tests/ux.cjs, menus courts défilables, accès aux paramètres par Plus vérifié par clic Chromium sur six largeurs mobiles.
M4 TESTED — parcours ASGI réussi après ajout du résumé par devise, échéances du mois et accès aux comptes. Sélection de période du graphique et autres pages encore partielles.
