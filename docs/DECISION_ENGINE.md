# Moteur de décision

Pour une action avec un cours récent, un score fondamental et une juste valeur DCF récente, le moteur compare le cours à la zone d’achat et à la zone de survalorisation. Les marges sont configurées par secteur dans `config/intelligence.v1.json`, avec un repli explicite. Le prix d’entrée vaut la juste valeur réduite de la marge sectorielle, plafonnée par le mélange 90 % juste valeur et 10 % scénario bas quand il est renseigné dans le modèle. Le prix très attractif applique une marge supérieure. Le seuil d’allègement applique une prime au-dessus de la juste valeur.

Une qualité fragile ou un risque élevé bloque le signal général Acheter. La version actuelle réserve Vendre au cas d’une position détenue, critique et fragile. La concentration peut conduire à Alléger sans changer le signal général. Pour une position en EUR et sous réserve de renseigner les frais fixes dans Alertes, le calculateur réutilise le coût de revient historique et ajoute seulement les frais estimés à la sortie. C’est une estimation avant fiscalité.

Chaque signal est une conclusion conditionnelle. Seuls les changements du contenu décisionnel suivi génèrent un nouveau checkpoint. La relecture historique point-in-time et la validation prédictive restent à développer.

Les positions Trade Republic réelles contribuent au signal de détention si leur cotation est rapprochée sans ambiguïté. Une position sans historique d’acquisition complet ne reçoit pas de seuil de rentabilité. Si une même cotation est présente en saisie manuelle et en import dans un profil, Meridian suspend le calcul du prix de revient agrégé et de la concentration pour éviter un double comptage possible.
