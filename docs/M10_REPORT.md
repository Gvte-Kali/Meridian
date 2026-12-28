# Recette M10 — base d91195d

## Cycles, liquidités et échéances

Audit initial sur la branche dédiée. 59 tests de domaine réussis, 50 réussis et 4 en échec dans tests/. Trois bases isolées omettaient le journal dont dépend désormais le calcul du solde. Une assertion traitait une enveloppe variable comme une charge fixe. Le parcours ASGI attendait encore un solde en chiffres anglais, une erreur binaire générique pour un XLSX malformé, des dates ISO et un objectif ignorant le débit importé. Les contrôles portent maintenant sur la part et le solde complet, l’erreur spécifique, les deux bornes et la progression avant et après correction. Le cas fixe de 92,50 sur 100 conserve la vérification d’écart négatif. Le cas variable de même montant vérifie le reliquat de 7,50.

Régressions reproduites dans tests/test_m10.py avant correction (4 échecs et 2 erreurs sur les huit premiers tests). Dans schedule.py et schedule.html, une seconde transaction sur une échéance fixe provoquait une violation SQL, le dépassement variable était absent, la modification future ignorait les paiements partiels, la suppression détruisait l’historique non rapproché, les comptes archivés restaient prévus et un débit de virement sans contrepartie faisait disparaître l’entrée attendue. Gravité élevée pour historique, provisions et rapprochements, moyenne pour l’affichage du dépassement. Arrêt par borne de fin et conservation des lignes. Les rappels utilisent désormais le restant et le budget patrimonial suit le cycle du profil. Les sorties précèdent les entrées le même jour. Les virements en transit nécessitent une confirmation manuelle du couple dans le journal.

## Imports et migrations

Élevé — une base v4 antérieure à M1 ne déclenchait pas de copie préalable. admin.py contrôle désormais aussi les quatre tables additives. Élevé — un montant Excel sans date était omis. Il bloque désormais le fichier. Moyen — des XML malformés remontaient comme erreur serveur. bank_csv.py renvoie un refus explicite et limite aussi les lignes ignorées. Macros, formules, archives ambiguës et plusieurs feuilles de comptes reconnues sont refusées. Tests test_m10_imports.py, dont annulations, relevés plus anciens, doublons avec nouveau solde, correction manuelle, devise et quatre variantes du CSV Revolut français. Formats bancaires synthétiques uniquement. Les frais non nuls Revolut restent bloqués faute de convention nette vérifiée.

## Budget, accès et présentation

Élevé — un débit rapproché d’un plan puis reclassé en dépense fixe augmentait à tort la consommation. Le test échouait avec 200 € au lieu de 0 €. La destination explicitement rapprochée fait désormais foi pour les plans, l’épargne et les virements. La classification reste disponible en cas de dissociation. Les salaires rapprochés sont pris en compte. Le solde bancaire enregistre chaque débit une seule fois.
Moyen — le lecteur utilisait le mois civil malgré un cycle décalé. Les vues de lecture et les agrégats utilisent le cycle configuré. Les plans et l’autre épargne sont ventilés dans la trésorerie. La carte compte distingue le solde de la quote-part. Le filtre du journal indique sa portée de 25 lignes en cas de pagination. Les dates affichées des vues contrôlées sont francisées, les valeurs des formulaires et les clés de tri restent en ISO. Les rappels par occurrence ont des identifiants de liste distincts. La confirmation d’un import bancaire déclenche maintenant le mécanisme de copie locale existant après commit.

## Bilan de livraison

**Prêt sous réserves pour une recette isolée.** Quinze anomalies fonctionnelles corrigées, hors adaptations des tests. Aucune validation humaine ni mise en production.

| Gravité | Anomalies regroupées par cause | Fichiers principaux |
|---|---|---|
| Élevée | 1 arrêt destructif, 2 protection absente des paiements partiels futurs, 3 comptes archivés dans le prévisionnel, 4 entrée de virement en transit absente | schedule.py |
| Moyenne | 5 second rapprochement fixe rejeté tardivement par SQLite, 6 dépassement non affiché, 7 rappels sur montant initial | schedule.py, schedule.html, reminders.py |
| Élevée | 8 copie préalable manquante sur v4, 9 montant Excel sans date omis, 10 consommation artificielle après reclassement, 11 copie post-import bancaire absente | admin.py, bank_csv.py, budget.py, app.py |
| Moyenne | 12 classeur XML malformé non géré, 13 cycle civil forcé pour certains agrégats, 14 dates ISO visibles, 15 identifiants de rappels pouvant se répéter quand deux occurrences du même plan tombent dans un cycle | bank_csv.py, reader.py, wealth.py, templates, rule.html |

Les écarts de présentation et de configuration des tests ne sont pas comptés une seconde fois. Comparaison exacte par fichier avec `git diff --stat d91195d HEAD`.

## Exécution

Commandes depuis la racine, dans l’environnement de développement avec les dépendances épinglées et httpx de test. Bibliothèques temporaires sous /tmp, aucune dépendance applicative ajoutée.

```bash
python3 -m unittest discover
python3 -m unittest discover -s tests
python3 tests/verify_archive.py
python3 tests/verify_m10_archive.py
python3 tests/verify_readers.py
python3 tests/verify_wealth.py
python3 tests/verify_sheets.py
node --check portfolio/static/app.js
docker compose config --quiet
docker build --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t meridian-m10-check-app .
tests/run_review.sh meridian-m10-check-app
```

