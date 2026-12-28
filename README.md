# Meridian — Personal Wealth Intelligence

Suivi privé du patrimoine, des investissements et de l’épargne. L’application reste locale par défaut. Le simulateur public reste autonome dans [docs/simulateur](docs/simulateur/index.md).

## Essai isolé

Avec Git et Docker Compose v2 récent, dans le terminal d’un ordinateur ou du Pi sous Linux 64 bits, exécuter les commandes suivantes. Le projet de recette utilise deux volumes dédiés. Choisir un port libre dans .env si 8096 est occupé.

```bash
git clone --branch main https://github.com/Gvte-Kali/Meridian.git meridian-review
cd meridian-review
cp .env.example .env
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml up -d --build --wait
docker compose -p meridian-review -f compose.yaml -f compose.review.yaml exec -T app python -m portfolio.admin setup
```

Ouvrir http://127.0.0.1:8096 sur cet hôte et créer le premier administrateur avec le code affiché. Depuis un PC, ouvrir un tunnel avec `ssh -N -L 8096:127.0.0.1:8096 utilisateur@adresse-du-pi`. Utiliser des exemples synthétiques. Le serveur et le simulateur public sont indépendants.

Pour mettre à jour la recette, suivre [la sauvegarde et le retour arrière](docs/MIGRATION.md), lancer `git pull --ff-only` puis répéter la commande Compose up. Pour diagnostiquer un échec, remplacer la fin de la commande après compose.review.yaml par `logs --tail 40 app`.

La CLI de l’installation Linux historique conserve les commandes `meridian help`, `meridian status`, `meridian url`, `meridian code`, `meridian accounts`, `meridian user` et `meridian update`. Elles ciblent l’installation habituelle. [Installation Linux](docs/installation/index.md) · [CSV](docs/configuration/pytr-et-csv.md) · [Suivi](docs/DEVELOPMENT_STATUS.md) · [Architecture](docs/ARCHITECTURE.md) · [Tests](docs/TEST_REPORT.md)

## Au quotidien

1. Dans **Comptes**, ajoutez un compte et son solde. Pour un compte joint, précisez votre part.
2. Cliquez sur **Importer** et choisissez un CSV. Vérifiez le profil et les destinations avant confirmation. Importez un seul fichier à la fois. Les relevés bancaires ne remplacent pas le solde manuel.
3. Dans **Budget**, classez les transactions et préparez vos dépenses mensuelles. La cloche affiche les rappels.
4. Avant toute mise à jour, créez une [sauvegarde chiffrée](docs/MIGRATION.md) et conservez-la hors de la machine.

Les formats réels Crédit Mutuel XLSX et Revolut restent à qualifier. Les administrateurs partagent tous les profils. Pour limiter la consultation à un profil, créez un lecteur dans **Paramètres → Utilisateurs**.

## Guides

- [Comptes, imports, budget, prélèvements, rappels, plans et objectifs](docs/BANKING.md)
- [Rendements, allocations, simulations et limites](docs/PERFORMANCE.md)
- [Référentiel et cours](docs/MARKET.md)
- [Google Sheets et demandes ChatGPT](docs/SHEETS.md)
- [Migration et restauration](docs/MIGRATION.md)
- [Recette et état des validations](docs/VALIDATION.md)

Pour une vérification automatisée sans réseau après construction, lancer `tests/run_review.sh`. Aucune commande ne demande l’installation de Python sur l’hôte pour utiliser Meridian.
