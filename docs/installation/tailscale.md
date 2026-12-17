---
title: Tailscale et HTTPS
parent: Installation
nav_order: 2
layout: default
permalink: /installation/tailscale/
---
# Tailscale et HTTPS

Tailscale est installé sur l'hôte, pas dans le conteneur. Serve est inclus dans Tailscale.

## Installer et connecter le Pi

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

## Activer le DNS et les certificats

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

## Vérifier le réseau en cas de problème

```bash
ip -br addr
ip route
ls -l /etc/resolv.conf
getent hosts google.com
tailscale netcheck
```

Passer ensuite à la [recette HTTPS](../validation/).

Sources : [installation Linux](https://tailscale.com/docs/install/linux), [HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates), [Serve](https://tailscale.com/docs/features/tailscale-serve).
