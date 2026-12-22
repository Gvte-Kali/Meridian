# Meridian

**Gestion de patrimoine et simulateur d’investissement personnel.**

Meridian permet de suivre ses finances et de calculer ses objectifs de revente, sans abonnement logiciel ni passage automatique d’ordres.

[Documentation](https://gvte-kali.github.io/Meridian/) · [Essayer le simulateur libre en ligne](https://gvte-kali.github.io/Meridian/simulateur/)

## Fonctionnalités

- Suivi du compte courant, du CTO, du PEA et du Livret A.
- Import des relevés CSV français de Trade Republic (aperçu, dédoublonnage, validation).
- Référentiel local : ajout manuel d'un ISIN même sans position détenue.
- Simulateur de revente avec frais, fiscalité estimée et objectifs de bénéfice.
- Projection d’épargne avec intérêts composés et inflation.
- Actualisation facultative des cours, profils multiples et interface mobile.
- Hébergement privé avec Docker et SQLite.

Le [guide CSV, pytr et ISIN](docs/configuration/pytr-et-csv.md) explique les formats pris en charge et l'ajout d'instruments.

## Installation rapide

Sur Raspberry Pi OS ou Debian 64 bits (Bookworm ou Trixie), depuis votre compte habituel, sans sudo :

```bash
curl -fsSL https://raw.githubusercontent.com/Gvte-Kali/Meridian/main/scripts/install-linux.sh -o /tmp/meridian-install-linux.sh
bash /tmp/meridian-install-linux.sh
```

Ouvrez Meridian à l’adresse locale indiquée par l’installation. Pour créer le premier compte, utilisez `meridian code` et gardez le code confidentiel.

[Guide d’installation et accès privé](https://gvte-kali.github.io/Meridian/installation/)

## Commandes principales

| Commande | Fonction |
| --- | --- |
| `meridian` | Afficher l’aide |
| `meridian start` | Démarrer |
| `meridian stop` | Arrêter |
| `meridian restart` | Redémarrer |
| `meridian status` | Vérifier le service |
| `meridian update` | Mettre à jour sans effacer les données |
| `meridian users` | Lister les administrateurs |
| `meridian uninstall` | Désinstaller (données conservées par défaut) |

## Documentation

- [Utilisation](docs/utilisation/index.md)
- [Configuration](docs/configuration/index.md)
- [Installation, sauvegarde et restauration](docs/installation/technique/index.md)
- [Architecture](ARCHITECTURE.md) · [Sécurité](SECURITY.md) · [Roadmap](ROADMAP.md) · [Tests](tests.txt)

Les données restent sur votre serveur, sauf exports et fournisseurs externes activés volontairement. Tous les comptes de connexion sont administrateurs. Les résultats financiers sont des estimations, pas des garanties de rendement.
