#!/bin/bash
set -euo pipefail

# Runs ON the app box through SSM (started by create-chat-aws-resources.ps1). Creates the chat
# service's own database and login role on the shared RDS instance. Idempotent: running it again
# only resets the role's password to the value in the CHAT_DATABASE_URL secret.
#
# Nothing sensitive is passed on the command line: the master credentials and the chat URL are read
# from Secrets Manager by the instance role, and the SQL (which holds the new password) goes to psql
# on stdin.

REGION="eu-central-1"
DB_HOST="pulse-db.cpwwgeuy62ph.eu-central-1.rds.amazonaws.com"
DB_NAME="pulse_chat"
DB_ROLE="pulse_chat_app"

read_secret() {
    aws secretsmanager get-secret-value --region "$REGION" --secret-id "$1" --query SecretString --output text
}

MASTER=$(read_secret pulse/rds/master-credentials)
MASTER_USER=$(echo "$MASTER" | jq -r .username)
MASTER_PASS=$(echo "$MASTER" | jq -r .password)
CHAT_URL=$(read_secret pulse/app/CHAT_DATABASE_URL)
# The password is hex (URL safe), so no decoding is needed.
ROLE_PASS=$(echo "$CHAT_URL" | sed -E 's#^postgresql://[^:]+:([^@]+)@.*#\1#')
if [ -z "$ROLE_PASS" ] || [ "$ROLE_PASS" = "$CHAT_URL" ]; then
    echo "Could not read the role password from the CHAT_DATABASE_URL secret." >&2
    exit 1
fi

run_sql() {
    docker run --rm -i \
        -e PGPASSWORD="$MASTER_PASS" -e PGSSLMODE=require \
        postgres:16-alpine \
        psql -v ON_ERROR_STOP=1 -h "$DB_HOST" -U "$MASTER_USER" -d postgres
}

run_sql <<SQL
DO \$\$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '$DB_ROLE') THEN
        CREATE ROLE $DB_ROLE LOGIN PASSWORD '$ROLE_PASS';
    ELSE
        ALTER ROLE $DB_ROLE LOGIN PASSWORD '$ROLE_PASS';
    END IF;
END
\$\$;
GRANT $DB_ROLE TO "$MASTER_USER";
SELECT 'CREATE DATABASE $DB_NAME OWNER $DB_ROLE'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$DB_NAME')
\gexec
REVOKE ALL ON DATABASE $DB_NAME FROM PUBLIC;
SQL

echo "Database $DB_NAME and role $DB_ROLE are ready on $DB_HOST."
