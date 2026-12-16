# Meridian — Portfolio & Investment Management

Meridian prépare le suivi d’un patrimoine et la revente manuelle de titres. La nouvelle édition commence par une validation des fondations. La première interface en français est prévue en M01.

## Essayer M00

Dans le terminal ouvert à la racine du dépôt avec Python 3.12, lancer sous Linux ou macOS

```sh
python3 -m unittest -v portfolio.test_foundations
```

Sous Windows, dans PowerShell au même emplacement

```powershell
py -3.12 -m unittest -v portfolio.test_foundations
```

Les cinq essais doivent afficher OK. Le test SQLite crée une copie temporaire de données synthétiques. Aucune clé et aucun compte cloud ne sont requis.

Le nouveau code réside dans [portfolio](portfolio/). Les fichiers Compose, les scripts opérateur, engine et web à la racine appartiennent à [Investment Intelligence](https://github.com/Gvte-Kali/Meridian/tree/30ecb67). Conserver les volumes et secrets de toute installation existante. Les deux éditions ont des schémas distincts. Aucune migration de données réelles n’est disponible en M00.

[Architecture](ARCHITECTURE.md) · [Plan de développement](ROADMAP.md) · [Recette M00](tests.txt) · [Sécurité](SECURITY.md)
