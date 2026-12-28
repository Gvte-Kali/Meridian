# Relevés et budget

Dans Comptes, ajouter un compte complémentaire puis ouvrir Importer, sélectionner le CSV et choisir ce compte. Prévisualiser, contrôler les lignes et confirmer dans les 30 minutes. Une annulation exclut uniquement les écritures ajoutées par ce lot. Les doublons ignorés par un lot ultérieur ne sont pas réactivés automatiquement. Réimporter la période si nécessaire. Les relevés ne modifient jamais le solde manuel.

Exemple synthétique générique

```csv
Date;Montant;Devise;ID;Libellé
31/01/2025;-10,50;EUR;test1;Exemple
```

Date ISO ou française, UTF-8 ou Windows-1252, séparateur virgule, point-virgule ou tabulation. Deux décimales au maximum. Une devise par compte. ID stable préférable. Sans ID, empreinte de la date, heure éventuelle, montant, devise, libellé et rang parmi les lignes identiques. Une période partielle ou une variation du libellé peut fausser cette estimation. Garder un format constant par compte. Seuls les champs normalisés et empreintes sont enregistrés. Les aperçus expirés sont purgés au prochain aperçu. Les lots annulés restent locaux. Limite HTTP de 4 Mio, enveloppe multipart comprise, 10 000 opérations.

## Adaptateurs expérimentaux

Exemples synthétiques uniquement, aucune compatibilité bancaire réelle certifiée. Revolut anglais accepte uniquement COMPLETED avec frais vides ou nuls, faute de preuve sur le montant net. Crédit Mutuel suppose une colonne non vide par opération, débit en valeur absolue ou signé, crédit positif.

```csv
Completed Date,Amount,Currency,Description,State,Fee
2025-01-30 10:11:12,-2.50,EUR,Test,COMPLETED,0
```

```csv
Date;Débit;Crédit;Devise;Libellé
01/02/2025;10,70;;EUR;Test
02/02/2025;;15;EUR;Test
```

Trade Republic est détecté depuis Importer avec son parseur natif, ses UUID et ses enveloppes. Le registre bancaire refuse ces fichiers pour éviter une seconde importation. Aucune connexion au courtier ni dépendance pytr.

## Journal

Sous Comptes, ouvrir une ligne pour la classer. Les candidats au rapprochement sont les montants opposés sur un autre compte du profil, même devise, dans les trois jours avant ou après. Vérifier les deux lignes avant de les associer. Les références réciproques « Interne # » sont écrites ensemble dans la transaction SQLite. Dissocier remet les deux lignes à classer. Un lot lié ne peut pas être annulé. Une saisie manuelle constitue son propre lot. Le registre Trade Republic reste indépendant.

## Budget

Sélectionner un mois, une catégorie et un plafond. Le disponible est le plafond moins les dépenses brutes de la catégorie. Les remboursements réduisent les dépenses globales. La capacité est le revenu moins les dépenses nettes. Le taux est cette capacité divisée par le revenu, arrondie au centième de pourcentage. Sans revenu il est indisponible. Les montants sont ceux du journal bancaire complet, y compris les comptes joints à 100 %, par devise. Virements et investissements sont exclus. Les opérations de signe incohérent ou non classées sont signalées. Les absences de relevé ne sont pas détectables automatiquement.

## Prévisions

Dans Budget, créer une échéance ou un salaire. Les 29, 30 et 31 sont plafonnés au dernier jour du mois. La modification du jour, du montant ou du statut prend effet au mois choisi et se propage jusqu’à la prochaine version. Les mois passés restent intacts. Une échéance est rapprochée explicitement avec un mouvement du même mois, même compte et signe compatible. Le paiement peut différer de la provision. Le classer également dans le journal pour le budget réel. Dissocier avant annulation. Salaire moins toutes les sorties prévues donne le reste à vivre prévisionnel, y compris les sommes à réserver pour virements et épargne. Le budget réel ne reprend jamais ces prévisions.

## Cloche

Activer les rappels pour le profil courant depuis la cloche. Chaque administrateur a ses préférences. Choisir le fuseau IANA, une heure locale et jusqu’à 16 délais de 0 à 90 jours séparés par des virgules. Dans Budget, personnaliser chaque dépense. Désactiver le réglage général arrête aussi les exceptions. Sans navigateur, le processus du serveur vérifie toutes les minutes. Au redémarrage, seul le rappel le plus récent arrivé à échéance est retenu, jusqu’au jour prévu inclus. Après une heure locale sautée il paraît au prochain passage. Une heure répétée ne crée pas de doublon. Une modification, suspension ou un paiement est pris en compte au cycle suivant. Les rappels lus restent masqués pour la même date et le même délai. Pas de notification pour les salaires.

Canal interne uniquement. Web Push demanderait un contexte sécurisé HTTPS, une permission et un appareil compatible. ntfy auto-hébergé nécessiterait un service accessible au téléphone. Aucun de ces canaux ne reçoit de données.

## Vue d’ensemble

Le net additionne les soldes manuels pondérés actifs, les soldes courants et livrets historiques saisis et les positions valorisées en EUR, moins les passifs. Chaque devise est isolée. Aucun transfert, coût de revient ou relevé CSV ne remplace un solde ou un cours manquant. Éviter la double saisie entre anciens comptes et comptes complémentaires. Les valorisations enregistrées volontairement sont datées en UTC à la prise de relevé. Les dates des cours et des soldes sous-jacents peuvent différer. Le tableau historique affiche les 50 dernières lignes. Il ne reconstitue pas les périodes antérieures.

## Plans d’épargne

Dans Épargne, choisir un ISIN du référentiel et un PEA ou CTO. Les fréquences suivent le jour de départ chaque semaine, chaque mois ou tous les trois mois avec plafonnement au dernier jour. Deux fois par mois correspond aux 1er et 15. Jours calendaires, sans décalage boursier. Les prévisions utilisent le dernier montant actif pour la fin du mois et les douze mois glissants, échéances liées exclues. Les versions du montant et du statut restent consultables. Ces hypothèses ne changent ni les positions ni le simulateur.

Saveback et Round-up sont des estimations séparées. Seuls les achats identifiés explicitement par le parseur peuvent y être reliés. Un achat ordinaire du même titre et portefeuille sous trois jours peut être proposé pour un plan programmé. Vérifier le montant et la nature avant de confirmer, car le CSV ne prouve pas toujours le mode d’achat. Si le lot disparaît, le lien est signalé et peut être dissocié.

## Objectifs

Épargne permet de rattacher plusieurs soldes de même devise, en utilisant les quotes-parts et les titres valorisés des PEA et CTO. Une source manquante rend l’objectif incomplet. Les sources sont uniques par objectif. Deux objectifs peuvent observer le même compte sans créer de nouvel actif. La projection utilise le nombre entier supérieur de versements mensuels nécessaires sans rendement, à compter du mois suivant. L’archivage garde les associations.
