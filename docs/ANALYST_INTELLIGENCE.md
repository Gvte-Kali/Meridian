# Analyst Intelligence

La fiche instrument et la page Sources et événements lisent des observations PostgreSQL communes aux profils. Importer une observation avec son URL HTTPS, sa date de publication et son fournisseur. Une recommandation individuelle requiert institution, libellé original et classification. La date de récupération enregistrée par PostgreSQL est distincte.

Exemple synthétique de consensus pour le formulaire JSON

```json
{"votes":{"strong_buy":2,"buy":3,"hold":3,"sell":1,"strong_sell":0},"currency":"EUR","target_low":80,"target_mean":105,"target_median":101,"target_high":130,"horizon_months":12}
```

Le moteur utilise le dernier relevé de votes exploitable. Les cibles doivent correspondre à la devise de la cotation et au fournisseur de votes lorsqu’il existe. La dispersion vaut (maximum − minimum) / moyenne. Les variations à 7, 30, 90 et 365 jours comparent des observations du même fournisseur et de même horizon, lorsqu’un repère daté existe. Aucun taux de change implicite.

Le parseur Finnhub Recommendation Trends traite des réponses déjà obtenues et autorisées. La collecte distante, le suivi des prévisions et la mesure de la précision historique par analyste restent à implémenter. [Fournisseurs et conditions](DATA_SOURCES.md)
