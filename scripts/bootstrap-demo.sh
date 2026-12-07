#!/usr/bin/env bash
# ==============================================================================
# Bootstraps demo accounts, catalog products, shipping methods, and courier fleet.
# Usage: ./scripts/bootstrap-demo.sh [--target compose|k8s]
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
COMPOSE_FILE="${ROOT_DIR}/infrastructure/docker/docker-compose.yml"

echo "=========================================================="
echo " Bootstrapping Clothes EC Demo Environment (${TARGET})"
echo "=========================================================="

if [[ "$TARGET" == "compose" ]]; then
  GATEWAY_BASE="http://localhost"
  docker compose -f "$COMPOSE_FILE" exec -T user-service python manage.py seed_users
  docker compose -f "$COMPOSE_FILE" exec -T product-service python manage.py seed_products
  docker compose -f "$COMPOSE_FILE" exec -T order-service python manage.py seed_shipping
  docker compose -f "$COMPOSE_FILE" exec -T order-service python manage.py seed_couriers
elif [[ "$TARGET" == "k8s" ]]; then
  GATEWAY_BASE="http://localhost:30080"
  kubectl exec -n "$NAMESPACE" deploy/user-service -- python manage.py seed_users
  kubectl exec -n "$NAMESPACE" deploy/product-service -- python manage.py seed_products
  kubectl exec -n "$NAMESPACE" deploy/order-service -- python manage.py seed_shipping
  kubectl exec -n "$NAMESPACE" deploy/order-service -- python manage.py seed_couriers
else
  echo "Invalid target: $TARGET (use compose or k8s)" >&2
  exit 1
fi

curl -fsS "${GATEWAY_BASE}/api/v1/health" > /dev/null
PRODUCT_JSON="$(curl -fsS "${GATEWAY_BASE}/api/v1/catalog/products/")"
python -c "import json, sys; d = json.loads(sys.argv[1]); c = d.get('count') or len(d.get('results', [])); assert c > 0, f'Expected >0 products, got {c}'; print(f'Demo bootstrap complete ({c} catalog items verified).')" "$PRODUCT_JSON"
