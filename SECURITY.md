# Sécurité

M00 utilise exclusivement des cas synthétiques. Conserver les bases, exports, fichiers de service Google, secrets et sauvegardes hors du dépôt. Les futurs imports doivent éliminer les références bancaires privées avant journalisation. Les données de profil exigent un contrôle d’accès côté serveur. Exiger une authentification même derrière Tailscale Serve et exclure Funnel. Signaler les vulnérabilités au mainteneur en privé avec une reproduction anonymisée.

## Recette Lite

Le conteneur s’exécute sous UID 10001 avec système de fichiers applicatif en lecture seule. La session signée expire après une heure d’inactivité. Les POST exigent un jeton CSRF. Les données du navigateur, les accès système, le volume SQLite et le terminal affichant le code initial restent à protéger. Préserver la phrase de sauvegarde hors du serveur. L’intégration Sheets demande une clé privée à chaque envoi, à utiliser exclusivement via localhost ou HTTPS avec un compte dédié à ce classeur. Conserver le JSON en dehors du dépôt. Les tests de recette utilisent exclusivement des données synthétiques.

### Comptes de connexion
Tous les comptes sont administrateurs de confiance ; aucune isolation entre patrimoines. Les mots de passe sont dérivés avec PBKDF2-HMAC-SHA256 (600 000 itérations, sel aléatoire). Les sessions signées sont vérifiées en base à chaque accès protégé via identifiant et révision aléatoire ; désactivation, suppression, renommage et réinitialisation invalident les anciennes sessions. Les mutations web exigent CSRF et mot de passe actuel ; les mutations CLI exigent sudo. Le dernier compte actif est protégé dans une transaction SQLite BEGIN IMMEDIATE. La migration retire les anciens champs d’authentification de config ; les anciennes sauvegardes peuvent les conserver.
