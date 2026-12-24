# Kazy local development deployment. Run from any directory with Windows PowerShell or PowerShell 7.
[CmdletBinding()]
param(
    [ValidateSet("Up","Update","Status","Test","Logs","Backup","Stop")]
    [string]$Action = "Up",
    [switch]$OpenBrowser
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Docker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed (exit $LASTEXITCODE)." }
}
function New-RandomSecret([int]$Length) {
    $bytes = New-Object byte[] $Length
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($bytes).Replace("+","-").Replace("/","_")
}
function Initialize-Environment {
    if (Test-Path ".env") { return }
    $project = $env:COMPOSE_PROJECT_NAME
    if (-not $project) { $project = (Split-Path (Get-Location).Path -Leaf).ToLowerInvariant() }
    $volumes = & docker volume ls --format "{{.Name}}" --filter "label=com.docker.compose.project=$project" --filter "label=com.docker.compose.volume=kazy_pgdata"
    if ($LASTEXITCODE -ne 0) { throw "Could not inspect existing PostgreSQL volumes." }
    if ($volumes) { throw "Existing Kazy PostgreSQL volume detected without .env. Restore the previous database password and document key before deployment. No data has been deleted." }
    # Never overwrite an existing configuration or key; no real SMS configured.
    $lines = @(
        "POSTGRES_PASSWORD=$(New-RandomSecret 32)",
        "DJANGO_SECRET_KEY=$(New-RandomSecret 64)",
        "KAZY_DOCUMENT_KEY=$(New-RandomSecret 32)",
        "KAZY_DEMO_PASSWORD=$(New-RandomSecret 18)",
        "KAZY_SMS_BACKEND=development",
        "KAZY_DEV_OTP=1",
        "KAZY_DEV_OTP_COOLDOWN=60",
        "KAZY_SIGNUP_ENABLED=1",
        "KAZY_SEED_DEMO=1",
        "KAZY_WEB_PORT=8080",
        "KAZY_API_PORT=8000"
    )
    # No UTF-8 BOM (Windows PowerShell 5.1 compatibility).
    [System.IO.File]::WriteAllLines((Join-Path (Get-Location).Path ".env"), [string[]]$lines, ([System.Text.UTF8Encoding]::new($false)))
    Write-Host "Created local .env with unique secrets. Do not commit or share it."
}
function Get-LocalPort([string]$Key, [string]$Default) {
    $override = [Environment]::GetEnvironmentVariable($Key)
    if ($override) { return $override }
    $line = Get-Content ".env" | Where-Object { $_ -match "^$Key=" } | Select-Object -Last 1
    if ($line) { return ($line -split "=",2)[1].Trim() }
    return $Default
}
function Start-Stack {
    Invoke-Docker compose up -d --build --wait --wait-timeout 180
    Invoke-Docker compose ps
    $port = Get-LocalPort "KAZY_WEB_PORT" "8080"
    $url = "http://127.0.0.1:${port}"
    $ready = Invoke-RestMethod -Uri "$url/api/v1/ready" -TimeoutSec 10
    if ($ready.status -ne "ready") { throw "Kazy readiness check failed." }
    Write-Host "Kazy is ready: $url"
    Write-Host "Admin portal: $url/admin/ (provision operator first; see docs/18-sprint-5.md)"
    Write-Host "Fictional demo accounts: 840000001 (client), 840000002-004 (professionals)."
    Write-Host "Check your local .env KAZY_DEMO_PASSWORD value; use the demonstration OTP button."
    if ($OpenBrowser) { Start-Process $url }
}
function Backup-Database {
    Invoke-Docker compose up -d --wait --wait-timeout 120 db
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $id = [Guid]::NewGuid().ToString("N").Substring(0,8)
    $remote = "/tmp/kazy-$stamp-$id.dump"
    $local = Join-Path "local-data" "kazy-$stamp-$id.dump"
    New-Item -ItemType Directory -Force "local-data" | Out-Null
    try {
        Invoke-Docker compose exec -T db pg_dump -U kazy_dev -d kazy_dev -Fc -f $remote
        Invoke-Docker compose cp "db:${remote}" $local
        Write-Host "Database backup: $local (protect this file and retain the .env key separately)."
    } finally {
        Invoke-Docker compose exec -T db rm -f $remote
    }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Install Docker Desktop/Compose first." }
Invoke-Docker info --format "{{.ServerVersion}}"
Invoke-Docker compose version
if ($Action -in @("Up","Update")) { Initialize-Environment }
if (-not (Test-Path ".env")) { throw "No .env found. Run -Action Up first." }

switch ($Action) {
    "Up" { Start-Stack }
    "Update" {
        $changes = & git status --porcelain
        if ($LASTEXITCODE -ne 0 -or $changes) { throw "Commit or stash tracked/untracked source changes before updating." }
        Backup-Database
        & git pull --ff-only
        if ($LASTEXITCODE -ne 0) { throw "Git pull failed; local stack has not been rebuilt." }
        Start-Stack
    }
    "Status" { Invoke-Docker compose ps }
    "Test" {
        Invoke-Docker compose exec -T api python manage.py check
        Invoke-Docker compose exec -T api python manage.py makemigrations --check --dry-run
        Invoke-Docker compose exec -T api python manage.py test tests
    }
    "Logs" { Invoke-Docker compose logs --tail 100 -f }
    "Backup" { Backup-Database }
    "Stop" { Invoke-Docker compose down }
}
