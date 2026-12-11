# Calculateur de rentabilité

Ouvrir **Calculateur de rentabilité** depuis le menu, une fiche instrument ou une position. L’interface envoie les paramètres à Meridian Engine. Le graphe représente 25 projections calculées côté serveur. Un calcul ne transmet aucun ordre et ne change ni les positions ni les transactions. Les simulations enregistrées appartiennent au profil actif.

## Paramètres et formules

Les prix sont dans la devise de cotation. Les coûts fixes, les objectifs monétaires, le prix de revient total et les résultats sont en EUR. Une cotation hors EUR demande deux taux « EUR par unité de devise ». Les spreads et coûts proportionnels sont entrés séparément pour chaque sens. Les taux s’appliquent aux montants après spread.

Pour une quantité \(q\), un prix d’achat de référence \(P_a\), un taux de conversion \(x_a\), un spread achat \(s_a\), des taux de commission, change et taxe achat \(c_a,f_a,t_a\) et un frais fixe \(F_a\) :

- Montant nominal d’achat = \(q P_a x_a\).
- Prix de revient = \(q P_a x_a (1+s_a)(1+c_a+f_a+t_a)+F_a\).
- Pour une vente partielle de \(q_v\) unités, coût imputé = prix de revient total × \(q_v/q\).
- Produit net hors fiscalité = \(q_v P_v x_v (1-s_v)(1-c_v-f_v)-F_v\).
- Bénéfice avant impôt = produit net de la vente – coût imputé + dividendes bruts facultatifs attribués au scénario.
- Bénéfice net = bénéfice avant impôt – fiscalité estimée – retenues applicables. Le rendement net utilise le coût imputé comme dénominateur.

Le seuil avant impôt résout l’équation du produit net et du coût imputé diminué des dividendes. Le moteur cherche ensuite le plus petit prix de vente atteignant le bénéfice net ou le rendement demandé, sous les hypothèses saisies. Les seuils et objectifs sont arrondis **vers le haut** au millionième en devise de cotation. Ce pas de calcul est indépendant du pas réel de cotation. Les autres résultats sont calculés en Decimal et affichés à deux décimales au plus proche, avec demi-centimes arrondis vers le haut. Les montants ne sont pas arrondis séparément à chaque étape comme peuvent le faire les courtiers.

Le comparateur de montants montre le poids des coûts au prix de vente envisagé et les bénéfices nets aux variations −5 %, +5 % et +10 %. Les comparaisons PEA et CTO utilisent la même opération et les hypothèses fiscales explicitement retenues. Une simulation de retrait PEA exige le gain de retrait calculé à l’échelle du plan.

## Position ou opportunité

À partir d’une position, les unités, l’ISIN, la devise et le coût restant sont repris automatiquement. Les frais saisis dans les opérations historiques sont affichés séparément et restent inclus dans le prix de revient. Les champs d’achat ne sont donc pas ajoutés une deuxième fois au coût de cette position. Saisir un nouveau cours cible et une quantité vendue pour une simulation partielle. Pour un renforcement, indiquer les unités nouvelles, leur prix et leurs coûts associés. Le moteur additionne le coût de renforcement à l’ancien coût et calcule le nouveau PRU et seuil avant impôt.

Depuis la fiche instrument, la juste valeur centrale DCF stockée peut servir de prix à tester. Elle reste une estimation datée et le calcul ne modifie pas le score intrinsèque. Dans le registre Trade Republic, une position EUR avec un historique d’acquisition complet peut transmettre coût, quantité et frais importés au calculateur. Un compte DEFAULT ne sélectionne aucun régime fiscal automatiquement. Les dépenses historiques Trade Republic restent distinctes du registre manuel.
