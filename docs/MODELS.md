# Calculs à partir de données fournies localement

Ces trois commandes lisent un JSON sur l’entrée standard et écrivent le résultat sur la sortie standard. Exécuter depuis le checkout avec Python 3.12. Les mêmes modules sont présents dans l’image Engine. Utiliser uniquement des fichiers privés et conserver la provenance des entrées.

## Valorisation

```bash
python -m engine.valuation < private/valuation.json
```

Entrées communes : `net_debt`, `diluted_shares`, `current_price` et `margin_of_safety` sous forme de fraction. Tous les montants agrégés doivent utiliser la même devise et échelle. Le prix et les nombres d’actions doivent permettre une conversion par action directe.

- DCF : fournir `base_fcff` positif et `scenarios` avec `pessimistic`, `central`, `optimistic`. Chaque objet contient `annual_growth` (une liste de taux annuels), `wacc` et `terminal_growth`. Les FCFF projetés et la valeur terminale de Gordon sont actualisés au WACC. La dette nette est retranchée, puis la valeur des fonds propres est divisée par les actions diluées. Le résultat indique la largeur relative des scénarios, la part de la valeur terminale et le prix après marge de sécurité. Ces mesures dépendent directement des hypothèses.
- Multiples : fournir `ebitda` et `peer_ev_ebitda`. Choisir soi-même des comparables pertinents et une période homogène. La conversion en valeur par action suit la même méthode que pour le DCF. Les deux méthodes donnent des estimations séparées.

Le DCF couvre un FCFF positif et des hypothèses nominales homogènes. Pour les banques, assureurs et entreprises dont le profil rend le FCFF peu pertinent, choisir une méthode adaptée hors de ce module. Le plancher de valeur par action est zéro. Les hypothèses ne constituent pas une prévision certaine.

## Fondamentaux et score

```bash
python -m engine.scoring < private/scoring.json
```

Fournir `as_of`, `price_day`, `fundamentals_day`, `valuation_day` (dates de disponibilité au format ISO), `held` (booléen), `current_price`, `fair_value_per_share`, `price_return_1y` et `max_drawdown`. L’objet `fundamentals` contient `revenue`, `previous_revenue`, `operating_income`, `net_income`, `operating_cash_flow`, `capital_expenditure` (positif), `net_debt`, `ebitda`, `average_equity`, `average_invested_capital` et `effective_operating_tax_rate`.

Les marges divisent le résultat d’exploitation ou le résultat net par le chiffre d’affaires. La croissance compare deux périodes homogènes. Le ROE utilise les capitaux propres moyens. Le ROIC rapporte le résultat opérationnel après impôt au capital investi moyen. Le FCF présenté soustrait les investissements décaissés du flux de trésorerie d’exploitation. La dette nette est rapportée à l’EBITDA. Un dénominateur non positif rend le ratio indisponible.

La [configuration v1](../config/scoring.v1.json) décrit les seuils linéaires et les poids plafonnés à 0–100 par composante. Le score de qualité combine rentabilité, croissance et bilan. L’attractivité du prix repose séparément sur l’écart estimé à la juste valeur. Le score global requiert une couverture et une fraîcheur complètes. Les signaux selon la version v1 sont Acheter/Renforcer au-dessus ou à 65 en qualité et 70 en valorisation, Vendre pour une position détenue sous 30 en qualité, Alléger pour une position détenue sous 25 en valorisation, sinon Conserver ou Attendre. Aucun ordre n’est transmis. Les seuils de la v1 sont des choix initiaux, sans calibration historique ou sectorielle. Une configuration locale peut être passée avec `--config`.

## Backtest exploratoire

```bash
python -m engine.backtest < private/backtest.json
```

Indiquer `price_basis: "split_adjusted_with_separate_dividends"`, `sma_window`, `fee_bps` par transaction, `out_of_sample_from` (ISO) et une liste `sessions` triée par date unique. Chaque séance contient `day`, `open`, `close`, `dividend` (zéro explicite si aucun détachement). Fournir des prix ajustés des splits et des dividendes par action sur la même base. Le simulateur part en liquidités dans chaque portion. Après la clôture, il décide si le prix dépasse la SMA. L’exécution intervient à l’ouverture suivante. La portion hors échantillon peut initialiser la SMA avec les prix déjà connus avant sa date de départ. Le cash d’un dividende est crédité à la date de détachement aux positions détenues depuis la veille. La valorisation de fin de séance déduit le coût hypothétique de sortie.

Ce test couvre une cotation, une règle fixe, des frais proportionnels, et une séparation temporelle explicite. La sélection des cotations et les données de délistage restent à la charge de l’utilisateur. Une liste d’instruments actuels induit un biais de survivance pour une analyse historique de portefeuille. Le modèle ne simule ni fiscalité, ni glissement d’exécution, ni délai réel de paiement du dividende, ni reconstruction de révisions fournisseur.
