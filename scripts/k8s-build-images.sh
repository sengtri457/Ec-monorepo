#!/usr/bin/env bash
# ==============================================================================
# Builds all container images for the University E-Commerce Kubernetes deployment.
# ==============================================================================

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
K8S_API_URL="${NEXT_PUBLIC_API_URL:-http://localhost:30080/api/v1}"
K8S_STORE_URL="${NEXT_PUBLIC_STORE_URL:-http://localhost:30000}"
K8S_SITE_URL="${NEXT_PUBLIC_SITE_URL:-${K8S_STORE_URL}}"
ALLOW_DEMO_PAYMENT="${NEXT_PUBLIC_ALLOW_DEMO_PAYMENT:-true}"
BAKONG_ID="${BAKONG_ACCOUNT_ID:-clothes@abaa}"
BAKONG_MERCHANT="${BAKONG_MERCHANT_NAME:-Clothes Apparel Co}"
GOOGLE_CLIENT_ID_ARG="${NEXT_PUBLIC_GOOGLE_CLIENT_ID:-${GOOGLE_CLIENT_ID:-}}"

echo "=========================================================="
echo " Building Kubernetes Container Images (Local Dev)"
echo "=========================================================="

backend_services=(
  "ec-user-service:latest:backend/services/user-service:backend/services/user-service/Dockerfile"
  "ec-product-service:latest:backend/services/product-service:backend/services/product-service/Dockerfile"
  "ec-order-service:latest:backend/services/order-service:backend/services/order-service/Dockerfile"
  "ec-payment-service:latest:backend/services/payment-service:backend/services/payment-service/Dockerfile"
  "ec-notification-service:latest:backend/services/notification-service:backend/services/notification-service/Dockerfile"
)

for entry in "${backend_services[@]}"; do
  IFS=":" read -r name context dockerfile <<< "$entry"
  echo ""
  echo ">>> Building ${name}..."
  docker build -t "${name}" -f "${ROOT_DIR}/${dockerfile}" "${ROOT_DIR}/${context}"
  echo "✓ ${name} built successfully."
done

echo ""
echo ">>> Building ec-web:latest..."
docker build -t "ec-web:latest" \
  -f "${ROOT_DIR}/apps/web/Dockerfile" \
  --build-arg "NEXT_PUBLIC_API_URL=${K8S_API_URL}" \
  --build-arg "NEXT_PUBLIC_STORE_URL=${K8S_STORE_URL}" \
  --build-arg "NEXT_PUBLIC_SITE_URL=${K8S_SITE_URL}" \
  --build-arg "NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=${ALLOW_DEMO_PAYMENT}" \
  --build-arg "NEXT_PUBLIC_GOOGLE_CLIENT_ID=${GOOGLE_CLIENT_ID_ARG}" \
  --build-arg "BAKONG_ACCOUNT_ID=${BAKONG_ID}" \
  --build-arg "BAKONG_MERCHANT_NAME=${BAKONG_MERCHANT}" \
  "${ROOT_DIR}"
echo "✓ ec-web:latest built successfully."

echo ""
echo ">>> Building ec-admin:latest..."
docker build -t "ec-admin:latest" \
  -f "${ROOT_DIR}/apps/admin/Dockerfile" \
  --build-arg "NEXT_PUBLIC_API_URL=${K8S_API_URL}" \
  --build-arg "NEXT_PUBLIC_STORE_URL=${K8S_STORE_URL}" \
  "${ROOT_DIR}"
echo "✓ ec-admin:latest built successfully."

echo ""
echo "=========================================================="
echo " All 7 images built successfully!"
echo "=========================================================="
