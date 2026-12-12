# Scoring Meridian

Le moteur conserve le score intrinsèque du modèle fondamental existant tant qu’il est disponible et assez récent. Le score d’opportunité initial vaut `max(0, min(100, 50 + 100 × (juste valeur / cours − 1)))`. Le score personnalisé d’une position vaut ce score diminué de 25 points en cas de concentration, avec un plancher à zéro. Le score personnalisé reste vide si la concentration ne peut être évaluée.

La couverture indique la proportion des quatre familles exploitables (cours, qualité, valorisation, consensus), et le signal exige les trois premières. Le consensus manquant n’est pas imputé. La vigilance est indépendante de la couverture et du score. Les limites de fraîcheur et de concentration sont versionnées dans `config/intelligence.v1.json`. Les sous-scores macro et sectoriels et leur validation historique restent à développer. [Signaux](DECISION_ENGINE.md)
