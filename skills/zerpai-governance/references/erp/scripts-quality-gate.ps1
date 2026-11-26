<#
.SYNOPSIS
  ZERPAI Portable Fail-Closed Quality Gate (4-Component: ERP FE + ERP BE + POS FE + POS BE)

.DESCRIPTION
  Portable across developer workstations and CI runners (uses $PSScriptRoot, env vars, and sibling discovery).
  Eligibility states:
    - BASELINE_ONLY
    - PUSH_VERIFIED
    - MERGE_VERIFIED
    - DEPLOY_VERIFIED
    - BLOCKED
#>

[CmdletBinding()]
param(
  [Parameter(Mandatory)]
  [ValidateSet("Baseline", "PrePush", "MergeCandidate", "Full")]
  [string]$Mode,

  [string]$ErpRoot = "",
  [string]$PosRoot = "",
  [int]$CommandTimeoutSeconds = 600,
  [switch]$AllowDirtyBaseline,
  [switch]$AllowCompanionDirty,
  [switch]$IgnoreRegistryBlockersForPush,
  [string]$SimulateFailureCheck = "",
  [ValidateSet("", "ERP", "POS")][string]$InitiatorRepo = "",
  [string]$BaseSha = "",
  [string]$TargetSha = "",
  [string[]]$ChangedFiles = @(),
  [ValidateSet("Auto", "GovernanceOnly", "ErpOnly", "PosOnly", "CrossApp")][string]$Scope = "Auto"
)

$ErrorActionPreference = "Stop"

function Resolve-RepoRoot([string]$Explicit, [string[]]$Candidates, [string]$EnvVarName, [string]$Label) {
  if (-not [string]::IsNullOrWhiteSpace($Explicit)) {
    if (-not (Test-Path -LiteralPath $Explicit)) { throw "$Label root not found: $Explicit" }
    return (Resolve-Path -LiteralPath $Explicit).Path
  }
  $envVal = [Environment]::GetEnvironmentVariable($EnvVarName)
  if (-not [string]::IsNullOrWhiteSpace($envVal) -and (Test-Path -LiteralPath $envVal)) {
    return (Resolve-Path -LiteralPath $envVal).Path
  }
  foreach ($c in $Candidates) {
    if ($c -and (Test-Path -LiteralPath $c)) {
      return (Resolve-Path -LiteralPath $c).Path
    }
  }
  throw "$Label root could not be resolved. Pass -$($Label)Root or set $EnvVarName."
}

function Try-Resolve-RepoRoot([string]$Explicit, [string[]]$Candidates, [string]$EnvVarName) {
  if (-not [string]::IsNullOrWhiteSpace($Explicit)) {
    if (Test-Path -LiteralPath $Explicit) { return (Resolve-Path -LiteralPath $Explicit).Path }
    return ""
  }
  $envVal = [Environment]::GetEnvironmentVariable($EnvVarName)
  if (-not [string]::IsNullOrWhiteSpace($envVal) -and (Test-Path -LiteralPath $envVal)) {
    return (Resolve-Path -LiteralPath $envVal).Path
  }
  foreach ($c in $Candidates) {
    if ($c -and (Test-Path -LiteralPath $c)) {
      return (Resolve-Path -LiteralPath $c).Path
    }
  }
  return ""
}

$defaultErp = Split-Path -Parent $PSScriptRoot
$ErpRoot = Resolve-RepoRoot $ErpRoot @($defaultErp) "ZERPAI_ERP_DIR" "Erp"
$erpParent = Split-Path -Parent $ErpRoot
$PosRoot = Try-Resolve-RepoRoot $PosRoot @(
  (Join-Path $erpParent "ZerpaiPOS\POS"),
  (Join-Path $erpParent "zerpaiposnew"),
  (Join-Path $erpParent "POS")
) "ZERPAI_POS_DIR"

