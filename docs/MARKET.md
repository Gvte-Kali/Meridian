# Cours et indicateurs

Les recherches automatiques de références et de logos nécessitent désormais une autorisation explicite dans Paramètres → Sources de données → OpenFIGI. Elle concerne les ISIN de tous les profils. Une désactivation prend effet aux cycles suivants. Les cours ont leurs propres autorisations. L’historisation est distincte et désactivée par défaut. Ne l’activer que si les conditions des fournisseurs autorisent le stockage. Désactiver conserve les observations déjà acquises.

Les adaptateurs existants alimentent market_bar sans appel supplémentaire. EODHD fournit des séances récentes, les clôtures ajustées disponibles sont isolées des hauts et bas bruts. Twelve Data conserve la base fournisseur sans présumer un ajustement. Chaque série reste distincte par ISIN, fournisseur, ticker, marché et convention. Clôtures EUR uniquement. Une nouvelle observation de la même séance actualise la ligne. Aucun historique antérieur inventé. Pas de nouvelle dépendance yfinance. Conditions et disponibilité des offres à vérifier avant toute collecte réelle.

## Indicateurs

RSI 14 de Wilder, initialisé par les moyennes des hausses et baisses des 14 premières variations. Une série immobile ne reçoit pas de note. EMA 50 et 200 initialisées par moyenne simple puis coefficient 2/(n+1). Bandes de Bollinger sur 20 clôtures à deux écarts-types population. Donchian sur les extrêmes hauts et bas des 20 observations et volume moyen sur 20 si disponibles. Volatilité échantillonnale des rendements entre observations, non annualisée. Repli maximal depuis le plus haut cumulé. La variation simple compare les clôtures extrêmes de la période. Les trous de collecte ne sont pas comblés et une observation ne correspond pas nécessairement à un jour consécutif.
