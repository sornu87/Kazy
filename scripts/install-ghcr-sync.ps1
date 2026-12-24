# Registers per-user scheduled pull jobs. No inbound access, no admin token.
[CmdletBinding()]
param(
    [ValidateSet("Install","Remove","Status")][string]$Action = "Install",
    [string]$DevelopmentProject = "kazy",
    [string]$DevelopmentEnvFile
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if ($DevelopmentProject -notmatch '^[a-z0-9][a-z0-9_-]*$' -or $DevelopmentProject -eq 'kazy-staging') {
    throw "Invalid development project; verify docker compose ls."
}
$names = @("Kazy-GHCR-Development", "Kazy-GHCR-Staging")
if ($DevelopmentEnvFile) {
    $DevelopmentEnvFile = (Resolve-Path -LiteralPath $DevelopmentEnvFile).Path
}
if ($Action -eq "Remove") {
    foreach ($name in $names) { Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue }
    return
}
if ($Action -eq "Status") {
    foreach ($name in $names) { Get-ScheduledTask -TaskName $name | Get-ScheduledTaskInfo }
    return
}
$python = (Get-Command python -ErrorAction Stop).Source
& $python -c "import sys; assert sys.version_info >= (3,11)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ required." }
& docker info --format "{{.ServerVersion}}"
if ($LASTEXITCODE -ne 0) { throw "Docker Desktop must be running." }
$account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
# Preflight both environments before registering either job.
foreach ($entry in @(@("development",$DevelopmentProject),@("staging","kazy-staging"))) {
    $agentArgs = @("--channel", $entry[0], "--project", $entry[1], "--status")
    if ($entry[0] -eq "development" -and $DevelopmentEnvFile) {
        $agentArgs += @("--env-file", $DevelopmentEnvFile)
    }
    & $python (Join-Path $root "scripts/sync-ghcr.py") @agentArgs
    if ($LASTEXITCODE -ne 0) { throw "Start and validate the existing $($entry[0]) stack first." }
}
foreach ($entry in @(@("development",$DevelopmentProject,$names[0]),@("staging","kazy-staging",$names[1]))) {
    $channel,$project,$name = $entry
    $runner = Join-Path $root "scripts/run-ghcr-sync.ps1"
    $arguments = "-NoProfile -NonInteractive -File `"$runner`" -Python `"$python`" -Channel $channel -Project $project"
    if ($channel -eq "development" -and $DevelopmentEnvFile) {
        $arguments += " -EnvFile `"$DevelopmentEnvFile`""
    }
    $taskAction = New-ScheduledTaskAction -Execute (Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe") -Argument $arguments -WorkingDirectory $root
    # Repeating indefinite trigger, plus a trigger at interactive login.
    $poll = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $logon = New-ScheduledTaskTrigger -AtLogOn -User $account
    Register-ScheduledTask -TaskName $name -Action $taskAction -Trigger @($poll,$logon) -Principal $principal -Settings $settings -Force | Out-Null
    Write-Host "Registered $name every five minutes while logged in."
}
Write-Host "Login to GHCR separately with docker login ghcr.io -u sornu87. No token is stored in tasks."
