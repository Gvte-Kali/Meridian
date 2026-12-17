---
title: Installation
layout: default
nav_order: 2
has_children: true
permalink: /installation/
---
# Installation sur Raspberry Pi

Ce guide prépare un serveur sans interface graphique, administré en SSH.

## Prérequis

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

## Étapes

1. [Installer Docker](docker/).
2. [Installer Tailscale](tailscale/).
3. [Valider l'accès HTTPS](validation/).
4. [Déployer Meridian](meridian/).

Le futur installateur automatisera les étapes reproductibles, sans modifier inutilement le réseau ni supprimer les données existantes.
