# Recette du budget

Avant toute mise à jour, sauvegarder la base et vérifier la restauration sur une instance isolée. Ne pas utiliser les relevés personnels comme fixtures Git.

## Utilisation

1. Comptes : sélectionner le compte favori et vérifier les soldes de référence.
2. Paramètres : créer les catégories et configurer le début du suivi.
3. Budget prévisionnel : créer les échéances, programmer les changements par mois civil.
4. Dépenses : créer les enveloppes et choisir leur provisionnement.
5. + Dépense : déclarer les paiements ; importer ensuite les relevés et vérifier les rapprochements.
6. Transactions : filtrer, classer et mémoriser les libellés exacts.

## Recette obligatoire

- Exécuter `python -m pytest -q` dans un environnement de test avec les dépendances du projet.
- Vérifier les migrations sur une copie de la base existante.
- Tester un salaire de 1980 EUR puis 2100 EUR à partir de mars ; vérifier les anciens rapprochements.
- Vérifier un solde de 680,60 EUR, échéances de 173 EUR et enveloppes de 300 EUR : disponible 207,60 EUR. Déclarer 80 EUR de courses après la date de référence, puis importer et rapprocher ; le disponible doit rester identique.
- Tester doublons, annulation d'import, profils distincts, affichage mobile et ARM64.

## Limites non validées

Les dépenses déclarées le jour du solde de référence sont supposées incluses. Les dépenses non rapprochées ne figurent pas encore dans le journal bancaire unifié ; les opérations du registre titres restent dans Historique. Les règles commerçants utilisent le libellé normalisé exact. Les provisions non datées ne figurent pas dans le risque journalier. Aucun résultat de recette réelle n'est attesté par ce document.
