<#
.SYNOPSIS
  One-command developer environment bootstrap for ZERPAI ERP + POS governance and release gates.
.DESCRIPTION
  Safely provisions missing gate/governance prerequisites on any developer machine without
  modifying personal branches or uncommitted work:
    1. Resolves POS and ERP roots (or clones them if -CloneMissing is specified).
    2. If the ERP checkout is on a personal branch or dirty, creates/updates a separate
       clean git worktree (<parent>\zerpai-new-gate) on origin/PlatformCatalyst/main.
    3. Imports missing governance reference files into .governance-ref/ (read-only).
    4. Writes gitignored zerpai.local.json and sets $env:ZERPAI_ERP_DIR (and User env if -PersistEnv).
    5. Runs preflight.ps1 to report PASS / FAIL / BLOCKED status.
#>
[CmdletBinding()]
param(
  [string]$PosRoot = "",
  [string]$ErpRoot = "",
  [string]$GateWorktreeDir = "",
  [string]$ErpBranch = "PlatformCatalyst/main",
  [string]$PosBranch = "frpboy/main",
  [switch]$CloneMissing,
  [switch]$PersistEnv
)

$ErrorActionPreference = "Stop"
$ScriptDir = $PSScriptRoot

# 1. Resolve POS root
if ([string]::IsNullOrWhiteSpace($PosRoot)) {
  if (Test-Path (Join-Path (Get-Location).Path "deploy-staging.ps1")) {
    $PosRoot = (Get-Location).Path
  }
}
if ([string]::IsNullOrWhiteSpace($PosRoot) -and $CloneMissing) {
  $target = Join-Path (Get-Location).Path "POS"
  Write-Host "Cloning POS repository into $target..." -ForegroundColor Cyan
  git clone -b $PosBranch https://github.com/ZABNIX/zerpaiposnew.git $target
  if ($LASTEXITCODE -ne 0) { throw "Failed to clone POS repository." }
  $PosRoot = $target
}
if ($PosRoot) { $PosRoot = (Resolve-Path -LiteralPath $PosRoot).Path }

# 2. Resolve ERP root
if ([string]::IsNullOrWhiteSpace($ErpRoot)) {
  if (-not [string]::IsNullOrWhiteSpace($env:ZERPAI_ERP_DIR) -and (Test-Path $env:ZERPAI_ERP_DIR)) {
    $ErpRoot = $env:ZERPAI_ERP_DIR
  } elseif ($PosRoot) {
    $p1 = Split-Path -Parent $PosRoot
    $p2 = Split-Path -Parent $p1
    foreach ($c in @((Join-Path $p1 "zerpai-new"), (Join-Path $p2 "zerpai-new"))) {
      if (Test-Path (Join-Path $c ".git")) { $ErpRoot = $c; break }
    }
  }
}
if ([string]::IsNullOrWhiteSpace($ErpRoot) -and $CloneMissing) {
  $parent = if ($PosRoot) { Split-Path -Parent $PosRoot } else { (Get-Location).Path }
  $target = Join-Path $parent "zerpai-new"
  Write-Host "Cloning ERP repository into $target..." -ForegroundColor Cyan
  git clone -b $ErpBranch https://github.com/ZABNIX/zerpai-new.git $target
  if ($LASTEXITCODE -ne 0) { throw "Failed to clone ERP repository." }
  $ErpRoot = $target
}
if (-not $ErpRoot -or -not (Test-Path (Join-Path $ErpRoot ".git"))) {
  throw "ERP repository not found. Pass -ErpRoot <path> or -CloneMissing."
}
$ErpRoot = (Resolve-Path -LiteralPath $ErpRoot).Path

# 3. Ensure clean ERP gate worktree if current ERP checkout is on another branch or dirty
$hasGate = (Test-Path (Join-Path $ErpRoot "scripts\aws\assert-release-gate.ps1")) -and (Test-Path (Join-Path $ErpRoot "scripts\quality-gate.ps1"))
$erpDirty = @(git -C $ErpRoot status --porcelain 2>$null).Count
$effectiveErp = $ErpRoot

if (-not $hasGate -or $erpDirty -gt 0) {
  if ([string]::IsNullOrWhiteSpace($GateWorktreeDir)) {
    $GateWorktreeDir = Join-Path (Split-Path -Parent $ErpRoot) "zerpai-new-gate"
  }
  Write-Host "Preparing clean ERP gate worktree at $GateWorktreeDir (leaving $ErpRoot untouched)..." -ForegroundColor Cyan
  git -C $ErpRoot fetch origin $ErpBranch
  if ($LASTEXITCODE -ne 0) { throw "Failed to fetch origin/$ErpBranch in $ErpRoot." }

  if (Test-Path (Join-Path $GateWorktreeDir ".git")) {
    $wtDirty = @(git -C $GateWorktreeDir status --porcelain 2>$null).Count
    if ($wtDirty -eq 0) {
      git -C $GateWorktreeDir checkout --detach "origin/$ErpBranch"
    } else {
      Write-Warning "Existing gate worktree $GateWorktreeDir has uncommitted changes; skipping update."
    }
  } else {
    git -C $ErpRoot worktree add --detach $GateWorktreeDir "origin/$ErpBranch"
    if ($LASTEXITCODE -ne 0) { throw "Failed to create ERP gate worktree at $GateWorktreeDir." }
  }
  $effectiveErp = (Resolve-Path -LiteralPath $GateWorktreeDir).Path
}

# 4. Set ZERPAI_ERP_DIR
$env:ZERPAI_ERP_DIR = $effectiveErp
Write-Host "ZERPAI_ERP_DIR=$effectiveErp" -ForegroundColor Green
if ($PersistEnv) {
  [Environment]::SetEnvironmentVariable("ZERPAI_ERP_DIR", $effectiveErp, "User")
  Write-Host "Persisted ZERPAI_ERP_DIR to User environment variables." -ForegroundColor Green
}

# 5. Import missing governance reference files into POS (outside tracked git files)
if ($PosRoot -and (Test-Path (Join-Path $PosRoot ".git"))) {
  $importScript = Join-Path $ScriptDir "import-governance.ps1"
  if (Test-Path $importScript) {
    & $importScript -RepoRoot $effectiveErp -Remote "origin" -GovernanceBranch "governance/main" | Out-Null
  }

  # 6. Write zerpai.local.json in POS root (only if not already present)
  $localCfgPath = Join-Path $PosRoot "zerpai.local.json"
  if (-not (Test-Path $localCfgPath)) {
    $cfg = [ordered]@{
      erpPath         = $effectiveErp
      posFrontendPath = $PosRoot
      posBackendPath  = (Join-Path $PosRoot "backend")
    }
    $cfg | ConvertTo-Json -Depth 5 | Set-Content -Path $localCfgPath -Encoding UTF8
    Write-Host "Created $localCfgPath (keep gitignored)." -ForegroundColor Green
  }
}

# 7. Run preflight summary
$preflightScript = Join-Path $ScriptDir "preflight.ps1"
if (Test-Path $preflightScript) {
  Write-Host ""
  & $preflightScript -PosRoot $PosRoot -ErpRoot $effectiveErp
}
