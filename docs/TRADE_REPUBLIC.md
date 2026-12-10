# Import Trade Republic FR

Meridian lit le format natif confirmé le 10 décembre 2026. Depuis **Trade Republic** dans Meridian Web, renseigner un alias local sans coordonnées bancaires, déposer le CSV, vérifier la période et les compteurs puis valider. Employer le même alias pour les exports successifs d’un même compte utilisateur. Les sous-comptes PEA et DEFAULT sont conservés séparément. DEFAULT comprend les opérations bancaires courantes.

## Format et conventions

CSV UTF-8, virgule, décimales au point et en-têtes dans cet ordre :

```text
datetime,date,account_type,category,type,asset_class,name,symbol,shares,price,amount,fee,tax,currency,original_amount,original_currency,fx_rate,description,transaction_id,counterparty_name,counterparty_iban,payment_reference,mcc_code
```

L’importeur reconnaît BUY, SELL, CUSTOMER_INPAYMENT, TRANSFER_IN, TRANSFER_OUT, REFERRAL, TRANSFER_INSTANT_INBOUND, CARD_ORDERING_FEE et CARD_TRANSACTION. Les types et catégories non reconnus produisent une erreur de ligne et bloquent la validation. BUY/SELL requièrent un ISIN valide, les prix et les quantités. L’import accepte des quantités et prix à dix décimales et des horodatages UTC de précisions différentes. Les champs numériques facultatifs peuvent rester vides. Les opérations sont triées par horodatage puis par UUID.

## Déduplication et annulation

Les opérations sont identifiées par la source, l’alias utilisateur et l’UUID. Un UUID identique avec des champs financiers normalisés différents bloque le lot. Des différences dans les champs privés volontairement écartés ne sont pas comparées. La prévisualisation ne conserve que les champs normalisés et expire après 24 heures. La validation revérifie les conflits en transaction PostgreSQL.

L’historique permet d’annuler un import. Les opérations présentes dans un autre lot validé restent actives. Un export sans une position déjà connue ne la supprime pas. Les événements et liens d’un lot annulé restent dans la piste d’audit PostgreSQL. Une annulation change le calcul, sans être une suppression des données.

## Calculs et limites

- Le prix de revient utilise la méthode du coût moyen pondéré. Les ventes partielles retirent une fraction du coût, les ventes complètes soldent le coût de la ligne. Les frais et taxes sont affichés séparément. Meridian rapproche d’abord le montant déclaré du nominal et du nominal net de frais et taxes, avec une tolérance d’un centime. Un rapprochement ambigu laisse le coût et le gain indisponibles.
- Les flux affichent les montants déclarés par compte et devise. Les transferts entrants et sortants entre PEA et DEFAULT se compensent lorsqu’une paire opposée de même montant et devise est unique des deux côtés dans une fenêtre de 72 heures. Seuls les apports confirmés par type sont comptabilisés comme apports identifiés.
- La couverture affiche les bornes des lignes actives, pas les soldes de départ. Une vente supérieure à l’acquisition connue laisse le prix de revient indisponible pour la ligne. Une couverture valide en apparence peut encore être partielle.
- La valorisation utilise les derniers cours importés indépendamment, si une seule cotation vérifiée correspond à l’ISIN et à la devise. Pour un titre non résolu, suivre le lien vers la Watchlist et renseigner la place, le ticker et la devise depuis une source autorisée. Les mêmes ISIN négociés en devises différentes sont présentés séparément. La valorisation garde la devise de cotation.
- Dividendes, OST, transferts de titres et autres types non confirmés nécessitent des exemples et règles explicites avant extension.

## Confidentialité

Le relevé brut n’est ni archivé ni écrit dans PostgreSQL. Le nom, les descriptions, les coordonnées de tiers, les références de paiement et le code MCC sont écartés avant la prévisualisation persistée. Les rapports et l’export n8n/Google Sheets limité à la couverture contiennent uniquement le nombre d’opérations et les bornes de dates. Les fixtures du dépôt sont synthétiques.
