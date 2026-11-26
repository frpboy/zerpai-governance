<#
.SYNOPSIS
  Idempotent one-time developer governance setup for ZERPAI ERP and POS.
.DESCRIPTION
  Verifies governance files, checks required tools, activates Husky Git hooks
  (without overwriting incompatible custom hooks), discovers optional companion
  repositories, and runs a lightweight governance syntax/reference check.
#>
[CmdletBinding()]
param(
  [string]$CompanionRoot = "",
  [switch]$ForceHooksPath
)

$ErrorActionPreference = "Stop"

# 1. Detect repository root
$repoRoot = (git -C (Split-Path -Parent $PSScriptRoot) rev-parse --show-toplevel 2>$null)
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($repoRoot)) {
  throw "Could not detect Git repository root."
}
$repoRoot = (Resolve-Path -LiteralPath $repoRoot.Trim()).Path
$isPos = -not (Test-Path (Join-Path $repoRoot "PRE_MERGE_TEST_AND_DEPLOY_GATE.md"))
$repoKind = if ($isPos) { "POS" } else { "ERP" }

Write-Host "=== ZERPAI Governance Setup ($repoKind) ===" -ForegroundColor Cyan
Write-Host "Repository Root : $repoRoot"

# 2. Verify required governance files
$requiredFiles = if ($isPos) {
  @("ZERPAI_AGENT_BRANCH_POLICY.md", "scripts/quality-gate.ps1", ".husky/pre-commit", ".husky/pre-push")
} else {
  @("PRE_MERGE_TEST_AND_DEPLOY_GATE.md", "GOVERNANCE_ONBOARDING.md", "scripts/quality-gate.ps1", "scripts/aws/assert-release-gate.ps1", "scripts/regression-registry.json", ".husky/pre-commit", ".husky/pre-push")
}

$missingFiles = @()
foreach ($rf in $requiredFiles) {
  if (-not (Test-Path (Join-Path $repoRoot $rf))) { $missingFiles += $rf }
}
if ($missingFiles.Count -gt 0) {
  Write-Warning "Missing governance files: $($missingFiles -join ', ')"
} else {
  Write-Host "Governance Files: OK ($($requiredFiles.Count) verified)" -ForegroundColor Green
}

# 3. Verify development tools
$missingTools = @()
foreach ($tool in @("git", "node", "npm", "flutter", "dart")) {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { $missingTools += $tool }
}
$gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
$gitBash = if ($gitCmd) { Join-Path (Split-Path -Parent (Split-Path -Parent $gitCmd.Source)) "bin\bash.exe" } else { "" }
if (-not $gitBash -or -not (Test-Path $gitBash)) { $gitBash = "C:\Program Files\Git\bin\bash.exe" }
if (-not (Test-Path $gitBash)) { $missingTools += "git-bash" }

if ($missingTools.Count -gt 0) {
  Write-Warning "Missing prerequisites: $($missingTools -join ', ')"
} else {
  Write-Host "Dev Tools       : OK (git, git-bash, node, npm, flutter, dart)" -ForegroundColor Green
}

# 4. Activate and verify core.hooksPath without clobbering custom hooks
$currentHooksPath = (git -C $repoRoot config --get core.hooksPath 2>$null)
if ($LASTEXITCODE -ne 0) { $currentHooksPath = "" } else { $currentHooksPath = $currentHooksPath.Trim() }

$hooksActive = $false
if ([string]::IsNullOrWhiteSpace($currentHooksPath)) {
  git -C $repoRoot config core.hooksPath .husky
  $currentHooksPath = ".husky"
  $hooksActive = (Test-Path (Join-Path $repoRoot ".husky/pre-commit")) -and (Test-Path (Join-Path $repoRoot ".husky/pre-push"))
  Write-Host "Hooks Activated : core.hooksPath set to .husky" -ForegroundColor Green
} elseif ($currentHooksPath -eq ".husky" -or $currentHooksPath -eq ".husky/_") {
  $hooksActive = (Test-Path (Join-Path $repoRoot ".husky/pre-commit")) -and (Test-Path (Join-Path $repoRoot ".husky/pre-push"))
  Write-Host "Hooks Status    : OK (compatible core.hooksPath='$currentHooksPath')" -ForegroundColor Green
} elseif ($ForceHooksPath) {
  git -C $repoRoot config core.hooksPath .husky
  $currentHooksPath = ".husky"
  $hooksActive = (Test-Path (Join-Path $repoRoot ".husky/pre-commit")) -and (Test-Path (Join-Path $repoRoot ".husky/pre-push"))
  Write-Host "Hooks Updated   : core.hooksPath overridden to .husky (-ForceHooksPath)" -ForegroundColor Yellow
} else {
  Write-Warning "Custom core.hooksPath='$currentHooksPath' detected. Preserved without overwriting. Pass -ForceHooksPath to switch to .husky."
}

