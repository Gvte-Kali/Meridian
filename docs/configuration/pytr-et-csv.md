# Import CSV et références pytr — M1 à M3

## Source de vérité

Meridian importe les **CSV français de Trade Republic**, sans identifiants bancaires
et sans appel à l'API privée. Les opérations validées sont enregistrées dans SQLite
par profil. Le fichier CSV brut n'est pas conservé.

Le module `portfolio/trade.py` normalise les valeurs en `Decimal`, vérifie
les UUID, la forme des montants, les signes des achats/ventes et les ISIN.
Le module `portfolio/imports.py` présente un aperçu, compare les UUID aux lots
déjà validés puis confirme le lot en une transaction.

Le format accepté est celui de `trade.HEADERS` (23 colonnes, avec notamment
`transaction_id`, `type`, `symbol`, `shares`, `price`, `amount`).
Les champs sont séparés par des virgules. Les doublons identiques sont ignorés ;
les UUID conflictuels bloquent l'import. Un CSV de plus de 12 Mio est refusé
avant décodage. La limite existante de 20 000 lignes par aperçu reste appliquée.

## Référence pytr

Comparaison effectuée avec `pytr-org/pytr`, commit
[`a2b7b99`](https://github.com/pytr-org/pytr/commit/a2b7b99c9d39b4d8a72a13e880be4dc8deab6b59)
du 25 novembre 2026.

- `pytr/event.py` expose les catégories `PPEventType` et
  `ConditionalEventType`, ainsi que `tr_event_type_mapping`.
- `pytr/transactions.py` fournit `TransactionExporter` avec un CSV
  simplifié (10 champs `date`, `type`, `value`, `note`, `isin`,
  `shares`, `fees`, `taxes`, `isin2`, `shares2`), séparé par
  des points-virgules par défaut et avec traductions possibles.
- Des événements tels que `SAVINGS_PLAN_EXECUTED`,
  `BENEFITS_SPARE_CHANGE_EXECUTION` et `BENEFITS_SAVEBACK_EXECUTION`
  sont **des identifiants d'événements de la timeline**, pas forcément
  des codes `type` présents dans le CSV bancaire français.
- `SAVEBACK` et `TRADE_INVOICE` dans pytr ont des traitements
  conditionnels ; les assimiler sans preuve à `BUY` risquerait de
  fausser les positions et de compter deux fois une opération.

**Décision :** consulter pytr pour la terminologie et les cas particuliers,
mais ne pas ajouter de dépendance à pytr ni de connexion à l'API privée.
Ne pas convertir automatiquement les exports CSV pytr dans le parseur
des relevés natifs : les deux formats ont des contrats distincts.
Les codes inconnus dans un CSV natif restent soumis à revue manuelle ;
une opération sur titres inconnue n'est jamais classée implicitement.

## Ajouter un ISIN en avance

Dans **Paramètres → Instruments → Ajouter un ISIN** :

1. Saisir un ISIN et le nom de l'instrument.
2. Ajouter un ticker facultatif, uniquement s'il est vérifié.
3. Enregistrer : l'instrument apparaît immédiatement dans les instruments
   connus, même sans position dans le portefeuille.

L'application vérifie la clé de contrôle ISIN et interdit l'écrasement d'une
fiche déjà existante. Aucun fournisseur externe n'est nécessaire pour l'ajout.
La table SQLite existante `instrument` est réutilisée sans migration destructrice.
Le référentiel est commun aux profils ; il servira ensuite à sélectionner les
instruments des plans d'épargne mensuels (phase M5).

## Validation

Tests de régression ajoutés : `portfolio/test_registry_manual.py`
et `tests/test_csv_pipeline.py` (fichier volumineux).
L'import de lots identiques, les conflits UUID, les formats invalides,
les règles manuelles et les limites sont déjà couverts dans le second fichier.

Depuis la racine du dépôt, après installation des dépendances Python :

```bash
python3 -m unittest portfolio.test_registry_manual tests.test_csv_pipeline -v
```

La validation sur la base de production du Raspberry Pi reste distincte
des tests automatisés. Sauvegarder la base avant toute mise à jour.
