<#
.SYNOPSIS
    Manages local Docker Compose development environment for the E-Commerce platform.
.DESCRIPTION
    Provides subcommands to start, stop, monitor, and build Docker Compose services.
    Supports both default backend-only profile (for use with pnpm dev) and --all profile.
.EXAMPLE
    .\scripts\compose-dev.ps1 up
    .\scripts\compose-dev.ps1 up -All
    .\scripts\compose-dev.ps1 down
    .\scripts\compose-dev.ps1 logs -Service product-service
    .\scripts\compose-dev.ps1 ps
#>

[CmdletBinding()]
param (
    [Parameter(Position = 0)]
    [ValidateSet("up", "down", "restart", "logs", "ps", "build")]
    [string]$Command = "up",

    [Parameter()]
    [switch]$All,

    [Parameter()]
    [string]$Service = ""
)

$ErrorActionPreference = "Stop"
$composeFile = Join-Path $PSScriptRoot "..\infrastructure\docker\docker-compose.yml"
$envFile = Join-Path $PSScriptRoot "..\infrastructure\docker\.env"

if (-not (Test-Path $envFile)) {
    $exampleEnv = Join-Path $PSScriptRoot "..\infrastructure\docker\.env.example"
    if (Test-Path $exampleEnv) {
        Write-Host "Creating .env from .env.example..." -ForegroundColor Yellow
        Copy-Item $exampleEnv $envFile
    }
}

$profileArgs = @()
if ($All) {
    $profileArgs = @("--profile", "all")
}

switch ($Command) {
    "up" {
        Write-Host "`n>>> Starting Docker Compose services..." -ForegroundColor Cyan
        if ($All) {
            Write-Host ">>> Running with '--profile all' (PostgreSQL, 5 Microservices, Gateway, Web, Admin)..." -ForegroundColor Yellow
        } else {
            Write-Host ">>> Running backend profile (PostgreSQL, 5 Microservices, Gateway)." -ForegroundColor Green
            Write-Host ">>> Run frontends locally with 'pnpm dev:web' and 'pnpm dev:admin'." -ForegroundColor DarkGray
        }
        docker compose -f $composeFile --env-file $envFile @profileArgs up -d
        Write-Host "`n>>> Checking container health status:" -ForegroundColor Cyan
        Start-Sleep -Seconds 3
        docker compose -f $composeFile --env-file $envFile ps
    }
    "down" {
        Write-Host "`n>>> Stopping and removing Docker Compose services..." -ForegroundColor Yellow
        docker compose -f $composeFile --env-file $envFile --profile all down
    }
    "restart" {
        Write-Host "`n>>> Restarting Docker Compose services..." -ForegroundColor Cyan
        docker compose -f $composeFile --env-file $envFile @profileArgs restart $Service
    }
    "logs" {
        if ($Service) {
            docker compose -f $composeFile --env-file $envFile logs -f $Service
        } else {
            docker compose -f $composeFile --env-file $envFile logs -f --tail=100
        }
    }
    "ps" {
        docker compose -f $composeFile --env-file $envFile --profile all ps
    }
    "build" {
        Write-Host "`n>>> Building Docker Compose container images..." -ForegroundColor Cyan
        docker compose -f $composeFile --env-file $envFile @profileArgs build $Service
    }
}
