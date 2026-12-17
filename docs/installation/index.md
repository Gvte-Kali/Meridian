---
title: Installation
layout: default
nav_order: 2
permalink: /installation/
---
# Installation sur Raspberry Pi
{: .no_toc }

Guide complet, de la préparation de Raspberry Pi OS au déploiement de Meridian en HTTPS privé. Toutes les commandes sont à exécuter sur le Raspberry Pi en SSH, sauf indication contraire.

## Sommaire
{: .no_toc }

1. TOC
{:toc}

---

## Étape 1 — Préparer le Raspberry Pi

- Raspberry Pi 3 B+ ou supérieur, alimentation adaptée et stockage persistant.
- Raspberry Pi OS Lite 64 bits, Debian 13 Trixie pour cette procédure.
- Connexion Internet et accès SSH avec sudo.
- Compte Tailscale pour l'accès distant facultatif.

Dans le terminal SSH du Raspberry Pi :

```bash
cat /etc/os-release
dpkg --print-architecture
uname -m
systemctl get-default
free -h
df -h
```

Attendu : arm64, aarch64 et idéalement multi-user.target. La machine utilisée pour la recette dispose d'environ 905 Mio de RAM utilisable. Sa sortie Fastfetch mentionnait néanmoins labwc : le caractère strictement Lite de cette installation n'est pas confirmé.

```bash
sudo apt update
sudo apt full-upgrade -y
sudo apt install -y ca-certificates curl git
```

Redémarrer si nécessaire, puis se reconnecter en SSH.

### Prérequis mémoire et swap (cgroups)

Docker doit pouvoir limiter la mémoire et le swap des conteneurs. Un swap actif sur l'hôte ne suffit pas à garantir cette capacité.

```bash
cat /proc/cmdline
cat /sys/fs/cgroup/cgroup.controllers
free -h
swapon --show
```

Sous cgroups v2, la liste des contrôleurs doit contenir `memory`. Si Docker est déjà installé :

```bash
sudo docker info --format 'MemoryLimit={{.MemoryLimit}} SwapLimit={{.SwapLimit}}'
```

Attendu : les deux valeurs à true. Si la mémoire est désactivée sur Raspberry Pi OS Bookworm/Trixie, sauvegarder puis éditer le fichier de démarrage :

```bash
sudo cp /boot/firmware/cmdline.txt "/boot/firmware/cmdline.txt.bak.$(date +%Y%m%d-%H%M%S)"
sudo nano /boot/firmware/cmdline.txt
```

Retirer le paramètre explicite `cgroup_disable=memory` s'il est présent et ajouter les paramètres suivants s'ils sont absents, sans supprimer les autres paramètres de démarrage :

```text
cgroup_enable=memory cgroup_memory=1
```

{: .warning }
Le fichier cmdline.txt doit rester sur une seule ligne. Ne pas remplacer son contenu. Redémarrer manuellement puis vérifier à nouveau Docker. Si le contrôleur mémoire est présent mais SwapLimit reste false, vérifier la configuration du noyau et de Docker avant d'ajouter d'autres paramètres. Sous cgroups v1, swapaccount=1 peut être nécessaire ; ne pas l'ajouter systématiquement sous v2.

**Validation sur Raspberry Pi 3 B+ ARM64 — 17 décembre 2026 :** l'ajout de ces deux paramètres dans `/boot/firmware/cmdline.txt`, suivi de la vérification Docker, a permis de résoudre les avertissements « No memory limit support » et « No swap limit support ». Résultat communiqué par l'utilisateur :

```text
MemoryLimit=true SwapLimit=true
```

Si le fichier a été modifié, enregistrer puis exécuter `sudo reboot` avant la vérification. Il n'est pas nécessaire de modifier un système qui retourne déjà les deux valeurs à true.

Un swap actif d'environ 512 Mio à 1 Gio est une réserve indicative pour le Pi 3. Conserver le mécanisme existant (zram ou fichier swap) s'il fonctionne. L'installateur affiche les ressources, avertit si aucun swap n'est actif et refuse de poursuivre si Docker ne prend pas en charge les limites mémoire/swap. Il ne modifie pas le démarrage, ne crée pas de swap et ne redémarre jamais automatiquement.

