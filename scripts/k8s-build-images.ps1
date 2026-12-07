<#
.SYNOPSIS
    Builds all container images for the University E-Commerce Kubernetes deployment.
.DESCRIPTION
    Builds the 5 Django microservices and 2 Next.js standalone frontends inside multi-stage Docker builds.
    Optionally loads the images directly into Minikube or Kind clusters.
#>

[CmdletBinding()]
param (
    [switch]$LoadToMinikube,
    [string]$KindCluster = ""
)

$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Building Kubernetes Container Images (Local Dev)" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$root = Resolve-Path "$PSScriptRoot\.."
$k8sApiUrl = if ($env:NEXT_PUBLIC_API_URL) { $env:NEXT_PUBLIC_API_URL } else { "http://localhost:30080/api/v1" }
$k8sStoreUrl = if ($env:NEXT_PUBLIC_STORE_URL) { $env:NEXT_PUBLIC_STORE_URL } else { "http://localhost:30000" }
$k8sSiteUrl = if ($env:NEXT_PUBLIC_SITE_URL) { $env:NEXT_PUBLIC_SITE_URL } else { $k8sStoreUrl }
$allowDemoPayment = if ($env:NEXT_PUBLIC_ALLOW_DEMO_PAYMENT) { $env:NEXT_PUBLIC_ALLOW_DEMO_PAYMENT } else { "true" }
$bakongId = if ($env:BAKONG_ACCOUNT_ID) { $env:BAKONG_ACCOUNT_ID } else { "clothes@abaa" }
$bakongMerchant = if ($env:BAKONG_MERCHANT_NAME) { $env:BAKONG_MERCHANT_NAME } else { "Clothes Apparel Co" }
$googleClientId = if ($env:NEXT_PUBLIC_GOOGLE_CLIENT_ID) { $env:NEXT_PUBLIC_GOOGLE_CLIENT_ID } elseif ($env:GOOGLE_CLIENT_ID) { $env:GOOGLE_CLIENT_ID } else { "" }

$images = @(
    @{ Name = "ec-user-service:latest"; Context = "$root\backend\services\user-service"; Dockerfile = "$root\backend\services\user-service\Dockerfile"; BuildArgs = @() },
    @{ Name = "ec-product-service:latest"; Context = "$root\backend\services\product-service"; Dockerfile = "$root\backend\services\product-service\Dockerfile"; BuildArgs = @() },
    @{ Name = "ec-order-service:latest"; Context = "$root\backend\services\order-service"; Dockerfile = "$root\backend\services\order-service\Dockerfile"; BuildArgs = @() },
    @{ Name = "ec-payment-service:latest"; Context = "$root\backend\services\payment-service"; Dockerfile = "$root\backend\services\payment-service\Dockerfile"; BuildArgs = @() },
    @{ Name = "ec-notification-service:latest"; Context = "$root\backend\services\notification-service"; Dockerfile = "$root\backend\services\notification-service\Dockerfile"; BuildArgs = @() },
    @{
        Name = "ec-web:latest"
        Context = "$root"
        Dockerfile = "$root\apps\web\Dockerfile"
        BuildArgs = @(
            "--build-arg", "NEXT_PUBLIC_API_URL=$k8sApiUrl",
            "--build-arg", "NEXT_PUBLIC_STORE_URL=$k8sStoreUrl",
            "--build-arg", "NEXT_PUBLIC_SITE_URL=$k8sSiteUrl",
            "--build-arg", "NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=$allowDemoPayment",
            "--build-arg", "NEXT_PUBLIC_GOOGLE_CLIENT_ID=$googleClientId",
            "--build-arg", "BAKONG_ACCOUNT_ID=$bakongId",
            "--build-arg", "BAKONG_MERCHANT_NAME=$bakongMerchant"
        )
    },
    @{
        Name = "ec-admin:latest"
        Context = "$root"
        Dockerfile = "$root\apps\admin\Dockerfile"
        BuildArgs = @(
            "--build-arg", "NEXT_PUBLIC_API_URL=$k8sApiUrl",
            "--build-arg", "NEXT_PUBLIC_STORE_URL=$k8sStoreUrl"
        )
    }
)

foreach ($img in $images) {
    Write-Host "`n>>> Building $($img.Name)..." -ForegroundColor Yellow
    $dockerArgs = @("build", "-t", $img.Name, "-f", $img.Dockerfile) + $img.BuildArgs + @($img.Context)
    & docker @dockerArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to build $($img.Name)"
        exit 1
    }
    Write-Host "✓ $($img.Name) built successfully." -ForegroundColor Green

    if ($LoadToMinikube) {
        Write-Host ">>> Loading $($img.Name) into Minikube..." -ForegroundColor Cyan
        minikube image load $img.Name
    }

    if ($KindCluster) {
        Write-Host ">>> Loading $($img.Name) into Kind cluster '$KindCluster'..." -ForegroundColor Cyan
        kind load docker-image $img.Name --name $KindCluster
    }
}

Write-Host "`n==========================================================" -ForegroundColor Green
Write-Host " All 7 images built successfully!" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
