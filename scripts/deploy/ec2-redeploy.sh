#!/bin/bash
set -euo pipefail

# Runs on the EC2 box via SSM Run Command (AWS-RunShellScript), triggered by
# .github/workflows/deploy.yml after a merge to main. Pulls the image CI just
# pushed to ECR, then blue/green-swaps the app container so a bad image never
# takes down the last-known-good one. Secrets are read by the app from AWS
# Secrets Manager through the EC2 instance role and passed to the container as env vars.
#
# Adapted from the Pulse client redeploy script (.sources/project-sources/production/ec2-docker).
# Account, region and ECR repo are the real Pulse values; the repo pulse-chat-app must exist in ECR.

REGION="eu-central-1"
ACCOUNT_ID="110015905368"
ECR="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com"
REPO="pulse-chat-app"
APP_NAME="pulse-chat"
APP_PORT=8080
CANDIDATE_PORT=8081
HEALTH_PATH="/health"
IMAGE_TAG="${1:?image tag required}"
NETWORK="pulse_internal"

secret() {
    aws secretsmanager get-secret-value --region "$REGION" --secret-id "pulse/app/$1" --query SecretString --output text
}

health_check() {
    local port="$1"
    for i in $(seq 1 15); do
        if curl -sf --max-time 5 "http://localhost:$port$HEALTH_PATH" > /dev/null; then
            return 0
        fi
        sleep 2
    done
    return 1
}

# Required secrets: a missing one aborts the deploy (set -e) before any container is touched.
# These Secrets Manager names are proposals: create them before the first deploy.
CHAT_INTERNAL_API_KEY=$(secret CHAT_INTERNAL_API_KEY)
CHAT_DATABASE_URL=$(secret CHAT_DATABASE_URL)
OPENAI_API_KEY=$(secret OPENAI_API_KEY)
REDIS_PASSWORD=$(secret REDIS_PASSWORD)

RUN_ARGS=(
    -e ENVIRONMENT=production
    -e LLM_PROVIDER=openai
    -e CHAT_INTERNAL_API_KEY="$CHAT_INTERNAL_API_KEY"
    -e DATABASE_URL="$CHAT_DATABASE_URL"
    -e OPENAI_API_KEY="$OPENAI_API_KEY"
    -e REDIS_URL="redis://redis:6379"
    -e REDIS_PASSWORD="$REDIS_PASSWORD"
)

aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$ECR"

docker pull "$ECR/$REPO:$IMAGE_TAG"

echo "Starting candidate container on a staging port..."
docker rm -f "$APP_NAME-candidate" 2>/dev/null || true
docker run -d --name "$APP_NAME-candidate" -p "127.0.0.1:$CANDIDATE_PORT:$APP_PORT" \
    "$ECR/$REPO:$IMAGE_TAG"

if ! health_check "$CANDIDATE_PORT"; then
    echo "Candidate container failed health check - leaving the current production container untouched." >&2
    docker logs --tail 100 "$APP_NAME-candidate" >&2 || true
    docker rm -f "$APP_NAME-candidate" 2>/dev/null || true
    exit 1
fi

echo "Candidate healthy. Swapping into production..."
docker rm -f "$APP_NAME-candidate"

# Idempotent swap: clear any stale leftover from an interrupted previous run
# before renaming, so a wedged "<app>-prev" can never block this deploy.
docker rm -f "$APP_NAME-prev" 2>/dev/null || true
if docker inspect "$APP_NAME" > /dev/null 2>&1; then
    docker rename "$APP_NAME" "$APP_NAME-prev"
    docker stop "$APP_NAME-prev" > /dev/null 2>&1 || true
fi

docker run -d --name "$APP_NAME" --restart=always -p "$APP_PORT:$APP_PORT" \
    "$ECR/$REPO:$IMAGE_TAG"

if health_check "$APP_PORT"; then
    echo "Deploy succeeded, container healthy."
    docker rm -f "$APP_NAME-prev" 2>/dev/null || true
    docker image prune -af --filter "until=24h" > /dev/null 2>&1 || true
    exit 0
fi

echo "New production container failed its health check - rolling back to the previous image." >&2
docker logs --tail 100 "$APP_NAME" >&2 || true
docker rm -f "$APP_NAME" 2>/dev/null || true
if docker rename "$APP_NAME-prev" "$APP_NAME" 2>/dev/null; then
    docker start "$APP_NAME" > /dev/null 2>&1 || true
    echo "Rolled back to previous container." >&2
else
    echo "No previous container to roll back to - production is down. Check EC2 manually." >&2
fi
exit 1
