# Relevés et budget

Dans Comptes, ajouter un compte complémentaire puis choisir ce compte sous Relevés bancaires. Prévisualiser, contrôler les lignes et confirmer dans les 30 minutes. Une annulation exclut uniquement les écritures ajoutées par ce lot. Les doublons ignorés par un lot ultérieur ne sont pas réactivés automatiquement. Réimporter la période si nécessaire. Les relevés ne modifient jamais le solde manuel.

Exemple synthétique générique

```csv
Date;Montant;Devise;ID;Libellé
31/01/2025;-10,50;EUR;test1;Exemple
```

Date ISO ou française, UTF-8 ou Windows-1252, séparateur virgule, point-virgule ou tabulation. Deux décimales au maximum. Une devise par compte. ID stable préférable. Sans ID, empreinte de la date, heure éventuelle, montant, devise, libellé et rang parmi les lignes identiques. Une période partielle ou une variation du libellé peut fausser cette estimation. Garder un format constant par compte. Seuls les champs normalisés et empreintes sont enregistrés. Les aperçus expirés sont purgés au prochain aperçu. Les lots annulés restent locaux. Limite de lecture 4 Mio après traitement multipart, 10 000 opérations.