if ($hooksActive) {
  Write-Host "Hooks Active    : YES (.husky/pre-commit and .husky/pre-push active via core.hooksPath='$currentHooksPath')" -ForegroundColor Green
} else {
  Write-Host "Hooks Active    : NO (ZERPAI .husky hooks are NOT active; core.hooksPath='$currentHooksPath')" -ForegroundColor Yellow
}

# 5. Detect optional companion repository
$parentDir = Split-Path -Parent $repoRoot
$grandParentDir = if ($parentDir) { Split-Path -Parent $parentDir } else { "" }
$companionLabel = if ($isPos) { "ERP" } else { "POS" }
$companionEnv = if ($isPos) { "ZERPAI_ERP_DIR" } else { "ZERPAI_POS_DIR" }
$candidates = if ($isPos) {
  $list = @()
  if ($parentDir) { $list += (Join-Path $parentDir "zerpai-new") }
  if ($grandParentDir) { $list += (Join-Path $grandParentDir "zerpai-new") }
  $list
} else {
  $list = @()
  if ($parentDir) {
    $list += (Join-Path $parentDir "ZerpaiPOS\POS")
    $list += (Join-Path $parentDir "zerpaiposnew")
    $list += (Join-Path $parentDir "POS")
  }
  $list
}

$resolvedCompanion = ""
if (-not [string]::IsNullOrWhiteSpace($CompanionRoot) -and (Test-Path $CompanionRoot)) {
  $resolvedCompanion = (Resolve-Path -LiteralPath $CompanionRoot).Path
} elseif (-not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($companionEnv)) -and (Test-Path ([Environment]::GetEnvironmentVariable($companionEnv)))) {
  $resolvedCompanion = (Resolve-Path -LiteralPath ([Environment]::GetEnvironmentVariable($companionEnv))).Path
} else {
  foreach ($c in $candidates) {
    if (Test-Path $c) { $resolvedCompanion = (Resolve-Path -LiteralPath $c).Path; break }
  }
}

if ($resolvedCompanion) {
  Write-Host "Companion $companionLabel   : Found at $resolvedCompanion" -ForegroundColor Green
} else {
  Write-Host "Companion $companionLabel   : Not found (optional for $repoKind-only work; set $companionEnv if needed for CrossApp/Full)" -ForegroundColor Yellow
}

# 6. Lightweight governance validation (PowerShell AST + bash -n)
$psErrors = 0
foreach ($psRel in @("scripts/quality-gate.ps1", "scripts/aws/assert-release-gate.ps1", "scripts/setup-governance.ps1")) {
  $psFull = Join-Path $repoRoot $psRel
  if (Test-Path $psFull) {
    $t = $null; $e = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($psFull, [ref]$t, [ref]$e)
    if ($e.Count -gt 0) {
      Write-Warning "PowerShell parse error in $psRel"
      $psErrors++
    }
  }
}

$shErrors = 0
if (Test-Path $gitBash) {
  foreach ($shRel in @(".husky/pre-commit", ".husky/pre-push", "scripts/validate-staged-scope.sh")) {
    $shFull = Join-Path $repoRoot $shRel
    if (Test-Path $shFull) {
      & $gitBash -n $shFull
      if ($LASTEXITCODE -ne 0) {
        Write-Warning "Shell syntax error in $shRel"
        $shErrors++
      }
    }
  }
}

if ($missingFiles.Count -eq 0 -and $psErrors -eq 0 -and $shErrors -eq 0) {
  Write-Host "Validation      : PASS (ready for $repoKind development)" -ForegroundColor Green
  exit 0
}
Write-Warning "Validation completed with warnings/errors (missingFiles=$($missingFiles.Count), psErrors=$psErrors, shErrors=$shErrors)."
exit 1
