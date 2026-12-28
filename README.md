# Meridian — Personal Wealth Intelligence

Suivi privé du patrimoine, des investissements et de l’épargne. Cette branche sert à la recette. Le simulateur public reste autonome dans [docs/simulateur](docs/simulateur/index.md).

## Essai isolé

Avec Git et Docker Compose v2 récent, dans le terminal d’un ordinateur ou du Pi sous Linux 64 bits, exécuter les commandes suivantes. Le projet de recette utilise deux volumes dédiés. Choisir un port libre dans .env si 8096 est occupé.

```bash
git clone --branch refactor/personal-wealth-intelligence https://github.com/Gvte-Kali/Meridian.git meridian-review
cd meridian-review
cp .env.example .env
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml up -d --build --wait
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml exec -T app python -m portfolio.admin setup
```

Ouvrir http://127.0.0.1:8096 sur cet hôte et créer le premier administrateur avec le code affiché. Depuis un PC, ouvrir un tunnel avec `ssh -N -L 8096:127.0.0.1:8096 utilisateur@adresse-du-pi`. Utiliser des exemples synthétiques. Le serveur et le simulateur public sont indépendants.

Pour mettre à jour la recette, suivre [la sauvegarde et le retour arrière](docs/MIGRATION.md), lancer `git pull --ff-only` puis répéter la commande Compose up. Pour diagnostiquer un échec, remplacer la fin de la commande après compose.review.yaml par `logs --tail 40 app`.

La CLI de l’installation Linux historique conserve les commandes `meridian help`, `meridian status`, `meridian code`, `meridian accounts`, `meridian user` et `meridian update`. Elles ciblent l’installation habituelle. [Installation Linux](docs/installation/index.md) · [CSV](docs/configuration/pytr-et-csv.md) · [Suivi](docs/DEVELOPMENT_STATUS.md) · [Architecture](docs/ARCHITECTURE.md) · [Tests](docs/TEST_REPORT.md)

## Premier compte de test

Dans **Comptes**, vérifier le profil actif puis ouvrir **Ajouter un compte ou une dette**. Saisir un établissement et un solde non repris ailleurs. Exemple synthétique pour un compte joint de 120,50 EUR détenu à 50 %, le net manuel est de 60,25 EUR. Ouvrir la ligne pour modifier les informations ou enregistrer un relevé. La date la plus récente prévaut, puis la dernière saisie à date égale. L’archivage conserve les relevés et retire le solde du total. Les administrateurs ont tous accès aux profils.

## Guides

- [Comptes, imports, budget, prélèvements, rappels, plans et objectifs](docs/BANKING.md)
- [Rendements, allocations, simulations et limites](docs/PERFORMANCE.md)
- [Référentiel et cours](docs/MARKET.md)
- [Google Sheets et demandes ChatGPT](docs/SHEETS.md)
- [Migration et restauration](docs/MIGRATION.md)
- [Recette et état des validations](docs/VALIDATION.md)

Pour une vérification automatisée sans réseau après construction, lancer `tests/run_review.sh`. Aucune commande ne demande l’installation de Python sur l’hôte pour utiliser Meridian.

## Partager une synthèse en lecture seule

Dans **Paramètres → Utilisateurs**, choisir **Créer un accès en lecture seule** et sélectionner le profil. Le lecteur voit les totaux, la capacité d’épargne et les positions de ce seul profil. Il ne voit ni les libellés bancaires ni les autres patrimoines et ne peut pas modifier les opérations. Désactiver le compte pour révoquer son accès. Les anciens comptes restent administrateurs de toute l’installation.

## Suivre ses investissements

Pour les opérations manuelles en devises, conserver le justificatif du taux et saisir les frais en euros. Après une division de titres, renseigner un nouveau cours. Les imports de titres restent limités aux opérations en euros. Les compositions d’ETF et relevés annuels sont à renseigner avec leur date et leur source. Voir le [guide du marché](docs/MARKET.md) et les [limites de la recette](docs/DEVELOPMENT_STATUS.md).
