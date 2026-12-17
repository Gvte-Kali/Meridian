# Meridian · Portfolio & Investment Management

Version de recette en français. Un seul conteneur Linux exécute l’application Python et utilise SQLite dans le volume Docker `meridian-lite_data`. L’installation et les mises à jour nécessitent Internet. Le suivi local fonctionne ensuite sans fournisseur ni compte externe.

## Installer sur Raspberry Pi OS 64 bits

Dans le terminal du Pi, vérifier les prérequis. Docker Engine avec le plugin Compose v2 récent et Git sont nécessaires. En cas d’absence, suivre [la procédure Docker pour Debian](https://docs.docker.com/engine/install/debian/) adaptée à la distribution. Le script ne modifie ni les droits système ni le pare-feu.

```bash
git --version
docker info
docker compose version
cd ~
git clone https://github.com/Gvte-Kali/Meridian.git meridian-lite
cd ~/meridian-lite
bash install.sh
```

Utiliser le compte GitHub autorisé sur le dépôt privé. Un dossier séparé protège l’ancienne installation. Le script vérifie Compose, construit l’image et attend le diagnostic SQLite. Conserver le code initial affiché dans le terminal jusqu’à la création du mot de passe. Relancer le script permet de retrouver ce code avant activation. Choisir un mot de passe unique de 12 caractères minimum.

Sur le Pi, ouvrir http://127.0.0.1:8090. Depuis le terminal d’un ordinateur avec OpenSSH, remplacer UTILISATEUR et ADRESSE_DU_PI, puis garder le tunnel ouvert pendant la consultation.

```bash
ssh -N -L 8090:127.0.0.1:8090 UTILISATEUR@ADRESSE_DU_PI
```

Ouvrir http://127.0.0.1:8090 sur cet ordinateur. L’application reste liée à la boucle locale du serveur. L’adresse de diagnostic est http://127.0.0.1:8090/api/v1/health.

## Autres hôtes

Depuis le dossier cloné sous Linux, macOS ou Windows avec Docker Desktop en mode conteneurs Linux, lancer dans le terminal ou PowerShell

```sh
docker compose up -d --build --wait
docker compose exec -T app python -m portfolio.admin setup
```

Le port peut être configuré avec `MERIDIAN_PORT=8091` dans un fichier .env local. Pour un accès HTTPS privé avec [Tailscale Serve](https://tailscale.com/kb/1312/serve), renseigner aussi `MERIDIAN_HOST=nom-du-pi.nom-du-reseau.ts.net` avec le véritable nom DNS et `MERIDIAN_HTTPS=1`. Relancer le déploiement, puis exécuter `tailscale serve --bg http://127.0.0.1:8090` sur le Pi. Utiliser alors l’URL HTTPS affichée. Les cookies sécurisés exigent HTTPS. Vérifier les règles d’accès du réseau privé.

## Sauvegarde et mise à jour

Depuis ~/meridian-lite sur le Pi, saisir deux fois une phrase distincte de 16 caractères minimum. Copier l’archive hors du Pi et conserver la phrase séparément.

```bash
docker compose exec app python -m portfolio.admin backup
docker compose cp app:/data/transfer.bin ./meridian-avant-mise-a-jour.bin
git pull --ff-only
bash install.sh
docker compose ps
```

Donner un nom différent à chaque copie. La sauvegarde contient toutes les tables et les secrets applicatifs chiffrés par AES-256-GCM avec dérivation scrypt. La clé Google est fournie à chaque export. La base active reste en clair sur le volume local. Pour arrêter et reprendre, utiliser `docker compose stop` et `docker compose start`. Conserver le volume lors des mises à jour.

Pour restaurer sur une nouvelle machine, cloner le dépôt, placer la copie sous le nom transfer.bin dans le dossier du projet et exécuter les commandes suivantes **avant le premier démarrage** depuis ce dossier. Le programme refuse de remplacer une base existante.

```bash
docker compose build
docker compose run --rm --no-deps -T app python -c "from pathlib import Path; import sys; Path('/data/transfer.bin').write_bytes(sys.stdin.buffer.read())" < transfer.bin
docker compose run --rm --no-deps app python -m portfolio.admin restore
bash install.sh
```

Utiliser Bash pour la redirection binaire. Les archives de l’ancienne édition PostgreSQL nécessitent une migration distincte.

## Recette et limites

[Checklist de test](tests.txt) · [Périmètre et travaux restants](ROADMAP.md) · [Architecture](ARCHITECTURE.md) · [Sécurité](SECURITY.md)

Les opérations et cours manuels sont saisis en euros. Un instantané mémorise le coût historique fourni. Les mouvements enregistrés ensuite actualisent la position. Une vente manuelle réalisée réduit la quantité. Les paliers de revente restent indépendants et ne déclenchent aucune transaction. Les objectifs utilisent le coût de la fraction vendue et les frais indiqués, avant fiscalité. Le pas est à vérifier par instrument.

Les imports sont limités au CSV français Trade Republic en euros. Sélectionner des portefeuilles PEA et DEFAULT dédiés. DEFAULT peut contenir des paiements bancaires. La valeur affichée couvre uniquement les titres. Un historique incomplet ou des montants ambigus suspendent la valorisation concernée. Les cours manuels sont partagés par ISIN et datés à la saisie.

Pour l’export facultatif, activer Google Sheets API, partager uniquement le classeur du profil avec le compte de service en édition et créer un onglet Positions. Paramètres demande l’identifiant du classeur, le JSON et le consentement au remplacement des colonnes A à F. Les cellules sont écrites en texte. Vérifier les autorisations avant de partager le document avec ChatGPT.
