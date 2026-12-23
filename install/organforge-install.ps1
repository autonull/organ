# One-click installer for OrganForge (README §19, §21; TODO M7-3).
#
# Creates a venv, installs organforge from this tree, smoke-tests the CLI,
# and seals + verifies the README §19 finish-line artifact with
# `organforge verify` (offline, CPU, stdlib only).
#
# Usage: .\install\organforge-install.ps1 [venv_dir]
param(
    [string]$VenvDir = ""
)

$ErrorActionPreference = "Stop"
$RepoDir = Resolve-Path "$PSScriptRoot/.."

if (-not $VenvDir) {
    $VenvDir = Join-Path $RepoDir ".venv"
}

if (-not (Get-Command python3 -ErrorAction SilentlyContinue)) {
    Write-Error "python3 is required"
    exit 1
}

Write-Host "[organforge-install] creating venv at $VenvDir"
python3 -m venv $VenvDir

$Activate = Join-Path $VenvDir "Scripts/Activate.ps1"
& $Activate

Write-Host "[organforge-install] installing organforge"
Push-Location $RepoDir
try {
    pip install --upgrade pip >$null 2>&1 || true
} finally {
    Pop-Location
}
pip install $RepoDir

Write-Host "[organforge-install] smoke test: organforge --help"
organforge --help >$null

Write-Host "[organforge-install] sealing + verifying finish-line artifact"
python tools/seal_finish_line.py --out /tmp/of-finish-line.db
organforge verify /tmp/of-finish-line.db

Write-Host "[organforge-install] done: $VenvDir\Scripts\organforge.exe verify seals"
