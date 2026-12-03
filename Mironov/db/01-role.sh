#!/bin/sh
set -eu
psql --set ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password OMIS_APP_PASSWORD
CREATE ROLE omis_app LOGIN PASSWORD :'app_password';
SQL
