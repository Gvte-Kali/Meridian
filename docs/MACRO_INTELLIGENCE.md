# Macro Intelligence

Dans Sources et événements, choisir Macroéconomie puis Actualiser le taux BCE. Meridian récupère la dernière observation du taux de la facilité de dépôt via la série publique ECB FM/B.U2.EUR.4F.KR.DFR.LEV. Une tentative par jour UTC pour toute l’installation, avec délai de dix secondes, limite de taille et protection contre la décompression excessive. PostgreSQL conserve la période et la date de récupération.

Le tableau accepte aussi des observations macro sourcées saisies manuellement. Les autres séries, le suivi des calendriers de publication et la modélisation des expositions restent à développer. [Sources](DATA_SOURCES.md)
