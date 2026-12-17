---
title: Premiers pas
layout: default
nav_order: 2
permalink: /utilisation/
---

# Vos premiers pas

Sur téléphone, touchez **Menu** en bas de l’écran. Sur ordinateur, les rubriques se trouvent à gauche.

## Importer un relevé Trade Republic

1. Vérifiez le nom du profil en haut de la page. Pour en choisir un autre, sélectionnez-le puis cliquez sur **Changer**.
2. Ouvrez **Importations** et choisissez votre relevé au format CSV. C’est le fichier qui contient la liste de vos opérations, en français et en euros.
3. Cliquez sur **Importer et prévisualiser**. Vérifiez les dates, les montants et le nombre de nouvelles opérations.
4. Si une opération est inconnue, choisissez sa catégorie. Cochez **Mémoriser pour ce profil** pour réutiliser ce choix. Cliquez sur **Appliquer et revoir l’aperçu**.
5. Si tout est correct, cliquez sur **Valider l’import**. Retrouvez ensuite vos placements dans **Mon patrimoine → Dashboard**.

Meridian classe les opérations dans le CTO ou le PEA du profil actif. Après chaque import validé, il sauvegarde les données sur le Raspberry Pi et conserve les deux dernières copies.

## Comprendre le rapport

Dans **Importations → Historique des importations**, ouvrez **Rapport**. Une ligne déjà connue ou répétée dans le fichier ne compte pas deux fois. Les totaux du rapport portent sur les opérations distinctes du fichier.

Si un identifiant correspond à deux montants différents, Meridian bloque le fichier entier. Vérifiez les lignes signalées avant de recommencer. Une opération sur titres inconnue reste bloquée.

Dans **Règles de catégorisation**, vous pouvez modifier ou supprimer un choix pour les prochaines opérations. Les imports validés restent inchangés.

**Round-up et Saveback** apparaissent uniquement quand le relevé contient une mention reconnue. Sans cette indication, un achat reste un achat ordinaire.

## Estimer un prix de vente

Dans **Simulateur**, choisissez une action. Pour essayer sans relevé, ouvrez **Simulation libre**.

Indiquez la quantité et le bénéfice souhaité. Par exemple, pour gagner 10 € après frais sur l’ensemble de la vente, choisissez **€** et saisissez **10**. Cliquez sur **Calculer** pour obtenir le prix cible par titre.

## Voir comment votre épargne pourrait évoluer

Dans **Mon patrimoine → Projection d’épargne**, renseignez votre capital de départ, vos versements et la durée. Cliquez sur **Calculer la projection**. Le résultat dépend du rendement que vous avez choisi.
