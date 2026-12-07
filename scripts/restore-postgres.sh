#!/usr/bin/env bash
# ==============================================================================
# Restores a gzipped PostgreSQL backup archive into Docker Compose or Kubernetes.
# Usage: ./scripts/restore-postgres.sh <backup.sql.gz> [--target compose|k8s] [--force]
# ==============================================================================

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <backup.sql.gz> [--target compose|k8s] [--force]" >&2
  exit 1
fi

BACKUP_FILE="$1"
shift
TARGET="compose"
NAMESPACE="ecommerce-microservices"
FORCE="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      TARGET="$2"
      shift 2
      ;;
    --namespace)
      NAMESPACE="$2"
      shift 2
      ;;
    --force)
      FORCE="true"
      shift
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ ! -f "$BACKUP_FILE" ]]; then
  echo "Backup file not found: $BACKUP_FILE" >&2
  exit 1
fi

if [[ "$FORCE" != "true" ]]; then
  read -r -p "This will overwrite Postgres databases in '${TARGET}'. Type RESTORE to continue: " confirm
  if [[ "$confirm" != "RESTORE" ]]; then
    echo "Restore aborted."
    exit 0
  fi
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="${ROOT_DIR}/infrastructure/docker/docker-compose.yml"

if [[ "$TARGET" == "compose" ]]; then
  gzip -dc "$BACKUP_FILE" | docker compose -f "$COMPOSE_FILE" exec -T postgres psql -U postgres
elif [[ "$TARGET" == "k8s" ]]; then
  gzip -dc "$BACKUP_FILE" | kubectl exec -i -n "$NAMESPACE" deploy/postgres -- psql -U postgres
else
  echo "Invalid target: $TARGET (use compose or k8s)" >&2
  exit 1
fi

echo "Postgres restore completed successfully from ${BACKUP_FILE}."
