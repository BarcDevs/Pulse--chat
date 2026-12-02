#!/bin/bash
set -euo pipefail

# Runs on the EC2 box via SSM Run Command (AWS-RunShellScript), triggered by
# .github/workflows/deploy.yml. Pulls the images CI pushed to ECR, applies the pending database
# migrations behind a destructive-SQL gate and an RDS snapshot, then swaps the chat container so a
# bad image never takes down the last-known-good one. Modelled on pulse--server's ec2-redeploy.sh.
#
# Secrets come from Secrets Manager through the EC2 instance role and are passed to the container as
# env vars. The container has no AWS credentials: the metadata service is blocked for every
# container but the server (pulse-network-rules.sh).
#
# Network: the container starts on pulse_edge (outbound internet for the LLM APIs), then joins
# pulse_internal with the alias `chat` (Redis, and the Node server reaches it at http://chat:8080).
# Nothing is published on a host port.

REGION="eu-central-1"
ACCOUNT_ID="110015905368"
ECR="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com"
REPO="pulse-chat-app"
APP_NAME="pulse-chat"
APP_PORT=8080
NETWORK_ALIAS="chat"
DB_INSTANCE_ID="pulse-db"
IMAGE_TAG="${1:?image tag required}"
# API version of the chat routes (/api/<version>/chat). Set here, the way the server's deploy script
# sets SERVER_API_VERSION, and overridable from the environment. It is the chat's own version,
# separate from the server's: never derive one from the other.
API_VERSION="${CHAT_API_VERSION:-v1}"

secret() {
    aws secretsmanager get-secret-value --region "$REGION" --secret-id "pulse/app/$1" --query SecretString --output text
}

# Exit 0 if the migration SQL on stdin can lose data or break the previous container (the only
# rollback target: the schema is never rolled back). Same rules as pulse--server's gate:
#   - every DROP except DROP INDEX / DROP NOT NULL / DROP DEFAULT / DROP IDENTITY
#   - RENAME COLUMN/TABLE/VALUE/TO
#   - ALTER COLUMN ... TYPE, ALTER COLUMN ... SET NOT NULL
#   - ADD COLUMN ... NOT NULL with no DEFAULT
#   - TRUNCATE, DELETE FROM, UPDATE ... SET
# `--` comments are stripped first.
is_destructive_sql() {
    # No `echo | grep -q` pipelines: with `set -o pipefail`, grep -q exits at its first match, the
    # writer can die of SIGPIPE (141), and the whole test then reads as "no match". That race let a
    # destructive statement pass depending on timing. Here-strings feed grep without a pipe.
    local sql drops adds
    sql=$(sed 's/--.*$//' | tr '\n\r' '  ')
    if grep -qiE 'RENAME +(COLUMN|TABLE|VALUE|TO)|ALTER +COLUMN[^;]*(SET +DATA +)?TYPE|ALTER +COLUMN[^;]*SET +NOT +NULL|TRUNCATE|DELETE +FROM|UPDATE +("?[A-Za-z0-9_.]+"?) +SET' <<<"$sql"; then
        return 0
    fi
    drops=$(grep -oiE '(^|[^A-Za-z0-9_"])DROP +[^ ;]+( +[^ ;]+)?' <<<"$sql" | sed -E 's/^[^Dd]*//' || true)
    if [ -n "$drops" ] && grep -qivE '^DROP +(INDEX|NOT +NULL|DEFAULT|IDENTITY)' <<<"$drops"; then
        return 0
    fi
    adds=$(grep -oiE 'ADD +COLUMN[^;]*' <<<"$sql" | grep -iE 'NOT +NULL' || true)
    [ -n "$adds" ] && grep -qiv 'DEFAULT' <<<"$adds"
}

# Alembic's own bookkeeping statements are not schema changes (the UPDATE would trip the gate).
without_alembic_bookkeeping() {
    grep -v 'alembic_version' || true
}

# Name of the pre-migration RDS snapshot: "pre-migrate-chat-<tag>-<timestamp>" (letters, digits
# and hyphens only).
snapshot_name_for_tag() {
    local tag ts
    tag=$(printf '%s' "$1" | tr -c 'A-Za-z0-9-' '-')
    ts="${2:-$(date +%Y%m%d%H%M%S)}"
    printf 'pre-migrate-chat-%s-%s' "$tag" "$ts"
}

# Image references of ONE repository to remove: reads "repo:tag" lines on stdin, newest first (the
# order `docker images` prints), skips the newest KEEP and any untagged line, and never lists an
# image of another repository. The box is shared with the server and the client, so a blanket
# `docker image prune -a` must never run here. A release pushes two tags (runner and migrate), so
# KEEP=4 keeps the last two releases.
select_images_to_prune() {
    local repo="$1" keep="$2"
    grep -F "$repo:" | grep -v '<none>' | tail -n "+$((keep + 1))" || true
}