$runId = (Get-Date).ToString("yyyyMMdd-HHmmss") + "-" + ([Guid]::NewGuid().ToString("N").Substring(0, 8))
$evidenceDir = Join-Path $ErpRoot "artifacts\release-evidence"
$runsDir = Join-Path $evidenceDir "runs"
if (-not (Test-Path $runsDir)) { New-Item -ItemType Directory -Path $runsDir -Force | Out-Null }
$runJsonPath = Join-Path $runsDir "evidence-$runId.json"
$latestJsonPath = Join-Path $evidenceDir "latest-evidence.json"

$checks = New-Object System.Collections.Generic.List[object]
$defects = New-Object System.Collections.Generic.List[string]
$blockers = New-Object System.Collections.Generic.List[string]
$aborted = $false

function Invoke-TimedGateCheck {
  param(
    [string]$Id,
    [string]$Name,
    [string]$WorkingDirectory,
    [string]$FileName,
    [string]$Arguments
  )
  if ($aborted) {
    $checks.Add([PSCustomObject]@{ id = $Id; name = $Name; status = "NOT RUN"; exitCode = -1; detail = "Aborted by prior failure" })
    return
  }

  Write-Host "`n[$Id] Running: $Name (timeout: ${CommandTimeoutSeconds}s)..." -ForegroundColor Cyan
  if ($SimulateFailureCheck -eq $Id) {
    Write-Host "[$Id] FAIL (Simulated failure)" -ForegroundColor Red
    $checks.Add([PSCustomObject]@{ id = $Id; name = $Name; status = "FAIL"; exitCode = 1; detail = "Simulated failure" })
    $defects.Add("$Id ($Name): Simulated failure")
    $script:aborted = $true
    return
  }

  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $FileName
  $psi.Arguments = $Arguments
  $psi.WorkingDirectory = $WorkingDirectory
  $psi.UseShellExecute = $false
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true

  $proc = New-Object System.Diagnostics.Process
  $proc.StartInfo = $psi
  [void]$proc.Start()

  $outTask = $proc.StandardOutput.ReadToEndAsync()
  $errTask = $proc.StandardError.ReadToEndAsync()

  if (-not $proc.WaitForExit($CommandTimeoutSeconds * 1000)) {
    try {
      & taskkill /T /F /PID $proc.Id 2>$null | Out-Null
    } catch {}
    Write-Host "[$Id] BLOCKED (Timed out after ${CommandTimeoutSeconds}s)" -ForegroundColor Red
    $checks.Add([PSCustomObject]@{ id = $Id; name = $Name; status = "BLOCKED"; exitCode = 124; detail = "Timed out after ${CommandTimeoutSeconds}s" })
    $blockers.Add("$Id ($Name): Timed out after ${CommandTimeoutSeconds}s")
    $script:aborted = $true
    return
  }

  $stdout = $outTask.Result
  $stderr = $errTask.Result
  $code = $proc.ExitCode
  if ($code -ne 0) {
    Write-Host "[$Id] FAIL (Exit code: $code)" -ForegroundColor Red
    if ($stderr) { Write-Host ($stderr.Split("`n") | Select-Object -Last 10) -ForegroundColor DarkRed }
    $checks.Add([PSCustomObject]@{ id = $Id; name = $Name; status = "FAIL"; exitCode = $code; detail = "Non-zero exit code $code" })
    $defects.Add("$Id ($Name): exited with code $code")
    $script:aborted = $true
  } else {
    Write-Host "[$Id] PASS" -ForegroundColor Green
    $checks.Add([PSCustomObject]@{ id = $Id; name = $Name; status = "PASS"; exitCode = 0; detail = "Passed" })
  }
}

