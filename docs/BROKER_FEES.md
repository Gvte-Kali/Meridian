# Courtage et frais

Dans **Calculateur de rentabilité → Versions des frais et de la fiscalité**, créer une grille datée avec le nom du courtier, la date d’effet, la date de vérification et l’URL HTTPS de sa source. Une nouvelle saisie ajoute une version et conserve les anciennes. Les hypothèses enregistrées gardent l’identifiant sélectionné et les résultats calculés au moment de l’enregistrement.

Une grille indique pour chaque combinaison modélisée frais fixes et commissions proportionnelles d’achat et de vente, avec une ligne pour les achats manuels et une pour les achats programmés. En cas de tarifs différents selon le compte, la place ou l’instrument, créer des grilles distinctes et les nommer explicitement. Les plans doivent être confirmés disponibles pour l’instrument. Les champs renseignés dans la simulation remplacent ceux de la grille. Les champs de frais laissés vides sans grille valent zéro et constituent une hypothèse.

Le spread, le change, la taxe sur les transactions financières et les frais internes de fonds sont distincts du courtage. Le moteur peut simuler deux spreads, deux coûts de change et une taxe à l’achat. Les frais internes d’ETF sont intégrés dans la performance observée du fonds et ne constituent pas une commission forfaitaire à rajouter automatiquement. Pour une projection théorique, ajuster la performance attendue avec la documentation propre au produit.

## Trade Republic France

Contrôle effectué le 11 décembre 2026. La [page France](https://traderepublic.com/fr-fr), la [page PEA](https://traderepublic.com/fr-fr/pea) et le [point d’accès d’assistance France](https://support.traderepublic.com/fr-fr) ont renvoyé une page introuvable depuis l’environnement de développement. Le CDN officiel a refusé la récupération des fichiers tarifaires testés. Aucun montant automatique n’est activé sous le nom Trade Republic. Les frais d’achat, de vente, de plan, de fraction, de change, d’ETF, les exceptions instrument et différences PEA/CTO doivent être vérifiés dans la grille de la succursale France ou dans les informations précontractuelles de l’ordre avant de saisir une version. Un montant publicitaire général ne suffit pas à valider ces cas.

Le [médiateur de l’AMF explique le plafonnement des frais sur un PEA](https://www.amf-france.org/fr/le-mediateur/journal-de-bord-du-mediateur/dossiers-du-mois/plafonnement-des-frais-de-transaction-sur-un-pea-le-canal-de-transmission-dun-ordre-ne-suffit-pas). Ce plafond est distinct du tarif d’un courtier et le simulateur ne l’applique pas automatiquement à une grille choisie.