prune_old_images() {
    docker images --format '{{.Repository}}:{{.Tag}}' "$1"         | select_images_to_prune "$1" "$2"         | xargs -r docker rmi > /dev/null 2>&1 || true
}

# One deploy at a time on the box: shares the lock with the server and client deploys, so two
# candidates never run together and one deploy never prunes the other's rollback image.
DEPLOY_LOCK_FILE="${DEPLOY_LOCK_FILE:-/var/lock/pulse-deploy.lock}"
acquire_deploy_lock() {
    exec 9>"$DEPLOY_LOCK_FILE"
    if ! flock -w "${DEPLOY_LOCK_WAIT_SECONDS:-600}" 9; then
        echo "Another deploy holds $DEPLOY_LOCK_FILE - giving up." >&2
        return 1
    fi
}

# Creates the two app networks when missing. Keep in sync with boot-stack.sh and the other
# ec2-redeploy.sh scripts.
ensure_networks() {
    docker network inspect pulse_edge > /dev/null 2>&1 \
        || docker network create --subnet 172.30.0.0/24 --ip-range 172.30.0.128/25 pulse_edge > /dev/null
    docker network inspect pulse_internal > /dev/null 2>&1 \
        || docker network create --internal --subnet 172.30.1.0/24 pulse_internal > /dev/null
}

# Last good image tag, kept in Parameter Store so a replaced box can boot the version that last
# passed its health check (the same /pulse/last-good/<service> convention as the server and client).
write_last_good() {
    aws ssm put-parameter --region "$REGION" --name "/pulse/last-good/chat"         --value "$1" --type String --overwrite > /dev/null
}

is_running() {
    [ "$(docker inspect -f '{{.State.Running}}' "$1" 2>/dev/null)" = "true" ]
}

# Health check from inside the container (curl is in the image). /health queries the database, so
# a broken connection string fails the gate.
container_health_check() {
    local name="$1"
    for i in $(seq 1 30); do
        if docker exec "$name" curl -sf --max-time 5 "http://127.0.0.1:$APP_PORT/health" > /dev/null; then
            return 0
        fi
        sleep 2
    done
    return 1
}

# Starts the container on pulse_edge, then joins it to pulse_internal (a container can only start
# on one network). Extra arguments for `docker network connect` (the alias) come after the name.
# Needs RUN_ARGS.
run_app_container() {
    local name="$1"
    shift
    docker run -d --name "$name" --network pulse_edge "${RUN_ARGS[@]}" \
        "$ECR/$REPO:runner-$IMAGE_TAG" > /dev/null || return 1
    docker network connect "$@" pulse_internal "$name" || return 1
}

if [ -n "${REDEPLOY_SOURCE_ONLY:-}" ]; then
    return 0
fi

acquire_deploy_lock
ensure_networks

aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$ECR"
docker pull "$ECR/$REPO:runner-$IMAGE_TAG"
docker pull "$ECR/$REPO:migrate-$IMAGE_TAG"

# Required secrets: a missing one aborts the deploy (set -e) before any container is touched.
CHAT_INTERNAL_API_KEY=$(secret CHAT_INTERNAL_API_KEY)
CHAT_DATABASE_URL=$(secret CHAT_DATABASE_URL)
OPENAI_API_KEY=$(secret OPENAI_API_KEY)
# The fallback model's key: the regular Google key the server already uses, never the free one.
GOOGLE_API_KEY=$(secret GOOGLE_AI_API_KEY)
REDIS_PASSWORD=$(secret REDIS_PASSWORD)

RUN_ARGS=(
    --cap-drop ALL
    --security-opt no-new-privileges:true
    --pids-limit 256
    --memory 384m
    -e ENVIRONMENT=production
    -e LLM_PROVIDER=openai
    -e CHAT_INTERNAL_API_KEY="$CHAT_INTERNAL_API_KEY"
    -e CHAT_API_VERSION="$API_VERSION"
    -e DATABASE_URL="$CHAT_DATABASE_URL"
    -e OPENAI_API_KEY="$OPENAI_API_KEY"
    -e LLM_FALLBACK_PROVIDER=google
    -e GOOGLE_API_KEY="$GOOGLE_API_KEY"
    -e REDIS_URL="redis://redis:6379"
    -e REDIS_PASSWORD="$REDIS_PASSWORD"
)
# The migrate image loads the app settings, which also need these values; the database is the
# only thing it talks to.
MIGRATE_ARGS=(
    -e DATABASE_URL="$CHAT_DATABASE_URL"
    -e CHAT_INTERNAL_API_KEY="$CHAT_INTERNAL_API_KEY"
    -e CHAT_API_VERSION="$API_VERSION"
    -e REDIS_URL="redis://unused:6379"
)
MIGRATE_IMAGE="$ECR/$REPO:migrate-$IMAGE_TAG"