Sources : [Raspberry Pi — configuration](https://www.raspberrypi.com/documentation/computers/configuration.html), [Docker — limites de ressources](https://docs.docker.com/engine/containers/resource_constraints/).

---

## Étape 2 — Installer Docker et Compose

{: .note }
Cette étape manuelle est facultative : l'installateur de l'étape 8 installe désormais Docker Engine, Compose et Git si nécessaire. Pour effectuer la recette Nginx avant le déploiement, installer Docker manuellement ici.

Procédure validée par l'utilisateur sur Debian 13 ARM64. Utiliser le dépôt officiel Docker. Sur une machine déjà utilisée, vérifier les paquets existants avant de supprimer quoi que ce soit.

```bash
command -v docker
dpkg -l | grep -E 'docker|containerd|runc'
```

### Ajouter le dépôt

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: trixie
Components: stable
Architectures: arm64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
```

### Installer et vérifier

```bash
sudo apt install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo systemctl enable --now containerd
sudo docker version
sudo docker compose version
sudo docker run --rm hello-world
```

Attendu : le service Docker fonctionne et hello-world affiche son message de réussite.

{: .warning }
Conserver sudo pour les commandes Docker. Le groupe docker confère des privilèges équivalents à root. Ne pas utiliser de nettoyage global des volumes.

Source : [Docker Engine pour Debian](https://docs.docker.com/engine/install/debian/).

---

## Étape 3 — Installer Tailscale

Tailscale est installé sur l'hôte, pas dans le conteneur. Serve est inclus dans Tailscale.

### Installer et connecter le Pi

La méthode courte suivante a été validée par l'utilisateur. Le script provient du fournisseur officiel ; il est possible de le télécharger et de l'inspecter avant exécution.

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo systemctl enable --now tailscaled
sudo tailscale up
```

Ouvrir sur un ordinateur l'adresse d'authentification affichée, puis autoriser la machine. Aucun navigateur n'est requis sur le Pi.

```bash
tailscale status
tailscale ip -4
tailscale netcheck
```

## Étape 4 — Configurer MagicDNS et HTTPS

Depuis un ordinateur, ouvrir la [console DNS Tailscale](https://console.tailscale.com/admin/dns?refreshed=true).

Vérifier :

| Réglage | État attendu |
|:--|:--|
| MagicDNS | Activé — bouton « Disable MagicDNS… » |
| HTTPS Certificates | Activé — bouton « Disable HTTPS… » |
| Global nameservers | Laisser les réglages locaux si aucun besoin particulier |

Le DNS MagicDNS utilise l'adresse 100.100.100.100. Ne pas remplacer le gestionnaire réseau existant si tout fonctionne.

{: .note }
Les noms DNS des machines certifiées peuvent apparaître dans les journaux publics de transparence TLS. Serve reste privé, selon les permissions du tailnet. Ne pas activer Funnel.

### Vérifier le réseau en cas de problème

```bash
ip -br addr
ip route
ls -l /etc/resolv.conf
getent hosts google.com
tailscale netcheck
```

Sources : [installation Linux](https://tailscale.com/docs/install/linux), [HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates), [Serve](https://tailscale.com/docs/features/tailscale-serve).

---

## Étape 5 — Tester Docker et Tailscale Serve

Ce test utilise Nginx temporairement. Il ne contient aucune donnée financière.

```bash
sudo docker run -d \
  --name meridian-test \
  --restart unless-stopped \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
sudo docker ps
curl -I http://127.0.0.1:8080
```

Attendu : HTTP 200 OK. Le service écoute uniquement sur la boucle locale.

```bash
sudo tailscale serve --bg 8080
sudo tailscale serve status
sudo tailscale funnel status
```

Serve affiche une adresse HTTPS de type `https://nom-du-pi.nom-du-tailnet.ts.net/` et un proxy vers http://127.0.0.1:8080. Ne pas activer Funnel.

Depuis un appareil connecté au tailnet, ouvrir l'adresse affichée et vérifier la page Nginx et le certificat. Répéter depuis un téléphone en réseau mobile avec Tailscale.

### Résultats de recette — 17 décembre 2026

| Contrôle | État |
|:--|:--|
| Docker et installation Tailscale | Confirmés par l'utilisateur |
| Téléchargement et démarrage Nginx ARM64 | Confirmé par la sortie terminal |
| HTTP local | 200 OK |
| Configuration Serve | Proxy HTTPS créé en arrière-plan |
| Navigation HTTPS depuis un client | Fonctionnement signalé par l'utilisateur ; détail du test non fourni |
| Funnel désactivé | À vérifier |
| Persistance après redémarrage | À vérifier |
| Mesures de ressources | À effectuer |

## Étape 6 — Vérifier la persistance et les ressources

```bash
sudo reboot
```

Après reconnexion :

```bash
systemctl is-active docker
systemctl is-active tailscaled
sudo docker ps
sudo tailscale serve status
free -h
uptime
sudo docker stats --no-stream
```

## Étape 7 — Nettoyer le conteneur de test

Si le port HTTPS 443 est toujours exclusivement utilisé par ce test :

```bash
sudo tailscale serve --https=443 off
sudo docker rm -f meridian-test
sudo docker rmi nginx:alpine
```

Docker et Tailscale restent installés. Ne pas supprimer les volumes d'autres applications.

---

## Étape 8 — Déployer Meridian

{: .note }
Cette procédure correspond au code actuellement présent dans le dépôt. La recette sur Raspberry Pi 3 reste à réaliser.

### Installer

Le dépôt est public : aucun compte GitHub ni jeton n'est nécessaire pour le cloner. L'installateur serveur Linux installe Meridian dans `/opt/meridian-lite`, conserve les volumes et installe la commande CLI dans `/usr/local/bin`.

Depuis votre compte habituel (sans sudo). Docker et Git sont installés automatiquement sur Debian/Raspberry Pi OS 64 bits Bookworm ou Trixie si nécessaire. Tailscale reste facultatif et s'installe séparément :

```bash
curl -fsSL https://raw.githubusercontent.com/Gvte-Kali/Meridian/main/scripts/install-linux.sh -o /tmp/meridian-install-linux.sh
less /tmp/meridian-install-linux.sh
bash /tmp/meridian-install-linux.sh
```

Les invites utilisent Readline : flèches gauche/droite, correction et collage selon le terminal SSH. Chaque question précise le format attendu et redemande une valeur invalide. L'installateur demande si HTTPS doit être configuré et, le cas échéant, le nom DNS Tailscale complet. Il conserve un fichier .env existant et configure Serve sur HTTPS 443 uniquement si la configuration existante est vide ; sinon il demande une vérification manuelle. Si le système signale un redémarrage nécessaire via /run/reboot-required, le script s'arrête : redémarrer puis relancer la même commande. Aucune reprise automatique n'est prévue : le système doit être à jour avant installation. Si une ancienne installation existe ailleurs, ne pas lancer deux instances concurrentes : le nom Compose et le volume sont identiques.

Conserver le code initial affiché dans le terminal jusqu'à la création du mot de passe (12 caractères minimum).

### Accès distant

Après nettoyage du conteneur de test et vérification de l'absence de conflit sur le port HTTPS :

```bash
sudo tailscale serve --bg 8090
sudo tailscale serve status
```

Ouvrir l'adresse HTTPS affichée depuis un appareil autorisé. Le port 8090 reste lié à localhost.

Pour la configuration locale sans HTTPS, utiliser un tunnel SSH depuis un ordinateur :

```bash
ssh -N -L 8090:127.0.0.1:8090 UTILISATEUR@ADRESSE_DU_PI
```

Ouvrir http://127.0.0.1:8090. Ce mode suppose MERIDIAN_HTTPS=0 et l'absence de restriction à un nom d'hôte distant.

## Étape 9 — Administrer Meridian en CLI

La commande est installée dans `/usr/local/bin/meridian` et ne nécessite pas de recharger Bash ou Zsh si ce dossier est dans le PATH. Une ancienne fonction déjà chargée peut être retirée avec `unset -f meridian` (Bash) ou `unfunction meridian` (Zsh).

Depuis n'importe quel dossier :

```bash
meridian start
meridian stop
meridian restart
meridian status
```

Ces commandes ciblent uniquement le service app du projet Meridian et utilisent sudo. Elles ne suppriment aucun volume et ne reconstruisent pas l'image. Le démarrage suppose que le conteneur a déjà été créé par l'installation. Tailscale Serve reste configuré lors d'un arrêt de Meridian.

Consulter le [README du dépôt](https://github.com/Gvte-Kali/Meridian/blob/main/README.md) pour les sauvegardes, mises à jour et limitations actuelles. Ne jamais supprimer le volume de données lors d'une mise à jour.

---

Le futur installateur automatisera les étapes reproductibles, sans modifier inutilement le réseau ni supprimer les données existantes.

## Étape 10 — Désinstaller Meridian

Depuis n'importe quel dossier, lancer la commande suivante sans sudo :

```bash
meridian uninstall
```

Elle ouvre le menu interactif de désinstallation avec les mêmes confirmations que le script autonome. Aucun effacement n'est effectué sans confirmation.

Si la commande est absente (ancienne installation), télécharger et inspecter le désinstallateur depuis le compte habituel :

```bash
curl -fsSL https://raw.githubusercontent.com/Gvte-Kali/Meridian/main/scripts/uninstall-linux.sh -o "$HOME/meridian-uninstall-linux.sh"
less "$HOME/meridian-uninstall-linux.sh"
bash "$HOME/meridian-uninstall-linux.sh"
```

Choix 1 (défaut) conserve le volume SQLite et copie .env dans le dossier personnel. Choix 2 efface également les données après confirmation SUPPRIMER. Copier toute sauvegarde hors de /opt/meridian-lite avant de continuer. Docker et Tailscale restent installés ; vérifier et retirer manuellement la route Serve 443 si elle est exclusivement dédiée à Meridian. Pour réinstaller avec les données conservées, recréer les mêmes paramètres HTTPS ou remettre la copie .env dans le dossier cloné avant le déploiement.
