# Security hold: no automatic task registration. Status is read-only.
[CmdletBinding()]
param([ValidateSet("Install","Remove","Status")][string]$Action = "Status")
$ErrorActionPreference = "Stop"
$names = @("Kazy-GHCR-Development", "Kazy-GHCR-Staging")
switch ($Action) {
    "Install" { throw "Automatic scheduling is suspended pending incident clearance and signed tooling." }
    "Remove" {
        foreach ($name in $names) {
            if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
                Unregister-ScheduledTask -TaskName $name -Confirm
            }
        }
    }
    "Status" {
        foreach ($name in $names) {
            Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue | Get-ScheduledTaskInfo
        }
    }
}
