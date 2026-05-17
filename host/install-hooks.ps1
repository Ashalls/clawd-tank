# install-hooks.ps1 — Installs Clawd Tank notification hooks into Claude Code on Windows.
# Usage:  pwsh ./install-hooks.ps1
#
# Mirrors install-hooks.sh: edits %USERPROFILE%\.claude\settings.json so the
# Notification / UserPromptSubmit / SessionEnd hooks invoke clawd-tank-notify.

$ErrorActionPreference = "Stop"

$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$ClawdNotify = Join-Path $ScriptDir "clawd-tank-notify"
$Settings    = if ($env:SETTINGS_FILE) { $env:SETTINGS_FILE } else { Join-Path $env:USERPROFILE ".claude\settings.json" }

if (-not (Test-Path $ClawdNotify)) {
    Write-Error "clawd-tank-notify not found at $ClawdNotify"
    exit 1
}

# Resolve the python interpreter to wrap the script with — Claude Code's hook
# command field doesn't understand PATHEXT and won't run a .py shebang directly.
$Python = (Get-Command python -ErrorAction SilentlyContinue) ?? (Get-Command py -ErrorAction SilentlyContinue)
if (-not $Python) {
    Write-Error "python or py launcher not found on PATH"
    exit 1
}
$PythonPath = $Python.Source
$HookCommand = "`"$PythonPath`" `"$ClawdNotify`""

# Build the hook payload as a PowerShell hashtable, then convert to JSON.
$NewHooks = @{
    Notification = @(
        @{
            matcher = "idle_prompt"
            hooks = @(@{ type = "command"; command = $HookCommand })
        }
    )
    UserPromptSubmit = @(
        @{
            hooks = @(@{ type = "command"; command = $HookCommand })
        }
    )
    SessionEnd = @(
        @{
            hooks = @(@{ type = "command"; command = $HookCommand })
        }
    )
}

# Load existing settings (or start fresh).
$SettingsDir = Split-Path -Parent $Settings
if (-not (Test-Path $SettingsDir)) {
    New-Item -ItemType Directory -Force -Path $SettingsDir | Out-Null
}
if (Test-Path $Settings) {
    $existing = Get-Content -Raw -Path $Settings | ConvertFrom-Json -AsHashtable
    if ($null -eq $existing) { $existing = @{} }
} else {
    $existing = @{}
}

if (-not $existing.ContainsKey("hooks")) { $existing["hooks"] = @{} }
foreach ($key in $NewHooks.Keys) {
    $existing["hooks"][$key] = $NewHooks[$key]
}

$existing | ConvertTo-Json -Depth 10 | Set-Content -Encoding utf8 -Path $Settings

Write-Host "Clawd Tank hooks installed into $Settings"
Write-Host "Hook command: $HookCommand"
Write-Host ""
Write-Host "If your Claude Code version doesn't support the 'matcher' field,"
Write-Host "remove it — clawd-tank-notify already filters by notification_type."