- 59 + 76 = 135 tests unitaires, 135 réussis, zéro échec, zéro ignoré. Même suite rejouée sous Docker, chiffres non cumulés. Cinq scripts de contrôle complémentaires réussis. L’avertissement de dépréciation du client httpx de Starlette reste présent. Sheets hors ligne.
- tests/test_m10.py et tests/test_m10_imports.py couvrent 22 cas supplémentaires. Simulation de 1 500 dates par réglage sur six réglages dont le 28/12/2026 au 27/01/2027. Fixe 130 réglé, reste nul. Variable 80 + 35 + 42 sur 200, reste 43. Après 73 de plus, dépassement 30. Solde 640, réserve 450, immédiat 190, clôture 290. Tests des signes, devises séparées, découvert intrajournalier et virement confirmé ou en transit.
- CSRF, hôte invalide, limite de requête, échappement, lecteur limité, révocation, aperçu avant écriture, refus de changement de profil. Les administrateurs existants sont de confiance et partagent toujours les profils. Pas de test d’intrusion.
- Nouvelle base et migration SQLite pré-M1 puis redémarrage avec le projet local meridian-m10-check, fichiers compose.yaml et compose.review.yaml, port 8117 limité à 127.0.0.1. Ancienne image locale d5f3ba570955, schéma v4 sans partial_payment. Solde fictif 1 280 à 50 %, montant conservé 640. Image finale AMD64 ae080dfc2ffb, processus UID 10001, santé Docker positive. Base et copie préalable 0600. Les treize tables attendues existent. integrity_check ok, foreign_key_check vide. Les sauvegardes chiffrées restaurées comparent 25 tables sur le parcours général et 13 tables non vides sur le parcours bancaire, avec recouvrement. Les volumes de test ont été conservés.
- Identifiants de mouvements uniques par lot, entrée unique dans chaque table de rapprochement, contrôle intertables dans le moteur sous transaction immédiate. Clés étrangères activées à la connexion. Les préférences et rappels dépendent de la connexion avec cascade. Comptes et profils sont archivés et les écritures restent conservées. Pas de suppression de données utilisateur.
- Bash -n sur les cinq scripts. Aide et commande sans argument identiques. Copie temporaire de la CLI redirigée vers le projet isolé pour status, stop, start et restart réels. Pour update, Git, installation et remplacement de la CLI simulés. Pour url, statut Serve JSON fictif avec deux ports et filtrage réel dans le conteneur. Pas de Tailscale installé. Le changement d’image Compose a été fait séparément du test CLI.

## Recette visuelle

Playwright et Chromium locaux, stockage temporaire synthétique. Avec PYTHONPATH=. et un mot de passe éphémère UX_PASSWORD, lancer `M10_UI=1 python3 tests/verify_wealth.py`, puis dans un autre terminal avec la même variable `node tests/ux.cjs`. Ensuite `TEST_URL=http://127.0.0.1:8108 TEST_PASSWORD="$UX_PASSWORD" CHROMIUM_PATH=/usr/bin/chromium node tests/browser.cjs`. L’environnement de recette utilisait NODE_PATH pour Playwright. Réserver ces commandes aux données synthétiques.

12 routes × 9 largeurs, 108 contrôles réussis, aucun débordement horizontal global, doublon d’identifiant ou date complète ISO détecté dans le texte principal vérifié. Contrôles de navigation, filtre et tri sur le montant, salaire en tête, fiche compte, rappel du 29 février, dialogues et thèmes. Ancien scénario browser.cjs initialement bloqué sur la connexion et les libellés historiques. Après adaptation, vente partielle, gain de 8,50 €, objectif de 10 mois, import Trade Republic, réimport sans ajout, annulation et changement de profil réussis. La simulation, la création du palier local historique et l’annulation du lot passent par les POST authentifiés du navigateur. Aucun ordre transmis.

[320](m10/320-0.png) · [375](m10/375-0.png) · [390](m10/390-0.png) · [768](m10/768-0.png) · [1024](m10/1024-0.png) · [1440](m10/1440-0.png) · [1920](m10/1920-0.png) · [Comptes](m10/390-1.png) · [Réel](m10/390-2.png) · [Prévisionnel](m10/390-10.png) · [Journal](m10/390-11.png) · [Aperçu](m10/preview.png) · [Sombre](m10/dark.png)

## Réserves

- ARM64, Raspberry Pi physique, gestes tactiles, tailnet et mise à jour système non validés. Aucun service de production modifié.
- Un seul compte par classeur. Les relevés réels des banques n’ont pas été utilisés. Les opérations Revolut non finalisées sont exclues, les frais non nuls bloquent la lecture. Le solde est proposé si la dernière journée Revolut ne comporte qu’une opération finalisée avec solde. Sinon il doit être vérifié et saisi. Le journal bancaire et le registre de courtage Trade Republic restent distincts.
- Les mouvements sans identifiant reposent sur une empreinte et un rang. Vérifier les exports partiels comportant plusieurs lignes identiques. L’entrée en transit est une hypothèse tant que le virement n’est pas associé à sa contrepartie dans le journal. Rapprocher les deux lignes dès réception pour éviter une projection trop élevée. La quote-part s’applique au patrimoine, la trésorerie est celle du compte entier. Le budget des plans et les plans d’investissement sont configurés séparément. Ne pas saisir deux fois une même prévision.
- [Checklist Raspberry Pi](VALIDATION.md) et [mise à jour, sauvegarde et retour arrière](MIGRATION.md).
