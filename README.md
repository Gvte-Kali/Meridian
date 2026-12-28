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
