<#
.SYNOPSIS
  Fetches read-only governance reference files from the repo's own governance branch into .governance-ref/.
.DESCRIPTION
  Never overwrites tracked workspace files and keeps imported copies outside tracked Git files.
  Prints the source branch and exact commit SHA for auditability.
#>
[CmdletBinding()]
param(
  [string]$RepoRoot = (Get-Location).Path,
  [string]$Remote = "origin",
  [string]$GovernanceBranch = "governance/main",
  [string[]]$Files = @(
    "GOVERNANCE_VERSION",
    "PRE_MERGE_TEST_AND_DEPLOY_GATE.md",
    "ZERPAI_AGENT_BRANCH_POLICY.md",
    "GOVERNANCE_ONBOARDING.md",
    "AI_AGENT_MANDATORY_READS.md"
  )
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path (Join-Path $RepoRoot ".git"))) {
  throw "Not a Git repository: $RepoRoot"
}

git -C $RepoRoot fetch $Remote $GovernanceBranch | Out-Null
$ref = "$Remote/$GovernanceBranch"
$sha = (git -C $RepoRoot rev-parse $ref).Trim()
if (-not $sha) { throw "Could not resolve $ref" }

$outDir = Join-Path $RepoRoot ".governance-ref"
New-Item -ItemType Directory -Path $outDir -Force | Out-Null

Write-Host "Importing governance reference copies from $ref ($sha) -> $outDir" -ForegroundColor Cyan
foreach ($file in $Files) {
  $dest = Join-Path $outDir $file
  $parent = Split-Path -Parent $dest
  if ($parent -and -not (Test-Path $parent)) {
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
  }
  $content = git -C $RepoRoot show "${sha}:${file}" 2>$null
  if ($LASTEXITCODE -eq 0) {
    $content | Set-Content -Path $dest -Encoding UTF8
    Write-Host "  [OK] $file" -ForegroundColor Green
  } else {
    Write-Host "  [SKIP] $file (not present on $ref)" -ForegroundColor Yellow
  }
}
Write-Host "Done. Source: $ref @ $sha (read-only; do not stage or commit .governance-ref/)." -ForegroundColor Cyan
