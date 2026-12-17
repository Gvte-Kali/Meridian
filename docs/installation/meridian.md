---
title: Déployer Meridian
parent: Installation
nav_order: 4
layout: default
permalink: /installation/meridian/
---
# Déployer Meridian

{: .note }
Cette procédure correspond au code actuellement présent dans le dépôt. La recette sur Raspberry Pi 3 reste à réaliser.

## Installer

Le dépôt étant privé, utiliser une authentification GitHub autorisée (par exemple une clé SSH ou un gestionnaire d'identifiants). Ne jamais intégrer un jeton dans l'URL ou les journaux.

```bash
cd ~
git clone https://github.com/Gvte-Kali/Meridian.git meridian-lite
cd ~/meridian-lite
```

Pour un accès HTTPS, créer ou modifier le fichier .env sans écraser d'autres réglages :

```dotenv
MERIDIAN_PORT=8090
MERIDIAN_HOST=nom-du-pi.nom-du-tailnet.ts.net
MERIDIAN_HTTPS=1
```

Remplacer le nom DNS par celui de la machine, sans https:// ni barre finale. Si aucun accès distant n'est souhaité, conserver les réglages locaux par défaut.

```bash
sudo bash install.sh
sudo docker compose ps
```

Conserver le code initial affiché dans le terminal jusqu'à la création du mot de passe (12 caractères minimum).

## Accès distant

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

Consulter le [README du dépôt](https://github.com/Gvte-Kali/Meridian/blob/main/README.md) pour les sauvegardes, mises à jour et limitations actuelles. Ne jamais supprimer le volume de données lors d'une mise à jour.
