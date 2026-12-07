<#
.SYNOPSIS
    Bootstraps demo accounts, catalog products, shipping methods, and courier fleet.
.DESCRIPTION
    Idempotently seeds user-service, product-service, and order-service in either
    Docker Compose or Kubernetes and verifies gateway health and catalog APIs.
#>

[CmdletBinding()]
param (
    [ValidateSet("compose", "k8s")]
    [string]$Target = "compose",
    [string]$Namespace = "ecommerce-microservices"
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path "$PSScriptRoot\.."

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Bootstrapping Clothes EC Demo Environment ($Target)" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

if ($Target -eq "compose") {
    $composeFile = "$root\infrastructure\docker\docker-compose.yml"
    $gatewayBase = "http://localhost"

    Write-Host ">>> Seeding user-service demo accounts..." -ForegroundColor Yellow
    docker compose -f $composeFile exec -T user-service python manage.py seed_users
    if ($LASTEXITCODE -ne 0) { exit 1 }

    Write-Host ">>> Seeding product-service catalog & inventory..." -ForegroundColor Yellow
    docker compose -f $composeFile exec -T product-service python manage.py seed_products
    if ($LASTEXITCODE -ne 0) { exit 1 }

    Write-Host ">>> Seeding order-service shipping methods & courier fleet..." -ForegroundColor Yellow
    docker compose -f $composeFile exec -T order-service python manage.py seed_shipping
    if ($LASTEXITCODE -ne 0) { exit 1 }
    docker compose -f $composeFile exec -T order-service python manage.py seed_couriers
    if ($LASTEXITCODE -ne 0) { exit 1 }
} else {
    $gatewayBase = "http://localhost:30080"

    Write-Host ">>> Seeding user-service demo accounts (K8s)..." -ForegroundColor Yellow
    kubectl exec -n $Namespace deploy/user-service -- python manage.py seed_users
    if ($LASTEXITCODE -ne 0) { exit 1 }

    Write-Host ">>> Seeding product-service catalog & inventory (K8s)..." -ForegroundColor Yellow
    kubectl exec -n $Namespace deploy/product-service -- python manage.py seed_products
    if ($LASTEXITCODE -ne 0) { exit 1 }

    Write-Host ">>> Seeding order-service shipping methods & courier fleet (K8s)..." -ForegroundColor Yellow
    kubectl exec -n $Namespace deploy/order-service -- python manage.py seed_shipping
    if ($LASTEXITCODE -ne 0) { exit 1 }
    kubectl exec -n $Namespace deploy/order-service -- python manage.py seed_couriers
    if ($LASTEXITCODE -ne 0) { exit 1 }
}

Write-Host ">>> Verifying gateway health ($gatewayBase/api/v1/health)..." -ForegroundColor Yellow
$healthRes = Invoke-WebRequest -Uri "$gatewayBase/api/v1/health" -UseBasicParsing -TimeoutSec 10
if ($healthRes.StatusCode -ne 200) {
    Write-Error "Health check failed with status $($healthRes.StatusCode)"
    exit 1
}

Write-Host ">>> Verifying seeded products ($gatewayBase/api/v1/catalog/products/)..." -ForegroundColor Yellow
$catalogJson = Invoke-RestMethod -Uri "$gatewayBase/api/v1/catalog/products/" -TimeoutSec 10
$count = if ($catalogJson.count) { $catalogJson.count } elseif ($catalogJson.results) { $catalogJson.results.Count } else { 0 }
if ($count -le 0) {
    Write-Error "Expected >0 products from catalog API after seeding."
    exit 1
}

Write-Host "✓ Demo bootstrap complete ($count catalog items verified at $gatewayBase)." -ForegroundColor Green
