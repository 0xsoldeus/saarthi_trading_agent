#!/bin/sh
set -eu
export RESEARCH_PASSWORD="$(cat /run/secrets/db_password)"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv pass RESEARCH_PASSWORD
CREATE ROLE research LOGIN PASSWORD :'pass' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE SCHEMA research AUTHORIZATION research;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
