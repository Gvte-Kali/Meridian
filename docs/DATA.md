# Sources et indicateurs

## Import

Fournir le CSV encodé en UTF-8 avec cet en-tête exact.

```text
source,ticker,venue,currency,day,open,high,low,close,volume
```

Utiliser le code MIC de cotation dans `venue`, la devise ISO 4217, une date de séance ISO et un point décimal. Le volume, en titres, peut être vide. Les autres champs sont obligatoires. Utiliser une source stable et des cours cohérents au sein d’une cotation. Remplacer le fichier par renommage atomique une fois l’export terminé. Le conteneur tourne avec l’UID 10001 et doit pouvoir lire le fichier monté. On peut rendre le sous-répertoire `private/imports` traversable dans le conteneur et le CSV lisible en mode 0644, tout en gardant `private` en mode 0700 sur l’hôte. Y déposer exclusivement les cours autorisés.

Limites : 16 Mio et 50 000 lignes par import. Une ligne invalide annule l’import entier. L’identité de la ligne associe source, ticker, marché, devise et séance. Un réimport inchangé conserve son horodatage PostgreSQL. Une correction modifie la ligne et renouvelle cet horodatage. L’heure de récupération d’origine doit être conservée avec l’export si elle diffère de l’heure d’intégration.

### Fournisseurs

Le CSV permet d'utiliser des exports pour lesquels l’utilisateur dispose des droits. Le jeu `tests/fixtures/prices.csv` est synthétique et réservé aux essais.

L’adaptateur Alpha Vantage est manuel et facultatif. La [documentation](https://www.alphavantage.co/documentation/#daily) décrit les OHLCV journaliers bruts et les 100 points du format compact. Le [support](https://www.alphavantage.co/support/) affiche 25 appels par jour pour l’offre gratuite, sous réserve d’accès à chaque série. Consulter les [conditions](https://www.alphavantage.co/terms_of_service/) avant usage et partage des données. Effectuer un seul appel par exécution, y compris si le fournisseur renvoie un message de quota, et compter le total quotidien avant de lancer un nouvel appel.

Depuis le checkout, avec une clé gratuite et un symbole dont la cotation a été vérifiée :

```bash
read -rs -p 'Clé Alpha Vantage : ' ALPHA_VANTAGE_API_KEY
printf '\n'
export ALPHA_VANTAGE_API_KEY
temp=$(mktemp private/imports/.prices.XXXXXX)
if docker compose -f compose.engine.yaml run --rm --no-deps -T \
     -e ALPHA_VANTAGE_API_KEY engine python -m engine.alpha_vantage IBM IBM XNYS USD > "$temp"; then
    chmod 644 "$temp"
    mv -- "$temp" private/imports/prices.csv
else
    rm -- "$temp"
fi
unset ALPHA_VANTAGE_API_KEY
```

Cet exemple remplace le fichier d’entrée par une cotation. Les cotations déjà chargées restent en base. Vérifier que le symbole fournisseur, le code MIC et la devise désignent la même cotation avant import.

yfinance est un client non officiel. Sa licence logicielle et les [conditions Yahoo](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) couvrent des sujets distincts. Aucune collecte Yahoo automatique n’est activée. Les accès documentés par les fournisseurs et les exports autorisés sont les options de départ.

## Méthodes

| Indicateur | Calcul |
|---|---|
| 1/3/5/10 ans | Dernière clôture divisée par celle de la dernière séance disponible au plus sept jours avant la date anniversaire, moins un. |
| MAX et annualisation | Premier et dernier prix observés. CAGR sur jours calendaires avec 365,2425 jours/an, à partir de 365 jours. |
| Drawdown maximal | Minimum de clôture divisée par son maximum courant, moins un. |
| Volatilité | Écart-type échantillonnal des rendements entre observations consécutives, multiplié par √252. Les trous de cotation peuvent biaiser ce résultat. |
| SMA 20/50/100/200 | Moyenne des clôtures sur la fenêtre complète. |
| RSI 14 | Lissages de Wilder des gains et pertes, amorcés par la moyenne simple. Série plate : 50. |
| MACD | EMA 12 moins EMA 26, puis signal EMA 9. Chaque EMA est amorcée par une moyenne simple. |
| Bollinger 20 | SMA 20 ± deux écarts-types de population. |
| ATR 14 | Lissage de Wilder du maximum entre haut-bas et les deux écarts absolus avec la clôture précédente. |
| Supports et résistances | Plus bas et plus haut des 20 séances observées. Ces niveaux décrivent la fenêtre historique. |
| Variation exceptionnelle | Rendement récent comparé aux 20 rendements précédents. Seuil de trois écarts-types échantillonnaux, dans les deux sens. |
| Dates phares | Meilleure et pire variation entre deux observations contiguës, avec leur date de clôture. |
| Bêta, corrélation | Covariance divisée par la variance du benchmark, et corrélation de Pearson. Appariement par les deux dates de chaque intervalle, même devise, au moins trois intervalles communs. |

Les rendements sont des fractions fondées sur les prix bruts. Un split ou un dividende peut modifier l’interprétation du résultat. Les séries courtes renvoient `null` pour les indicateurs qui exigent plus de données.
