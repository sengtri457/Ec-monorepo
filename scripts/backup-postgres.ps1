<#
.SYNOPSIS
    Backs up all 5 PostgreSQL microservice databases into timestamped .sql.gz files.
.DESCRIPTION
    Supports Docker Compose (postgres container) or Kubernetes (deploy/postgres).
#>

[CmdletBinding()]
param (
    [ValidateSet("compose", "k8s")]
    [string]$Target = "compose",
    [string]$Namespace = "ecommerce-microservices"
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path "$PSScriptRoot\.."
$backupDir = "$root\backups"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$outFile = "$backupDir\clothes-ec-$Target-$stamp.sql.gz"
$composeFile = "$root\infrastructure\docker\docker-compose.yml"

Write-Host ">>> Creating Postgres backup from $Target runtime -> $outFile" -ForegroundColor Yellow

if ($Target -eq "compose") {
    $rawSql = docker compose -f $composeFile exec -T postgres pg_dumpall -U postgres --clean --if-exists
} else {
    $rawSql = kubectl exec -n $Namespace deploy/postgres -- pg_dumpall -U postgres --clean --if-exists
}

if ($LASTEXITCODE -ne 0) {
    Write-Error "pg_dumpall failed with exit code $LASTEXITCODE"
    exit 1
}

$bytes = [System.Text.Encoding]::UTF8.GetBytes(($rawSql -join "`n") + "`n")
$fs = [System.IO.File]::Create($outFile)
$gz = New-Object System.IO.Compression.GZipStream($fs, [System.IO.Compression.CompressionLevel]::Optimal)
$gz.Write($bytes, 0, $bytes.Length)
$gz.Close()
$fs.Close()

Write-Host "✓ Backup written successfully: $outFile" -ForegroundColor Green
