---
title: Recette infrastructure
parent: Installation
nav_order: 3
layout: default
permalink: /installation/validation/
---
# Valider Docker et HTTPS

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

## Résultats de recette — 17 décembre 2026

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

## Redémarrage et mesures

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

## Nettoyer le test

Si le port HTTPS 443 est toujours exclusivement utilisé par ce test :

```bash
sudo tailscale serve --https=443 off
sudo docker rm -f meridian-test
sudo docker rmi nginx:alpine
```

Docker et Tailscale restent installés. Ne pas supprimer les volumes d'autres applications.
