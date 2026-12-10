# Sécurité opérationnelle

- La Web conserve les secrets internes côté serveur, utilise des sessions opaques stockées sous forme de condensats, des cookies HttpOnly/SameSite, des jetons CSRF, une politique CSP et une limite des tentatives de connexion. Activer les cookies sécurisés derrière HTTPS.
- La base et le moteur ne publient aucun port. Le jeton Web interne est distinct du jeton des workflows. Les conteneurs applicatifs ne montent pas le socket Docker.
- La clé maîtresse locale du `.env` doit être sauvegardée avec les dumps SQL. Les secrets externes sont chiffrés en base avec Fernet. L’archive Web porte leur contenu uniquement sous AES-GCM et le rechiffre avec la clé de la destination à la restauration.
- Les CSV Trade Republic sont traités sans identifiant de courtage. Les descriptions et coordonnées inutiles sont exclues avant persistance. Le flux automatique n’exporte que des agrégats de couverture.
- Protéger les archives et le mot de passe sur des supports distincts. Limiter l’accès réseau au LAN privé autorisé, à un tunnel SSH ou à Tailscale Serve.
