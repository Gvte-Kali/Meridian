# Cours et indicateurs

Les recherches automatiques de références et de logos nécessitent désormais une autorisation explicite dans Paramètres → Sources de données → OpenFIGI. Elle concerne les ISIN de tous les profils. Une désactivation prend effet aux cycles suivants. Les cours ont leurs propres autorisations. L’historisation est distincte et désactivée par défaut. Ne l’activer que si les conditions des fournisseurs autorisent le stockage. Désactiver conserve les observations déjà acquises.

Les adaptateurs existants alimentent market_bar sans appel supplémentaire. EODHD fournit des séances récentes, les clôtures ajustées disponibles sont isolées des hauts et bas bruts. Twelve Data conserve la base fournisseur sans présumer un ajustement. Chaque série reste distincte par ISIN, fournisseur, ticker, marché et convention. Clôtures EUR uniquement. Une nouvelle observation de la même séance actualise la ligne. Aucun historique antérieur inventé. Pas de nouvelle dépendance yfinance. Conditions et disponibilité des offres à vérifier avant toute collecte réelle.

## Indicateurs

RSI 14 de Wilder, initialisé par les moyennes des hausses et baisses des 14 premières variations. Une série immobile ne reçoit pas de note. EMA 50 et 200 initialisées par moyenne simple puis coefficient 2/(n+1). Bandes de Bollinger sur 20 clôtures à deux écarts-types population. Donchian sur les extrêmes hauts et bas des 20 observations et volume moyen sur 20 si disponibles. Volatilité échantillonnale des rendements entre observations, non annualisée. Repli maximal depuis le plus haut cumulé. La variation simple compare les clôtures extrêmes de la période. Les trous de collecte ne sont pas comblés et une observation ne correspond pas nécessairement à un jour consécutif.
Investissements → Fiche instrument permet de choisir une série et sa période. Les dates, cours, indicateurs, informations PEA et métadonnées sont affichés selon disponibilité. Les données documentaires ne sont pas collectées automatiquement.

## Compositions d’ETF

Dans Paramètres → Paramètres avancés, définir le type ETF, enregistrer puis ouvrir la composition. Copier des lignes autorisées de la publication de l’émetteur, avec date de composition et source. Format sans en-tête ISIN;pourcentage ou ISIN;pourcentage;pays;secteur;devise. Utiliser uniquement des ISIN valides et des poids positifs en pourcentage. Ne pas inclure les espèces sous un identifiant fictif. La somme peut être inférieure à 100 %. Les lignes en double, le fonds lui-même et les totaux supérieurs à 100 % sont refusés.

La fiche utilise la publication la plus récente, puis la dernière saisie à date égale. La couverture est la somme des poids saisis. Analyses compare les ETF détenus en additionnant les minima des poids de chaque ISIN partagé. Les dates différentes sont signalées. Les composants manquants ne sont pas redistribués. Cette mesure ignore les expositions indirectes et les couvertures de change. Les compositions sont partagées entre administrateurs et ne sont pas exportées vers Sheets.

## Relevés de l’émetteur

Dans le référentiel, définir le type Action ou ETF puis ajouter les données publiées. Renseigner une source publique, la date de fin de période, la date de publication et la devise. Pour un ETF, les frais TER sont exprimés en pourcentage annuel. Les montants sont en unités monétaires, sans multiplicateur. Une correction est un nouveau relevé. La fiche affiche les 20 plus récents par fin de période, publication puis ordre de saisie. Elle ne reporte aucun chiffre absent d’une année sur la suivante.

Marges nette et opérationnelle = résultat correspondant / chiffre d’affaires positif. Dette nette = dette financière brute − trésorerie. PER historique = dernière clôture brute / bénéfice dilué positif par action. Capitalisation indicative = cours × nombre d’actions déclaré. Rendement du dividende = dividende annuel par action / cours. Les calculs de prix utilisent exclusivement la dernière période publiée en EUR et une clôture brute EUR de la série sélectionnée, datée au plus tôt le jour de publication. Vérifier les changements du nombre de titres et les éventuels fractionnements entre ces dates. Les relevés sont déclaratifs. Le dernier est inclus dans la demande ChatGPT locale, sans envoi.
