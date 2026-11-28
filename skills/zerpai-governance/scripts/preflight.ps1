<#
.SYNOPSIS
  Read-only preflight check for ZERPAI ERP + POS local environment, Git state, tools, and AWS identity.
.DESCRIPTION
  Prints PASS, FAIL, or BLOCKED per item without mutating repositories or AWS resources.
#>
[CmdletBinding()]
param(
  [string]$PosRoot = "",
  [string]$ErpRoot = "",
  [string]$LocalConfigPath = ""
)

$ErrorActionPreference = "Continue"

function Write-Check([string]$Name, [ValidateSet("PASS","FAIL","BLOCKED")][string]$Status, [string]$Detail) {
  $color = switch ($Status) {
    "PASS"    { "Green" }
    "FAIL"    { "Red" }
    "BLOCKED" { "Yellow" }
  }
  Write-Host ("[{0,-7}] {1,-28} : {2}" -f $Status, $Name, $Detail) -ForegroundColor $color
}

# Load optional zerpai.local.json
if ([string]::IsNullOrWhiteSpace($LocalConfigPath)) {
  $cand = Join-Path (Get-Location).Path "zerpai.local.json"
  if (Test-Path $cand) { $LocalConfigPath = $cand }
}
$localCfg = $null
if ($LocalConfigPath -and (Test-Path $LocalConfigPath)) {
  try {
    $localCfg = Get-Content $LocalConfigPath -Raw | ConvertFrom-Json
    Write-Check "zerpai.local.json" "PASS" $LocalConfigPath
  } catch {
    Write-Check "zerpai.local.json" "FAIL" "Invalid JSON at $LocalConfigPath"
  }
}

# Resolve POS & ERP roots
if ([string]::IsNullOrWhiteSpace($PosRoot)) {
  if ($localCfg -and $localCfg.posFrontendPath) { $PosRoot = $localCfg.posFrontendPath }
  elseif (Test-Path (Join-Path (Get-Location).Path "deploy-staging.ps1")) { $PosRoot = (Get-Location).Path }
}
if ([string]::IsNullOrWhiteSpace($ErpRoot)) {
  if (-not [string]::IsNullOrWhiteSpace($env:ZERPAI_ERP_DIR)) { $ErpRoot = $env:ZERPAI_ERP_DIR }
  elseif ($localCfg -and $localCfg.erpPath) { $ErpRoot = $localCfg.erpPath }
  elseif ($PosRoot) {
    $p1 = Split-Path -Parent $PosRoot
    $p2 = Split-Path -Parent $p1
    foreach ($c in @((Join-Path $p1 "zerpai-new"), (Join-Path $p2 "zerpai-new"))) {
      if (Test-Path $c) { $ErpRoot = $c; break }
    }
  }
}

# Check ERP repo
if ($ErpRoot -and (Test-Path (Join-Path $ErpRoot ".git"))) {
  $erpBranch = (git -C $ErpRoot rev-parse --abbrev-ref HEAD 2>$null).Trim()
  $erpSha = (git -C $ErpRoot rev-parse --short HEAD 2>$null).Trim()
  $erpDirty = @(git -C $ErpRoot status --porcelain 2>$null).Count
  $hasGate = (Test-Path (Join-Path $ErpRoot "scripts\aws\assert-release-gate.ps1")) -and (Test-Path (Join-Path $ErpRoot "scripts\quality-gate.ps1"))
  if ($hasGate) {
    $st = if ($erpDirty -eq 0) { "PASS" } else { "BLOCKED" }
    Write-Check "ERP Repo" $st "$ErpRoot | $erpBranch @ $erpSha | dirty=$erpDirty"
  } else {
    Write-Check "ERP Repo" "FAIL" "$ErpRoot ($erpBranch) missing scripts/aws/assert-release-gate.ps1 or quality-gate.ps1"
  }
} else {
  Write-Check "ERP Repo" "FAIL" "Not found. Set ZERPAI_ERP_DIR or zerpai.local.json"
}

# Check POS repo
if ($PosRoot -and (Test-Path (Join-Path $PosRoot ".git"))) {
  $posBranch = (git -C $PosRoot rev-parse --abbrev-ref HEAD 2>$null).Trim()
  $posSha = (git -C $PosRoot rev-parse --short HEAD 2>$null).Trim()
  $posDirty = @(git -C $PosRoot status --porcelain 2>$null).Count
  $st = if ($posDirty -eq 0) { "PASS" } else { "BLOCKED" }
  Write-Check "POS Repo" $st "$PosRoot | $posBranch @ $posSha | dirty=$posDirty"
} else {
  Write-Check "POS Repo" "FAIL" "POS root not found. Pass -PosRoot or run from POS root."
}

# Check release evidence
if ($ErpRoot) {
  $evPath = Join-Path $ErpRoot "artifacts\release-evidence\latest-evidence.json"
  if (Test-Path $evPath) {
    try {
      $ev = Get-Content $evPath -Raw | ConvertFrom-Json
      $st = if ($ev.mode -eq "Full" -and $ev.eligibility -eq "DEPLOY_VERIFIED") { "PASS" } else { "BLOCKED" }
      Write-Check "Release Evidence" $st "mode=$($ev.mode), eligibility=$($ev.eligibility), ts=$($ev.timestamp)"
    } catch {
      Write-Check "Release Evidence" "FAIL" "Unreadable $evPath"
    }
  } else {
    Write-Check "Release Evidence" "BLOCKED" "Missing $evPath (run quality-gate.ps1 -Mode Full)"
  }
}

# Check tools
foreach ($tool in @(
  @{ Name = "flutter"; Cmd = { (flutter --version 2>$null | Select-Object -First 1) } },
  @{ Name = "node";    Cmd = { (node -v 2>$null) } },
  @{ Name = "docker";  Cmd = { (docker --version 2>$null) } },
  @{ Name = "aws";     Cmd = { (aws --version 2>$null) } }
)) {
  if (Get-Command $tool.Name -ErrorAction SilentlyContinue) {
    $ver = (& $tool.Cmd)
    Write-Check "Tool: $($tool.Name)" "PASS" "$ver"
  } else {
    Write-Check "Tool: $($tool.Name)" "FAIL" "Not found on PATH"
  }
}

# Check AWS identity
if (Get-Command aws -ErrorAction SilentlyContinue) {
  $idJson = aws sts get-caller-identity --output json 2>$null
  if ($LASTEXITCODE -eq 0 -and $idJson) {
    $id = $idJson | ConvertFrom-Json
    $st = if ($id.Account -eq "009736588281") { "PASS" } else { "FAIL" }
    Write-Check "AWS Identity" $st "Account=$($id.Account), Arn=$($id.Arn)"
  } else {
    Write-Check "AWS Identity" "BLOCKED" "aws sts get-caller-identity failed or not configured"
  }
}
