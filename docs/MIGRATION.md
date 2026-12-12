# Adopter le dépôt sur le Raspberry Pi

Cette procédure suppose que le Compose historique fonctionne déjà dans `/opt/meridian` et que la PR a été relue puis intégrée sur `main`. Les deux projets Compose partageront `meridian_net`. Le nouveau projet `meridian-engine` ajoute l’Engine et Meridian Web. PostgreSQL et n8n conservent leurs conteneurs et leurs volumes.

1. Identifier le fichier Compose réellement chargé et les montages avec `docker compose ls`, `docker network inspect meridian_net` et `docker inspect --format '{{json .Mounts}}' meridian-db meridian-n8n`. Comparer les noms aux valeurs d’`AGENTS.md`. Depuis `/opt/meridian`, relever `git status --short` et conserver l’historique local.
2. Configurer l’accès GitHub en lecture seule sur le Pi, puis créer un checkout voisin et contrôler son origine.

   ```bash
   git clone git@github.com:Gvte-Kali/Meridian.git /opt/meridian-engine
   cd /opt/meridian-engine
   git status -sb
   git remote get-url origin
   ```

3. Avant de migrer, sauvegarder les deux bases avec `./scripts/backup.sh`. Le script utilise le compte de l’instance PostgreSQL déjà démarrée. Vérifier la lisibilité des dumps et les copier vers un stockage privé distinct. Conserver séparément et sous accès restreint le fichier Compose historique, son `.env` (dont `N8N_ENCRYPTION_KEY`), le volume n8n et, si nécessaire, les fichiers de configuration référencés par les montages. Pour une sauvegarde cohérente du volume n8n et de sa base, prévoir un créneau de maintenance, arrêter temporairement **uniquement n8n** depuis son Compose historique, archiver le volume et refaire le dump n8n avant de le redémarrer. Les rôles PostgreSQL et mots de passe doivent être conservés séparément pour une reprise sur un autre hôte.
4. Installer l’Engine depuis le nouveau checkout.

   ```bash
   cd /opt/meridian-engine
   ./scripts/install.sh --engine-only
   ./scripts/diagnostic.sh
   ```

   Entrer le mot de passe de `meridian_admin` **dans l'invite**. Le nouveau `.env` fournit les identifiants Engine, le jeton interne Web, le code d’installation et `MERIDIAN_MASTER_KEY`. Conserver cette clé avec les secrets de reprise. Elle protège les clés de fournisseurs et de n8n stockées dans PostgreSQL. Les noms historiques `meridian-db` et `meridian` sont les valeurs par défaut. Si l’administrateur local utilise un autre rôle, lancer le script avec `PGUSER` défini. L’application utilise le rôle dédié `meridian_engine` et le schéma `meridian`. Si un schéma ou un rôle de ce nom existe déjà pour une autre application, interrompre la migration avant exécution et comparer les objets. La migration applique ses changements dans une transaction et sérialise les exécutions.
5. Afficher le code local avec `./scripts/setup-code.sh`, créer le compte administrateur dans Meridian Web puis suivre la [recette](VALIDATION.md). Pour une version ultérieure, lancer `./scripts/update.sh` depuis `/opt/meridian-engine` après relecture de la version et sauvegarde. Ce checkout suit l’historique GitHub. Le checkout historique reste utilisable pour les services de base.

## Retour arrière

Désactiver les workflows Meridian, puis lancer `./scripts/stop.sh` dans le checkout Engine. Le schéma Meridian reste disponible pour diagnostic et pour la prochaine tentative. Pour une correction SQL, préparer une migration dédiée à partir d’une sauvegarde vérifiée.

## Restaurer et vérifier un dump

Sur une **instance de recette isolée** utilisant la même version PostgreSQL :

```bash
./scripts/restore.sh /chemin/prive/meridian.dump meridian_restore_check
```

Le script crée une nouvelle base et échoue si le nom existe. Il restaure les données sans modifier les ACL et propriétaires globaux de l’instance de recette. Une erreur laisse une base de recette vide à inspecter. Contrôler ensuite les tables et les comptages attendus avec `psql`. En reprise réelle, rétablir les rôles, permissions, volume n8n et sa clé de chiffrement avant le démarrage des services.

Pour une migration vers une autre machine, utiliser l’[archive Web Meridian](BACKUP.md) et la [restauration d’amorçage](RESTORE.md). Reprendre en parallèle l’état n8n via ses sauvegardes opérateur avant de réactiver les intégrations.

## M24–M25

Les migrations 006 et 007 créent un profil **Meridian**, rattachent les portefeuilles existants et affectent les alias Trade Republic historiques à ce profil. Elles ne recréent ni les opérations ni leurs identifiants. Sauvegardez avant migration avec le script opérateur. Les archives Web de schémas 4 et 5 sont acceptées sur une destination neuve mise à jour et les portefeuilles restaurés reçoivent le profil par défaut.

## M26 à M33

La migration 008 ajoute le registre partagé des observations et l’historique des signaux par profil. Elle conserve les positions, cotations, configurations et imports existants. L’archive Web complète passe au schéma 8 et accepte toujours les schémas 4, 5 et 7. Les exports sélectifs de profil et de portefeuille gardent leur périmètre financier existant. Les dumps PostgreSQL incluent le nouveau registre et sont conseillés lorsque l’archive Web dépasse sa limite de 8 Mio.
