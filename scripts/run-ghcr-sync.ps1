param(
  [Parameter(Mandatory=$true)][string]$Python,
  [Parameter(Mandatory=$true)][ValidateSet("development","staging")][string]$Channel,
  [Parameter(Mandatory=$true)][string]$Project,
  [string]$EnvFile
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root
$dir = Join-Path $root "local-data/ghcr/$Project"
New-Item -ItemType Directory -Force $dir | Out-Null
$log = Join-Path $dir ("sync-" + (Get-Date -Format yyyy-MM-dd) + ".log")
Add-Content $log ("--- " + (Get-Date -Format o) + " ---")
# Native stderr is redirected without treating its informational progress as failure.
$ErrorActionPreference = "Continue"
$agentArgs = @("--channel", $Channel, "--project", $Project)
if ($EnvFile) { $agentArgs += @("--env-file", $EnvFile) }
& $Python (Join-Path $root "scripts/sync-ghcr.py") @agentArgs 2>&1 | Out-File -FilePath $log -Append -Encoding utf8
exit $LASTEXITCODE
