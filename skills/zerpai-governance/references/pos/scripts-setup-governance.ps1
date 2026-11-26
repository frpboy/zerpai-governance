<#
.SYNOPSIS
  Idempotent one-time developer governance setup for ZERPAI POS.
#>
[CmdletBinding()]
param(
  [string]$CompanionRoot = "",
  [switch]$ForceHooksPath
)

$ErrorActionPreference = "Stop"
$repoRoot = (git -C (Split-Path -Parent $PSScriptRoot) rev-parse --show-toplevel 2>$null)
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($repoRoot)) {
  throw "Could not detect POS Git repository root."
}
$repoRoot = (Resolve-Path -LiteralPath $repoRoot.Trim()).Path

Write-Host "=== ZERPAI POS Governance Setup ===" -ForegroundColor Cyan
Write-Host "Repository Root : $repoRoot"

$required = @("ZERPAI_AGENT_BRANCH_POLICY.md", "scripts/quality-gate.ps1", ".husky/pre-commit", ".husky/pre-push")
$missing = @($required | Where-Object { -not (Test-Path (Join-Path $repoRoot $_)) })
if ($missing.Count -gt 0) {
  Write-Warning "Missing POS governance files: $($missing -join ', ')"
} else {
  Write-Host "Governance Files: OK ($($required.Count) verified)" -ForegroundColor Green
}

$missingTools = @()
foreach ($tool in @("git", "node", "npm", "flutter", "dart")) {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { $missingTools += $tool }
}
$gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
$gitBash = if ($gitCmd) { Join-Path (Split-Path -Parent (Split-Path -Parent $gitCmd.Source)) "bin\bash.exe" } else { "" }
if (-not $gitBash -or -not (Test-Path $gitBash)) { $gitBash = "C:\Program Files\Git\bin\bash.exe" }
if (-not (Test-Path $gitBash)) { $missingTools += "git-bash" }
if ($missingTools.Count -gt 0) { Write-Warning "Missing prerequisites: $($missingTools -join ', ')" }
else { Write-Host "Dev Tools       : OK (git, git-bash, node, npm, flutter, dart)" -ForegroundColor Green }

$hooksPath = (git -C $repoRoot config --get core.hooksPath 2>$null)
if ($LASTEXITCODE -ne 0) { $hooksPath = "" } else { $hooksPath = $hooksPath.Trim() }
$hooksActive = $false
if ([string]::IsNullOrWhiteSpace($hooksPath)) {
  git -C $repoRoot config core.hooksPath .husky
  $hooksPath = ".husky"
  $hooksActive = (Test-Path (Join-Path $repoRoot ".husky/pre-commit")) -and (Test-Path (Join-Path $repoRoot ".husky/pre-push"))
  Write-Host "Hooks Activated : core.hooksPath set to .husky" -ForegroundColor Green
} elseif ($hooksPath -eq ".husky" -or $hooksPath -eq ".husky/_") {
  $hooksActive = (Test-Path (Join-Path $repoRoot ".husky/pre-commit")) -and (Test-Path (Join-Path $repoRoot ".husky/pre-push"))
  Write-Host "Hooks Status    : OK (compatible core.hooksPath='$hooksPath')" -ForegroundColor Green
} elseif ($ForceHooksPath) {
  git -C $repoRoot config core.hooksPath .husky
  $hooksPath = ".husky"
  $hooksActive = (Test-Path (Join-Path $repoRoot ".husky/pre-commit")) -and (Test-Path (Join-Path $repoRoot ".husky/pre-push"))
  Write-Host "Hooks Updated   : core.hooksPath overridden to .husky" -ForegroundColor Yellow
} else {
  Write-Warning "Custom core.hooksPath='$hooksPath' detected. Preserved. Pass -ForceHooksPath to switch to .husky."
}

if ($hooksActive) {
  Write-Host "Hooks Active    : YES (.husky/pre-commit and .husky/pre-push active via core.hooksPath='$hooksPath')" -ForegroundColor Green
} else {
  Write-Host "Hooks Active    : NO (ZERPAI .husky hooks are NOT active; core.hooksPath='$hooksPath')" -ForegroundColor Yellow
}

$parentDir = Split-Path -Parent $repoRoot
$grandParentDir = if ($parentDir) { Split-Path -Parent $parentDir } else { "" }
$erpRoot = ""
if ($CompanionRoot -and (Test-Path $CompanionRoot)) { $erpRoot = (Resolve-Path -LiteralPath $CompanionRoot).Path }
elseif ($env:ZERPAI_ERP_DIR -and (Test-Path $env:ZERPAI_ERP_DIR)) { $erpRoot = (Resolve-Path -LiteralPath $env:ZERPAI_ERP_DIR).Path }
else {
  $cands = @()
  if ($parentDir) { $cands += (Join-Path $parentDir "zerpai-new") }
  if ($grandParentDir) { $cands += (Join-Path $grandParentDir "zerpai-new") }
  foreach ($c in $cands) {
    if (Test-Path (Join-Path $c "scripts\quality-gate.ps1")) { $erpRoot = (Resolve-Path -LiteralPath $c).Path; break }
  }
}
if ($erpRoot) { Write-Host "Companion ERP   : Found at $erpRoot" -ForegroundColor Green }
else { Write-Warning "Companion ERP not found. Set ZERPAI_ERP_DIR or pass -CompanionRoot to run centralized quality-gate.ps1." }

$shErrors = 0
if (Test-Path $gitBash) {
  foreach ($shRel in @(".husky/pre-commit", ".husky/pre-push")) {
    $shFull = Join-Path $repoRoot $shRel
    if (Test-Path $shFull) { & $gitBash -n $shFull; if ($LASTEXITCODE -ne 0) { $shErrors++ } }
  }
}
if ($missing.Count -eq 0 -and $shErrors -eq 0) {
  Write-Host "Validation      : PASS" -ForegroundColor Green
  exit 0
}
exit 1
