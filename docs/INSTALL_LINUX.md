# Installation Linux

La procédure s’adresse aux distributions AMD64 ou ARM64 avec Docker et Compose v2 en mode conteneurs Linux. Installer Docker par la méthode de la distribution. Git sert à récupérer et mettre à jour le code, et flock est utilisé par le lanceur Linux. Python et Node.js font partie des images applicatives.

Après clonage, pour une installation fraîche :

```bash
./scripts/install.sh --fresh
./scripts/setup-code.sh
```

Le profil Server est choisi par défaut. Pour une première installation destinée à fonctionner à la demande : `MERIDIAN_PROFILE=desktop ./scripts/install.sh --fresh`. Il configure la politique Docker `restart: no`. À la reprise, l’Engine vérifie les cotations dont l’intervalle est dépassé et récupère la fenêtre disponible chez le fournisseur dans la limite du quota. Il ne garantit pas la récupération des intervalles intrajournaliers.

Pour les Raspberry Pi existants, suivre [MIGRATION.md](MIGRATION.md). Sur Proxmox, utiliser une VM Linux compatible. Sur NAS et UmbrelOS, contrôler la disponibilité du moteur Docker, des volumes nommés, des montages du checkout et de Compose v2. Le lancement sur ces hôtes reste à vérifier.
