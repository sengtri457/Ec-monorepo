<#
.SYNOPSIS
    Restores a gzipped PostgreSQL backup archive into Docker Compose or Kubernetes.
#>

[CmdletBinding()]
param (
    [Parameter(Mandatory = $true)]
    [string]$BackupFile,
    [ValidateSet("compose", "k8s")]
    [string]$Target = "compose",
    [string]$Namespace = "ecommerce-microservices",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $BackupFile)) {
    Write-Error "Backup file not found: $BackupFile"
    exit 1
}

if (-not $Force) {
    $confirm = Read-Host "This will overwrite Postgres databases in '$Target'. Type RESTORE to continue"
    if ($confirm -ne "RESTORE") {
        Write-Host "Restore aborted." -ForegroundColor Yellow
        exit 0
    }
}

$root = Resolve-Path "$PSScriptRoot\.."
$composeFile = "$root\infrastructure\docker\docker-compose.yml"

$fs = [System.IO.File]::OpenRead((Resolve-Path $BackupFile))
$gz = New-Object System.IO.Compression.GZipStream($fs, [System.IO.Compression.CompressionMode]::Decompress)
$reader = New-Object System.IO.StreamReader($gz, [System.Text.Encoding]::UTF8)
$sqlContent = $reader.ReadToEnd()
$reader.Close()
$gz.Close()
$fs.Close()

if ($Target -eq "compose") {
    $sqlContent | docker compose -f $composeFile exec -T postgres psql -U postgres
} else {
    $sqlContent | kubectl exec -i -n $Namespace deploy/postgres -- psql -U postgres
}

if ($LASTEXITCODE -ne 0) {
    Write-Error "Postgres restore failed with exit code $LASTEXITCODE"
    exit 1
}

Write-Host "✓ Postgres restore completed successfully from $BackupFile." -ForegroundColor Green
