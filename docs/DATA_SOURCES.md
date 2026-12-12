# Sources externes

Vérification documentaire le 12 décembre 2026. La seule nouvelle source réseau activée est BCE, déclenchée explicitement depuis l’interface. Les capacités et conditions contractuelles de chaque formule doivent être vérifiées avant activation. Les plafonds non confirmés sont laissés sans valeur.

| Source et documentation | Données et couverture | Accès, stockage et redistribution |
|---|---|---|
| [BCE Data Portal](https://data.ecb.europa.eu/help/api/overview) | Statistiques BCE et zone euro. Meridian lit le taux de dépôt. | Série publique sans clé ni abonnement, une requête locale maximum par jour. Conditions de réutilisation à vérifier par série avant republication. |
| [Finnhub Recommendation Trends](https://finnhub.io/docs/api/recommendation-trends), [tarifs](https://finnhub.io/pricing), [conditions](https://finnhub.io/terms-of-service) | Tendances de recommandations par symbole. Couverture par marché et accès aux cibles distincts selon contrat. | Clé. Limites gratuites exactes non établies pour le déploiement. Conditions d’usage personnel et restrictions de redistribution y compris sur les dérivés. Analyseur local disponible pour les entrées autorisées. |
| [Alpha Vantage](https://www.alphavantage.co/documentation/) | Données financières, cours et couverture selon symbole et fonctionnalité. | Clé. Vérifier quotas, paywall par endpoint et conditions de redistribution. Connecteur historique de cours conservé. |
| [EODHD](https://eodhd.com/financial-apis/) | Données historiques et fondamentales par marché. La couverture analyste gratuite n’est pas établie. | Clé pour API. Quotas, droits et coûts par forfait à vérifier. |
| [yfinance](https://ranaroussi.github.io/yfinance/) | Client communautaire pour données Yahoo Finance, couverture selon symbole. | Pas de garantie d’API publique autorisée. Restrictions Yahoo Finance à valider avant collecte ou redistribution. |
| [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | Déclarations et XBRL d’émetteurs déclarant auprès de la SEC. | API publique, règles de fair access et en-tête d’identification. Droits variables pour les documents déposés. |
| [FRED](https://fred.stlouisfed.org/docs/api/fred/) | Séries macro américaines et internationales selon producteur. | Clé pour l’API ; restrictions de stockage et redistribution propres aux séries. |
| [Eurostat](https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access) | Statistiques de l’Union européenne. | API publique, vérifier permis et exceptions par série. |
| [INSEE](https://www.insee.fr/fr/information/1300627) | Indicateurs français. | Vérifier l’API et ses modalités d’authentification, les quotas et la licence de la série. Collecte non testée. |
