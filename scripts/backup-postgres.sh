#!/usr/bin/env bash
# ==============================================================================
# Backs up all PostgreSQL databases from Docker Compose or Kubernetes to backups/.
# Usage: ./scripts/backup-postgres.sh [--target compose|k8s]
# ==============================================================================

set -euo pipefail

TARGET="compose"
NAMESPACE="ecommerce-microservices"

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
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${ROOT_DIR}/backups"
mkdir -p "$BACKUP_DIR"

STAMP="$(date +%Y%m%d-%H%M%S)"
OUT_FILE="${BACKUP_DIR}/clothes-ec-${TARGET}-${STAMP}.sql.gz"
COMPOSE_FILE="${ROOT_DIR}/infrastructure/docker/docker-compose.yml"

if [[ "$TARGET" == "compose" ]]; then
  docker compose -f "$COMPOSE_FILE" exec -T postgres pg_dumpall -U postgres --clean --if-exists | gzip > "$OUT_FILE"
elif [[ "$TARGET" == "k8s" ]]; then
  kubectl exec -n "$NAMESPACE" deploy/postgres -- pg_dumpall -U postgres --clean --if-exists | gzip > "$OUT_FILE"
else
  echo "Invalid target: $TARGET (use compose or k8s)" >&2
  exit 1
fi

echo "Backup written successfully: ${OUT_FILE}"
