---
title: Docker et Compose
parent: Installation
nav_order: 1
layout: default
permalink: /installation/docker/
---
# Docker et Compose

Procédure validée par l'utilisateur sur Debian 13 ARM64. Utiliser le dépôt officiel Docker. Sur une machine déjà utilisée, vérifier les paquets existants avant de supprimer quoi que ce soit.

```bash
command -v docker
dpkg -l | grep -E 'docker|containerd|runc'
```

## Ajouter le dépôt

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

## Installer et vérifier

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
