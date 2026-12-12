# Smart Automation

Importer `workflows/intelligence.json` dans n8n et associer un identifiant Header Auth interne avec l’en-tête `Authorization` et la valeur `Bearer <ENGINE_API_TOKEN>`. Activer ensuite le workflow. L’API traite au plus huit instruments d’un profil par passage, avec rotation par profil, priorité initiale aux positions détenues et verrou PostgreSQL anti-concurrence. L’écran Alertes distingue les changements depuis le dernier marquage comme consulté. Le premier calcul d’un instrument crée son état de référence.

La collecte BCE utilise un budget quotidien. Les quotas, caches et calendriers des autres fournisseurs restent distincts. La planification adaptative selon calendrier boursier, les relances avec backoff et les notifications e-mail, webhooks ou ntfy restent à développer.