# Pending migrations: the database revision against the newest revision in the image.
CURRENT=$(docker run --rm "${MIGRATE_ARGS[@]}" "$MIGRATE_IMAGE" alembic current 2>/dev/null | grep -oE '^[0-9A-Za-z_]+' | head -n 1 || true)
NEWEST=$(docker run --rm "${MIGRATE_ARGS[@]}" "$MIGRATE_IMAGE" alembic heads 2>/dev/null | grep -oE '^[0-9A-Za-z_]+' | head -n 1 || true)
if [ -z "$NEWEST" ]; then
    echo "Could not read the newest migration from the image - refusing to deploy." >&2
    exit 1
fi

if [ "$CURRENT" != "$NEWEST" ]; then
    echo "Pending migrations: ${CURRENT:-none applied} -> $NEWEST"
    SQL=$(docker run --rm "${MIGRATE_ARGS[@]}" "$MIGRATE_IMAGE" alembic upgrade "${CURRENT:-base}:head" --sql 2>/dev/null | without_alembic_bookkeeping)
    if echo "$SQL" | is_destructive_sql; then
        echo "Destructive migration detected - refusing automated deploy. Apply it manually under a maintenance window." >&2
        exit 1
    fi

    # Automatic backup before any migration runs: never migrate without it. The instance role
    # needs rds:CreateDBSnapshot and rds:DescribeDBSnapshots (it has them for the server deploy).
    SNAPSHOT_ID=$(snapshot_name_for_tag "$IMAGE_TAG")
    echo "Creating RDS snapshot $SNAPSHOT_ID before migrating..."
    if ! aws rds create-db-snapshot --region "$REGION" --db-instance-identifier "$DB_INSTANCE_ID" --db-snapshot-identifier "$SNAPSHOT_ID" \
        || ! timeout 900 aws rds wait db-snapshot-available --region "$REGION" --db-snapshot-identifier "$SNAPSHOT_ID"; then
        echo "RDS snapshot $SNAPSHOT_ID failed or timed out - refusing to migrate without a backup." >&2
        exit 1
    fi

    echo "Running migrations..."
    docker run --rm "${MIGRATE_ARGS[@]}" "$MIGRATE_IMAGE" alembic upgrade head
else
    echo "No pending migrations ($NEWEST)."
fi

echo "Starting candidate container..."
docker rm -f "$APP_NAME-candidate" 2>/dev/null || true
if ! run_app_container "$APP_NAME-candidate"; then
    docker logs --tail 100 "$APP_NAME-candidate" >&2 || true
    docker rm -f "$APP_NAME-candidate" > /dev/null 2>&1 || true
    exit 1
fi

if ! container_health_check "$APP_NAME-candidate"; then
    echo "Candidate container failed health check - leaving the current production container untouched." >&2
    docker logs --tail 100 "$APP_NAME-candidate" >&2 || true
    docker rm -f "$APP_NAME-candidate" 2>/dev/null || true
    exit 1
fi

echo "Candidate healthy. Swapping into production..."
docker rm -f "$APP_NAME-candidate" > /dev/null

# Idempotent swap: clear any stale leftover from an interrupted previous run first.
docker rm -f "$APP_NAME-prev" 2>/dev/null || true
if docker inspect "$APP_NAME" > /dev/null 2>&1; then
    docker rename "$APP_NAME" "$APP_NAME-prev"
    docker update --restart=no "$APP_NAME-prev" > /dev/null 2>&1 || true
    docker stop -t 30 "$APP_NAME-prev" > /dev/null 2>&1 || true
fi

run_app_container "$APP_NAME" --alias "$NETWORK_ALIAS" || true
docker update --restart=unless-stopped "$APP_NAME" > /dev/null 2>&1 || true

if is_running "$APP_NAME" && container_health_check "$APP_NAME"; then
    echo "Deploy succeeded, container healthy."
    write_last_good "$IMAGE_TAG"
    docker rm -f "$APP_NAME-prev" 2>/dev/null || true
    prune_old_images "$ECR/$REPO" 4
    exit 0
fi

echo "New production container failed its health check - rolling back to the previous image." >&2
docker logs --tail 100 "$APP_NAME" >&2 || true
docker rm -f "$APP_NAME" 2>/dev/null || true
if docker rename "$APP_NAME-prev" "$APP_NAME" 2>/dev/null; then
    docker update --restart=unless-stopped "$APP_NAME" > /dev/null 2>&1 || true
    docker start "$APP_NAME" > /dev/null 2>&1 || true
    echo "Rolled back to previous container. NOTE: if migrations ran this deploy, the rolled-back code is now running against the new schema - check for expand/contract violations manually." >&2
else
    echo "No previous container to roll back to - chat is down. Check EC2 manually." >&2
fi
exit 1