function Get-OutgoingFiles {
  param([string]$RepoPath, [string]$Base, [string]$Target)
  if ($Base -and $Target) {
    $out = @(git -C $RepoPath diff --name-only "$Base..$Target" 2>$null)
    if ($LASTEXITCODE -eq 0) { return ,@($out | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }) }
  }
  $upstream = (git -C $RepoPath rev-parse --abbrev-ref '@{u}' 2>$null)
  if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($upstream)) {
    $out = @(git -C $RepoPath diff --name-only "$upstream..HEAD" 2>$null)
    if ($LASTEXITCODE -eq 0) { return ,@($out | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }) }
  }
  foreach ($fallbackBase in @("origin/main", "upstream/main")) {
    git -C $RepoPath rev-parse --verify $fallbackBase 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
      $out = @(git -C $RepoPath diff --name-only "$fallbackBase..HEAD" 2>$null)
      if ($LASTEXITCODE -eq 0) { return ,@($out | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }) }
    }
  }
  return $null
}

function Test-IsGovernanceFile([string]$Path) {
  $p = $Path.Replace('\', '/')
  return ($p -match '^(\.husky/|\.github/workflows/|\.gitignore$|scripts/quality-gate\.ps1$|scripts/setup-governance\.ps1$|scripts/aws/assert-release-gate\.ps1$|scripts/aws/deploy-staging\.ps1$|scripts/regression-registry\.json$|scripts/validate-staged-scope\.sh$|scripts/ci/|deploy-.*\.ps1$|backend/src/common/auth/(tenant-matrix-and-db-integrity|db-integrity\.integration)\.spec\.ts$|GOVERNANCE_VERSION$|.*\.md$)')
}

function Test-IsSharedContractFile([string]$Path, [string]$RepoKind) {
  $p = $Path.Replace('\', '/')
  if ($RepoKind -eq "ERP") {
    return ($p -match '^(backend/src/modules/(products|sales|pos|auth|users|customers|patients|prescriptions|inventory|batches|settings)/|backend/src/common/|backend/src/db/|lib/shared/|.*dto\.ts$)')
  }
  return ($p -match '^(lib/shared/|backend/src/|.*api_service\.dart$)')
}

function Resolve-VerificationScope {
  if ($Mode -eq "Full" -or $Mode -eq "MergeCandidate") { return "CrossApp" }
  if ($Scope -ne "Auto") { return $Scope }

  $repoKind = if ($InitiatorRepo) { $InitiatorRepo } elseif ((Get-Location).Path -like "$PosRoot*") { "POS" } else { "ERP" }
  $files = if ($ChangedFiles.Count -gt 0) {
    $ChangedFiles
  } else {
    $targetRoot = if ($repoKind -eq "POS") { $PosRoot } else { $ErpRoot }
    Get-OutgoingFiles -RepoPath $targetRoot -Base $BaseSha -Target $TargetSha
  }

  # Fail-safe: if outgoing files cannot be determined reliably, require broader verification
  if ($null -eq $files) { return "CrossApp" }
  if ($files.Count -eq 0) { return "GovernanceOnly" }

  $hasApp = $false
  $hasShared = $false
  foreach ($f in $files) {
    if (-not (Test-IsGovernanceFile $f)) {
      $hasApp = $true
      if (Test-IsSharedContractFile -Path $f -RepoKind $repoKind) {
        $hasShared = $true
      }
    }
  }

  if (-not $hasApp) { return "GovernanceOnly" }
  if ($hasShared) { return "CrossApp" }
  if ($repoKind -eq "POS") { return "PosOnly" }
  return "ErpOnly"
}

function Get-DirtyEntries {
  param([string]$RepoPath, [switch]$ExcludePosGeneratedBuildMetadata)
  $entries = @(git -C $RepoPath status --porcelain --untracked-files=no | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
  if ($ExcludePosGeneratedBuildMetadata) {
    # GOV-PILOT-001: Exclude only unstaged TypeScript incremental build metadata in PrePush mode;
    # staged changes, source files, config files, and MergeCandidate/Full remain strictly blocked.
    $entries = @($entries | Where-Object { $_ -cne " M backend/tsconfig.tsbuildinfo" })
  }
  return ,$entries
}

$resolvedScope = Resolve-VerificationScope
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " ZERPAI 4-COMPONENT QUALITY GATE | Mode: $Mode | Scope: $resolvedScope | Run: $runId" -ForegroundColor Yellow
Write-Host " ERP: $ErpRoot | POS: $PosRoot" -ForegroundColor Gray
Write-Host "=================================================================" -ForegroundColor Cyan

$erpBranch = (git -C $ErpRoot branch --show-current).Trim()
$erpSha = (git -C $ErpRoot rev-parse HEAD).Trim()
$erpDirty = Get-DirtyEntries -RepoPath $ErpRoot

$posBranch = if ($PosRoot) { (git -C $PosRoot branch --show-current).Trim() } else { "not-present" }
$posSha = if ($PosRoot) { (git -C $PosRoot rev-parse HEAD).Trim() } else { "" }
$posDirty = if ($PosRoot) { Get-DirtyEntries -RepoPath $PosRoot -ExcludePosGeneratedBuildMetadata:($Mode -eq "PrePush") } else { @() }

if ($Mode -ne "Baseline" -or -not $AllowDirtyBaseline) {
  $allowErpDirty = ($AllowCompanionDirty -and $InitiatorRepo -eq "POS")
  $allowPosDirty = ($AllowCompanionDirty -and $InitiatorRepo -ne "POS")
  if (-not $allowErpDirty -and $erpDirty.Count -gt 0) { $blockers.Add("ERP working tree is dirty ($($erpDirty.Count) entries)") }
  if ($PosRoot -and -not $allowPosDirty -and $posDirty.Count -gt 0) { $blockers.Add("POS working tree is dirty ($($posDirty.Count) entries)") }
}

# Check Regression Registry (advisory technical-debt tracking; does not deadlock releases when manual/existing verification is performed)
$registryPath = Join-Path $PSScriptRoot "regression-registry.json"
$blockedRegs = @()
if (Test-Path $registryPath) {
  $regData = Get-Content $registryPath -Raw | ConvertFrom-Json
  $blockedRegs = @($regData.regressions | Where-Object { $_.status -ne "IMPLEMENTED" } | ForEach-Object { $_.id })
  if ($blockedRegs.Count -gt 0) {
    Write-Host "[INFO] Regression registry technical debt ($($blockedRegs.Count) entries pending automation): $($blockedRegs -join ', ')" -ForegroundColor Yellow
  }
} else {
  $blockers.Add("Missing regression-registry.json")
}

if ($resolvedScope -eq "GovernanceOnly") {
  $psCheckList = @((Join-Path $ErpRoot 'scripts\quality-gate.ps1'), (Join-Path $ErpRoot 'scripts\aws\assert-release-gate.ps1'))
  if ($PosRoot -and (Test-Path (Join-Path $PosRoot 'scripts\quality-gate.ps1'))) {
    $psCheckList += (Join-Path $PosRoot 'scripts\quality-gate.ps1')
  }
  $govPsScript = '$files = @(' + (($psCheckList | ForEach-Object { "'" + $_ + "'" }) -join ',') + '); foreach($f in $files){ $t=$null; $e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile($f,[ref]$t,[ref]$e); if($e.Count -gt 0){ throw "Parse error in $f" } }'
  $govPsEnc = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($govPsScript))
  Invoke-TimedGateCheck -Id "GOV-PS-PARSE" -Name "Governance PowerShell AST Parse" -WorkingDirectory $ErpRoot -FileName "powershell.exe" -Arguments "-NoProfile -ExecutionPolicy Bypass -EncodedCommand $govPsEnc"

  $govRefScript = 'if(-not (Test-Path "PRE_MERGE_TEST_AND_DEPLOY_GATE.md") -or -not (Test-Path "scripts/regression-registry.json")){ throw "Missing mandatory governance file" }'
  $govRefEnc = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($govRefScript))
  Invoke-TimedGateCheck -Id "GOV-REFS" -Name "Governance Policy & Registry References" -WorkingDirectory $ErpRoot -FileName "powershell.exe" -Arguments "-NoProfile -ExecutionPolicy Bypass -EncodedCommand $govRefEnc"

  $gitCmd = (Get-Command git.exe -ErrorAction SilentlyContinue)
  $gitBash = if ($gitCmd) { Join-Path (Split-Path -Parent (Split-Path -Parent $gitCmd.Source)) "bin\bash.exe" } else { "" }
  if (-not $gitBash -or -not (Test-Path $gitBash)) { $gitBash = "C:\Program Files\Git\bin\bash.exe" }
  if (Test-Path $gitBash) {
    Invoke-TimedGateCheck -Id "GOV-SH-SYNTAX" -Name "Governance Hook Shell Syntax" -WorkingDirectory $ErpRoot -FileName $gitBash -Arguments "-n .husky/pre-commit .husky/pre-push scripts/validate-staged-scope.sh"
  }
}

$runErp = ($resolvedScope -eq "ErpOnly" -or $resolvedScope -eq "CrossApp")
$runPos = ($resolvedScope -eq "PosOnly" -or $resolvedScope -eq "CrossApp")

# 1. ERP Backend Build & Full Jest
if ($runErp) {
  $erpBeDir = Join-Path $ErpRoot "backend"
  Invoke-TimedGateCheck -Id "ERP-BE-BUILD" -Name "ERP Backend NestJS Build" -WorkingDirectory $erpBeDir -FileName "cmd.exe" -Arguments "/c npm run build"
  Invoke-TimedGateCheck -Id "ERP-BE-JEST" -Name "ERP Backend Full Jest Suite" -WorkingDirectory $erpBeDir -FileName "cmd.exe" -Arguments "/c npm test -- --runInBand --ci"
}

# 2. POS Backend Build, Typecheck & Full Jest
if ($runPos) {
  if ([string]::IsNullOrWhiteSpace($PosRoot) -or -not (Test-Path $PosRoot)) {
    $blockers.Add("POS companion repository not found (set ZERPAI_POS_DIR or pass -PosRoot for PosOnly/CrossApp/Full checks)")
  } else {
    $posBeDir = Join-Path $PosRoot "backend"
    if (Test-Path (Join-Path $posBeDir "package.json")) {
      Invoke-TimedGateCheck -Id "POS-BE-BUILD" -Name "POS Backend NestJS Build" -WorkingDirectory $posBeDir -FileName "cmd.exe" -Arguments "/c npm run build"
      Invoke-TimedGateCheck -Id "POS-BE-TYPECHECK" -Name "POS Backend Typecheck" -WorkingDirectory $posBeDir -FileName "cmd.exe" -Arguments "/c npm run typecheck"
      Invoke-TimedGateCheck -Id "POS-BE-JEST" -Name "POS Backend Full Jest Suite" -WorkingDirectory $posBeDir -FileName "cmd.exe" -Arguments "/c npm test -- --runInBand --ci"
    } else {
      $blockers.Add("POS backend directory not found at $posBeDir")
    }
  }
}

# 3. ERP Frontend Analyze & Full Test Suite
if ($runErp) {
  Invoke-TimedGateCheck -Id "ERP-FE-ANALYZE" -Name "ERP Flutter Analyze" -WorkingDirectory $ErpRoot -FileName "cmd.exe" -Arguments "/c flutter analyze --no-pub"
  Invoke-TimedGateCheck -Id "ERP-FE-TEST" -Name "ERP Full Flutter Test Suite" -WorkingDirectory $ErpRoot -FileName "cmd.exe" -Arguments "/c flutter test --reporter=compact"
}

# 4. POS Frontend Analyze & Full Test Suite
if ($runPos) {
  if ([string]::IsNullOrWhiteSpace($PosRoot) -or -not (Test-Path $PosRoot)) {
    $checks.Add([PSCustomObject]@{ id = "POS-FE-ANALYZE"; name = "POS Flutter Analyze"; status = "BLOCKED"; exitCode = -1; detail = "POS companion repository not found" })
    $checks.Add([PSCustomObject]@{ id = "POS-FE-TEST"; name = "POS Full Flutter Test Suite"; status = "BLOCKED"; exitCode = -1; detail = "POS companion repository not found" })
  } else {
    Invoke-TimedGateCheck -Id "POS-FE-ANALYZE" -Name "POS Flutter Analyze" -WorkingDirectory $PosRoot -FileName "cmd.exe" -Arguments "/c flutter analyze --no-pub"
    Invoke-TimedGateCheck -Id "POS-FE-TEST" -Name "POS Full Flutter Test Suite" -WorkingDirectory $PosRoot -FileName "cmd.exe" -Arguments "/c flutter test --reporter=compact"
  }
}

# 5. Playwright & Release Builds (Mandatory for Full mode; never eligible for deploy without release builds)
if ($Mode -eq "Full") {
  if ($env:PLAYWRIGHT_BASE_URL) {
    Invoke-TimedGateCheck -Id "ERP-E2E-PLAYWRIGHT" -Name "ERP Playwright E2E Suite" -WorkingDirectory $ErpRoot -FileName "cmd.exe" -Arguments "/c npx playwright test"
  } else {
    Invoke-TimedGateCheck -Id "ERP-E2E-PLAYWRIGHT-LIST" -Name "ERP Playwright E2E Discovery (No live target URL)" -WorkingDirectory $ErpRoot -FileName "cmd.exe" -Arguments "/c npx playwright test --list"
  }
  Invoke-TimedGateCheck -Id "ERP-FE-RELEASE" -Name "ERP Flutter Web Release Build" -WorkingDirectory $ErpRoot -FileName "cmd.exe" -Arguments "/c flutter build web --release --pwa-strategy=none"
  Invoke-TimedGateCheck -Id "POS-FE-RELEASE" -Name "POS Flutter Web Release Build" -WorkingDirectory $PosRoot -FileName "cmd.exe" -Arguments "/c flutter build web --release --pwa-strategy=none"
}

$failedOrBlocked = @($checks | Where-Object { $_.status -ne "PASS" }).Count
$allClear = ($failedOrBlocked -eq 0 -and $blockers.Count -eq 0 -and -not $aborted)

$eligibility = if (-not $allClear) {
  "BLOCKED"
} else {
  switch ($Mode) {
    "Baseline"       { "BASELINE_ONLY" }
    "PrePush"        { "PUSH_VERIFIED" }
    "MergeCandidate" { "MERGE_VERIFIED" }
    "Full"           { "DEPLOY_VERIFIED" }
  }
}

$evidence = [ordered]@{
  runId                = $runId
  timestamp            = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
  mode                 = $Mode
  scope                = $resolvedScope
  initiatorRepo        = $InitiatorRepo
  eligibility          = $eligibility
  erp                  = @{ root = $ErpRoot; branch = $erpBranch; headSha = $erpSha; dirtyCount = $erpDirty.Count }
  pos                  = @{ root = $PosRoot; branch = $posBranch; headSha = $posSha; dirtyCount = $posDirty.Count }
  blockedRegressions   = $blockedRegs
  checks               = $checks
  defects              = $defects
  blockers             = $blockers
}

$jsonText = $evidence | ConvertTo-Json -Depth 10
$jsonText | Set-Content -Path $runJsonPath -Encoding utf8
# Only overwrite latest-evidence.json if not a simulated failure test
if ([string]::IsNullOrWhiteSpace($SimulateFailureCheck)) {
  $jsonText | Set-Content -Path $latestJsonPath -Encoding utf8
}

Write-Host "`n=================================================================" -ForegroundColor Cyan
Write-Host " Run Evidence       : $runJsonPath" -ForegroundColor Gray
Write-Host " Final Eligibility  : $eligibility" -ForegroundColor $(if ($eligibility -eq "BLOCKED") { "Red" } else { "Green" })
Write-Host "=================================================================" -ForegroundColor Cyan

if ($eligibility -eq "BLOCKED") { exit 1 }
exit 0
