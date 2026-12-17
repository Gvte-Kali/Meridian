---
title: Guide technique — Installation
layout: default
nav_exclude: true
search_exclude: true
permalink: /installation/technique/
---
# Installation sur Raspberry Pi
{: .no_toc }

Guide de déploiement, de la préparation de Raspberry Pi OS à l'accès à Meridian. Docker et Compose sont installés automatiquement si nécessaire. Toutes les commandes sont à exécuter sur le Raspberry Pi en SSH, sauf indication contraire.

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

Attendu : arm64, aarch64 et idéalement multi-user.target.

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

## Étape 2 — Installer Tailscale (facultatif)

Pour un accès HTTPS privé depuis un autre appareil, installer Tailscale sur l'hôte. Serve est inclus dans Tailscale. Pour un usage local uniquement, passer directement à l'étape 4.

### Installer et connecter le Pi

Le script provient du fournisseur officiel ; il est possible de le télécharger et de l'inspecter avant exécution.

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo systemctl enable --now tailscaled
sudo tailscale up
```

Ouvrir sur un ordinateur l'adresse d'authentification affichée, puis autoriser la machine. Aucun navigateur n'est requis sur le Pi.

## Étape 3 — Configurer MagicDNS et HTTPS (facultatif)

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

Sources : [installation Linux](https://tailscale.com/docs/install/linux), [HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates), [Serve](https://tailscale.com/docs/features/tailscale-serve).

---

## Étape 4 — Déployer Meridian

{: .note }
Meridian est actuellement en version de recette. L'installateur prend en charge Docker, Compose et les vérifications de démarrage : aucun conteneur de test n'est nécessaire.

### Installer

Le dépôt est public : aucun compte GitHub ni jeton n'est nécessaire pour le cloner. L'installateur serveur Linux installe Meridian dans `/opt/meridian-lite`, conserve les volumes et installe la commande CLI dans `/usr/local/bin`.

Depuis votre compte habituel (sans sudo). Docker et Git sont installés automatiquement sur Debian/Raspberry Pi OS 64 bits Bookworm ou Trixie si nécessaire. Tailscale reste facultatif et s'installe séparément :

```bash
curl -fsSL https://raw.githubusercontent.com/Gvte-Kali/Meridian/main/scripts/install-linux.sh -o /tmp/meridian-install-linux.sh
bash /tmp/meridian-install-linux.sh
```

Les invites utilisent Readline : flèches gauche/droite, correction et collage selon le terminal SSH. Chaque question précise le format attendu et redemande une valeur invalide. L'installateur demande si HTTPS doit être configuré et, le cas échéant, le nom DNS Tailscale complet. Il conserve un fichier .env existant et configure Serve sur HTTPS 443 uniquement si la configuration existante est vide ; sinon il demande une vérification manuelle. Si le système signale un redémarrage nécessaire via /run/reboot-required, le script s'arrête : redémarrer puis relancer la même commande. Aucune reprise automatique n'est prévue : le système doit être à jour avant installation. Si une ancienne installation existe ailleurs, ne pas lancer deux instances concurrentes : le nom Compose et le volume sont identiques.

Pour créer le compte administrateur, consulter le code confidentiel depuis le terminal du serveur :

```bash
meridian code
```

La commande utilise sudo et nécessite un terminal interactif. Le code est conservé dans la base SQLite du volume Docker `meridian-lite_data`, sans fichier secret supplémentaire. Après la création du mot de passe (12 caractères minimum), le code est supprimé de la base active et la commande indique que le compte est déjà configuré. Ne jamais communiquer le code. Le conteneur doit être démarré.

### Accès distant

Si HTTPS a été choisi, ouvrir l'adresse HTTPS affichée par Tailscale Serve depuis un appareil autorisé. Le port externe est 443 ; le port 8090 reste lié à localhost. Si l'installateur signale une configuration Serve existante, consulter `sudo tailscale serve status` et `sudo tailscale funnel status` sans supprimer les routes d'autres services. Si le port HTTPS 443 est libre, exécuter `sudo tailscale serve --bg --https=443 http://127.0.0.1:8090`.

Pour la configuration locale sans HTTPS, utiliser un tunnel SSH depuis un ordinateur :

```bash
ssh -N -L 8090:127.0.0.1:8090 UTILISATEUR@ADRESSE_DU_PI
```

Ouvrir http://127.0.0.1:8090. Ce mode suppose MERIDIAN_HTTPS=0 et l'absence de restriction à un nom d'hôte distant.

## Étape 5 — Administrer Meridian en CLI

La commande est installée dans `/usr/local/bin/meridian` et ne nécessite pas de recharger Bash ou Zsh si ce dossier est dans le PATH. Une ancienne fonction déjà chargée peut être retirée avec `unset -f meridian` (Bash) ou `unfunction meridian` (Zsh).

Depuis n'importe quel dossier :

```bash
meridian start
meridian stop
meridian restart
meridian status
meridian code
meridian update
```

Ces commandes ciblent uniquement le service app du projet Meridian et utilisent sudo. Elles ne suppriment aucun volume et ne reconstruisent pas l'image. Le démarrage suppose que le conteneur a déjà été créé par l'installation. Tailscale Serve reste configuré lors d'un arrêt de Meridian.

La commande `meridian update` récupère les modifications sur main, reconstruit le conteneur, actualise le CLI et affiche son état. Elle conserve le volume et ne modifie pas Tailscale. Effectuer une sauvegarde avant une mise à jour importante.

Consulter le [README du dépôt](https://github.com/Gvte-Kali/Meridian/blob/main/README.md) pour les sauvegardes, mises à jour et limitations actuelles. Ne jamais supprimer le volume de données lors d'une mise à jour.

---

## Étape 6 — Désinstaller Meridian

Depuis n'importe quel dossier, lancer la commande suivante sans sudo :

```bash
meridian uninstall
```

Elle ouvre le menu interactif de désinstallation avec les mêmes confirmations que le script autonome. Aucun effacement n'est effectué sans confirmation.

Si la commande est absente (ancienne installation), télécharger le désinstallateur depuis le compte habituel :

```bash
curl -fsSL https://raw.githubusercontent.com/Gvte-Kali/Meridian/main/scripts/uninstall-linux.sh -o "$HOME/meridian-uninstall-linux.sh"
bash "$HOME/meridian-uninstall-linux.sh"
```

Choix 1 (défaut) conserve le volume SQLite et copie .env dans le dossier personnel. Choix 2 efface également les données après confirmation SUPPRIMER. Copier toute sauvegarde hors de /opt/meridian-lite avant de continuer. Docker et Tailscale restent installés ; vérifier et retirer manuellement la route Serve 443 si elle est exclusivement dédiée à Meridian. Pour réinstaller avec les données conservées, recréer les mêmes paramètres HTTPS ou remettre la copie .env dans le dossier cloné avant le déploiement.

### Compte de connexion

À la première activation, choisir un identifiant (3 à 40 caractères ASCII : lettres, chiffres, point, tiret ou underscore) et un mot de passe. Sur une installation déjà activée avant cette évolution, utiliser `admin` et le mot de passe existant. Modifier ensuite l'identifiant dans Profils et paramètres → Compte de connexion, avec confirmation du mot de passe. Une reconnexion est nécessaire.

Depuis le serveur, `meridian accounts` affiche via sudo l'identifiant administrateur et la liste des profils patrimoniaux, jamais les mots de passe ni le code initial. Le conteneur doit être démarré. Les profils ne sont pas des comptes de connexion indépendants.
