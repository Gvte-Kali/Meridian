# Portefeuilles

Un profil peut gérer plusieurs portefeuilles PEA, CTO, assurance-vie, autres ou fictifs. L’assurance-vie et les autres types servent au classement; aucune fiscalité spécifique n’est appliquée automatiquement. Choisir le portefeuille dans **Portefeuilles**, puis ajouter des positions initiales par ISIN et des achats, ventes ou dividendes comme décrit dans le [guide utilisateur](USER_GUIDE.md).

Les positions, quantités, prix de revient et gains sont calculés à partir des opérations du portefeuille. Une copie vers un portefeuille fictif recopie les opérations manuelles dans de nouvelles lignes et se gère ensuite séparément. Le capital initial fictif est enregistré comme paramètre; un moteur de trésorerie et de performance historique reste à intégrer. La fiche du portefeuille peut transmettre la quantité et le coût restant au [calculateur](PROFITABILITY.md).

## Trade Republic

Sélectionner le profil, renseigner l’alias puis associer les types **PEA** et **DEFAULT** présents dans le fichier à leurs portefeuilles. Pour un import réel, le PEA cible doit être un PEA et le type DEFAULT peut cibler un CTO ou une enveloppe Autre. DEFAULT contient aussi les opérations bancaires, qui restent classées dans son registre. L’aperçu conserve la correspondance pour les imports suivants. Le même alias est rattaché à un seul profil. Un UUID déjà connu dans un registre réel sous un autre alias est refusé pour un second registre réel. Pour une copie volontaire, utiliser un alias distinct et des destinations fictives.

L’aperçu, la validation et l’annulation restent disponibles. Les données importées restent dans le registre Trade Republic du profil, avec les portefeuilles de destination affichés. Elles ne s’ajoutent pas au registre des opérations manuelles. Les imports historiques restent rattachés au profil Meridian et peuvent recevoir une correspondance à la prochaine prévisualisation.
