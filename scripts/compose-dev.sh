#!/usr/bin/env bash
# ==============================================================================
# Manages local Docker Compose development environment for the E-Commerce platform.
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$SCRIPT_DIR/../infrastructure/docker/docker-compose.yml"
ENV_FILE="$SCRIPT_DIR/../infrastructure/docker/.env"

if [ ! -f "$ENV_FILE" ]; then
    EXAMPLE_ENV="$SCRIPT_DIR/../infrastructure/docker/.env.example"
    if [ -f "$EXAMPLE_ENV" ]; then
        echo "Creating .env from .env.example..."
        cp "$EXAMPLE_ENV" "$ENV_FILE"
    fi
fi

COMMAND="${1:-up}"
shift || true

PROFILE_ARGS=()
SERVICE=""

for arg in "$@"; do
    if [ "$arg" == "--all" ] || [ "$arg" == "-All" ]; then
        PROFILE_ARGS=("--profile" "all")
    else
        SERVICE="$arg"
    fi
done

case "$COMMAND" in
    up)
        echo ">>> Starting Docker Compose services..."
        if [ ${#PROFILE_ARGS[@]} -gt 0 ]; then
            echo ">>> Running with '--profile all' (PostgreSQL, 5 Microservices, Gateway, Web, Admin)..."
        else
            echo ">>> Running backend profile (PostgreSQL, 5 Microservices, Gateway)."
            echo ">>> Run frontends locally with 'pnpm dev:web' and 'pnpm dev:admin'."
        fi
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "${PROFILE_ARGS[@]}" up -d
        sleep 3
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" ps
        ;;
    down)
        echo ">>> Stopping and removing Docker Compose services..."
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" --profile all down
        ;;
    restart)
        echo ">>> Restarting Docker Compose services..."
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "${PROFILE_ARGS[@]}" restart $SERVICE
        ;;
    logs)
        if [ -n "$SERVICE" ]; then
            docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" logs -f "$SERVICE"
        else
            docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" logs -f --tail=100
        fi
        ;;
    ps)
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" --profile all ps
        ;;
    build)
        echo ">>> Building Docker Compose container images..."
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "${PROFILE_ARGS[@]}" build $SERVICE
        ;;
    *)
        echo "Usage: $0 {up|down|restart|logs|ps|build} [--all] [service_name]"
        exit 1
        ;;
esac
