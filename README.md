# Meridian · Portfolio & Investment Management

Version de recette en français. Un seul conteneur Linux exécute l’application Python et utilise SQLite dans le volume Docker `meridian-lite_data`. L’installation et les mises à jour nécessitent Internet. Le suivi local fonctionne ensuite sans fournisseur ni compte externe.

## Installer sur Raspberry Pi OS 64 bits

L’installateur installe Docker Engine, Compose v2 et Git si nécessaire sur Debian/Raspberry Pi OS 64 bits Bookworm ou Trixie. Les installations Docker fonctionnelles sont conservées. Voir le [guide d'installation](https://gvte-kali.github.io/Meridian/installation/) pour Tailscale et les étapes manuelles. Si un redémarrage est signalé, redémarrer puis relancer l’installateur ; aucun redémarrage ni reprise automatique n'est prévu.

Le dépôt est public. Depuis le compte utilisateur habituel, sans sudo :

```bash
curl -fsSL https://raw.githubusercontent.com/Gvte-Kali/Meridian/main/scripts/install-linux.sh -o /tmp/meridian-install-linux.sh
bash /tmp/meridian-install-linux.sh
```

L'installation serveur utilise `/opt/meridian-lite`. Le script conserve les volumes et la configuration existante, demande les paramètres HTTPS si nécessaire et installe la commande CLI dans /usr/local/bin, sans rechargement du shell standard. Il ne met pas automatiquement à jour un dépôt existant.

Pour obtenir le code confidentiel avant la création du compte (mot de passe de 12 caractères minimum), lancer `meridian code` dans un terminal interactif. La commande demande une autorisation sudo et lit le code depuis SQLite ; après activation, le code est supprimé de la base active. Le conteneur doit être démarré. Ne jamais partager ce code.

Depuis le terminal, utiliser `meridian start`, `meridian stop`, `meridian restart` ou `meridian status`.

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

Sur Linux, après sauvegarde, lancer `meridian update` sans sudo. Git reste exécuté avec le compte utilisateur et les opérations Docker utilisent sudo. La commande refuse les modifications suivies non validées et conserve le volume.

Depuis /opt/meridian-lite sur le Pi (utiliser sudo pour les commandes Docker et pour bash install.sh si nécessaire), saisir deux fois une phrase distincte de 16 caractères minimum. Copier l’archive hors du Pi et conserver la phrase séparément.

```bash
sudo docker compose exec app python -m portfolio.admin backup
sudo docker compose cp app:/data/transfer.bin ./meridian-avant-mise-a-jour.bin
git pull --ff-only
sudo bash install.sh
sudo docker compose ps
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

Les imports sont limités au CSV français Trade Republic en euros. Les opérations PEA et DEFAULT sont orientées vers le PEA et le CTO du profil. DEFAULT peut contenir des paiements bancaires. L’aperçu permet de classer les mouvements de liquidités inconnus sans renvoyer le fichier. Les règles facultatives et les opérations sont validées dans la même transaction SQLite. [Lire le rapport et gérer les règles](docs/utilisation/index.md). La valeur affichée couvre uniquement les titres. Un historique incomplet ou des montants ambigus suspendent la valorisation concernée. Les cours manuels sont partagés par ISIN et datés à la saisie.

Pour l’export facultatif, activer Google Sheets API, partager uniquement le classeur du profil avec le compte de service en édition et créer un onglet Positions. Paramètres demande l’identifiant du classeur, le JSON et le consentement au remplacement des colonnes A à F. Les cellules sont écrites en texte. Vérifier les autorisations avant de partager le document avec ChatGPT.

## Désinstallation Linux

Lancer `meridian uninstall` depuis le compte utilisateur habituel, sans sudo. Le menu interactif conserve les données par défaut.

Voir le [guide](https://gvte-kali.github.io/Meridian/installation/) pour le script de désinstallation standard (volume conservé) ou complète (confirmation explicite et effacement des données). Les autres conteneurs, Docker et Tailscale sont conservés.

## Compte de connexion

Choisir un identifiant à l'activation. Les installations déjà activées utilisent initialement `admin` avec leur mot de passe existant. L'identifiant est modifiable dans Profils et paramètres → Compte de connexion. `meridian accounts` liste l'identifiant et les profils via sudo, sans divulguer les secrets.

## Interface et importations

Le guide [d’utilisation](docs/utilisation/index.md) décrit le compte courant fusionné, les filtres par calendrier et la suppression sélective des imports.

## Administrateurs et récupération

Dans Paramètres > Utilisateurs, créer, renommer, désactiver, réactiver, supprimer ou réinitialiser un compte. Tous les comptes ont les mêmes droits administrateur sur tous les profils ; ne créer que des comptes de confiance. La migration conserve l’identifiant et le mot de passe existants mais impose une reconnexion. Les patrimoines ne sont pas liés aux comptes.

```bash
meridian users
meridian user add secours
meridian user passwd secours
meridian user rename secours admin-secours
meridian user disable admin-secours
meridian user enable admin-secours
meridian user delete admin-secours
```

Les mots de passe sont saisis sans écho, jamais en argument. Les commandes nécessitent sudo et une image Docker Meridian déjà construite ; elles utilisent le volume existant, même si le service web est arrêté. Le dernier administrateur actif est protégé. Une modification invalide les anciennes sessions du compte.
