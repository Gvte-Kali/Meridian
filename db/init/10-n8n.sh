#!/usr/bin/bash
set -euo pipefail
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 <<'SQL'
\getenv n8n_password N8N_DB_PASSWORD
CREATE ROLE meridian_n8n LOGIN PASSWORD :'n8n_password';
CREATE DATABASE meridian_n8n OWNER meridian_n8n;
REVOKE CONNECT ON DATABASE meridian_n8n FROM PUBLIC;
SELECT format('REVOKE CONNECT ON DATABASE %I FROM PUBLIC', current_database()) \gexec
SQL
