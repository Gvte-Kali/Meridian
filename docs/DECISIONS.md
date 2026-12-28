# Décisions

## Cycle simple-wealth-ux

Travail direct sur main demandé après le cahier des charges. Conservation de FastAPI, SQLite, Jinja et des deux protocoles de confirmation. Ne pas deviner le compte bancaire à partir de la seule devise. Les valeurs d’évolution sont des observations, sans interpolation ni assimilation à un rendement. Tailscale est interrogé en lecture seule. La CLI utilise Python dans le conteneur existant pour traiter le JSON.

M0 — conserver FastAPI, Jinja2, SQLite, les scripts opérateur, les commandes utilisateurs et le simulateur statique. Le dépôt distant a évolué depuis la première version Lite. La branche de refonte part de la dernière révision distante. Les données existantes restent sous le modèle partagé entre administrateurs jusqu’à définition explicite des droits.

M1 — une surcharge Compose isole les volumes de recette, y compris les sauvegardes. Elle limite les journaux et donne 30 secondes au processus pour quitter. Aucun socket Docker dans le service.
M2 — verrou immédiat et copie SQLite par une seconde connexion avant migration pour préserver le journal WAL.
M3 — conserver les routes et les graphiques existants. Budget et cloche seront ajoutés avec M8 et M10 pour éviter les liens inactifs.

M4 — manual_account appartient au profil financier et manual_mark garde chaque relevé daté, quote-part et taux compris. Les livres de titres existants ne sont pas dupliqués. Par devise, le dernier solde multiplié par la part est arrondi au centième (Decimal ROUND_HALF_UP). Un découvert et une dette diminuent le net. Le taux est informatif. Pas de conversion implicite. La devise est un code de trois lettres sans vérification du référentiel ISO. Les devises à précision différente restent à qualifier.
M5 — Séparer le registre bancaire des lots de titres dont la reconstruction et les règles dépendent du format Trade Republic. Copie avant création de bank_batch sur les bases v3. Les confirmations passent dans la transaction immédiate existante.

M12 — Le référentiel ISIN existant reste commun. Les informations documentaires de cotation sont identifiées par ISIN, MIC et devise. Le fournisseur EUR utilisé pour les cours reste explicitement configuré dans quote_listing. Les autres places ne sont pas valorisées automatiquement. Les listes de suivi sont propres au profil. L’éligibilité PEA déclarée doit avoir une source et une date, sans validation externe automatique.

M13 — Les frais manuels sont saisis en coûts positifs, les frais des opérations CSV sont des flux signés. Le cumul de coûts soustrait donc les flux des coûts manuels. Les données originales restent visibles. Le rendement latent est le gain latent divisé par le coût restant, hors dividendes et sortie hypothétique. Les dividendes agrégés restent indisponibles lorsque leur rattachement au titre manque.
M18 — Aucun ordre ni ajustement des positions. Calcul ponctuel Decimal sur les cours du profil, coût fixe et fractionnement renseignés par l’utilisateur.
