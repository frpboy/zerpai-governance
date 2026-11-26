<#
.SYNOPSIS
  Portable ZERPAI POS Quality Gate Wrapper -> Resolves ERP root dynamically (no hardcoded drive letters)
#>
[CmdletBinding()]
param(
  [ValidateSet("Baseline", "PrePush", "MergeCandidate", "Full")]
  [string]$Mode = "PrePush",
  [string]$ErpRoot = "",
  [string]$PosRoot = "",
  [int]$CommandTimeoutSeconds = 600,
  [switch]$AllowDirtyBaseline,
  [switch]$AllowCompanionDirty,
  [switch]$IgnoreRegistryBlockersForPush,
  [string]$SimulateFailureCheck = "",
  [ValidateSet("", "ERP", "POS")][string]$InitiatorRepo = "POS",
  [string]$BaseSha = "",
  [string]$TargetSha = "",
  [string[]]$ChangedFiles = @(),
  [ValidateSet("Auto", "GovernanceOnly", "ErpOnly", "PosOnly", "CrossApp")][string]$Scope = "Auto"
)

if ([string]::IsNullOrWhiteSpace($PosRoot)) {
  $PosRoot = Split-Path -Parent $PSScriptRoot
}
if ([string]::IsNullOrWhiteSpace($ErpRoot)) {
  if (-not [string]::IsNullOrWhiteSpace($env:ZERPAI_ERP_DIR) -and (Test-Path $env:ZERPAI_ERP_DIR)) {
    $ErpRoot = $env:ZERPAI_ERP_DIR
  } else {
    $parent1 = Split-Path -Parent $PosRoot
    $parent2 = Split-Path -Parent $parent1
    foreach ($cand in @((Join-Path $parent1 "zerpai-new"), (Join-Path $parent2 "zerpai-new"))) {
      if (Test-Path (Join-Path $cand "scripts\quality-gate.ps1")) {
        $ErpRoot = $cand
        break
      }
    }
  }
}

$centralGate = if ($ErpRoot) { Join-Path $ErpRoot "scripts\quality-gate.ps1" } else { "" }
if (-not $centralGate -or -not (Test-Path $centralGate)) {
  Write-Error "Centralized quality gate not found. Set ZERPAI_ERP_DIR or pass -ErpRoot. Failing closed."
  exit 1
}

& $centralGate `
  -Mode $Mode `
  -ErpRoot $ErpRoot `
  -PosRoot $PosRoot `
  -CommandTimeoutSeconds $CommandTimeoutSeconds `
  -AllowDirtyBaseline:$AllowDirtyBaseline `
  -AllowCompanionDirty:$AllowCompanionDirty `
  -IgnoreRegistryBlockersForPush:$IgnoreRegistryBlockersForPush `
  -SimulateFailureCheck $SimulateFailureCheck `
  -InitiatorRepo $InitiatorRepo `
  -BaseSha $BaseSha `
  -TargetSha $TargetSha `
  -ChangedFiles $ChangedFiles `
  -Scope $Scope
exit $LASTEXITCODE
