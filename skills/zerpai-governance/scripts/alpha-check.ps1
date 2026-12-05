[CmdletBinding()]
param([switch]$IncludeDisposablePostgres)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
& python -B -m unittest discover -s (Join-Path $root 'tests') -v
if($LASTEXITCODE -ne 0){throw 'BLOCKED: Python acceptance failed'}
& pwsh -NoProfile -File (Join-Path $root 'tests/ChangeScope.Acceptance.Tests.ps1')
if($LASTEXITCODE -ne 0){throw 'BLOCKED: PowerShell acceptance failed'}
if($IncludeDisposablePostgres){
 if($env:ZMIRS_DISPOSABLE_FIXTURE -ne '1' -or -not $env:ZMIRS_REGISTRY_DSN){throw 'BLOCKED: explicitly authorized disposable fixture DB required'}
 & python -B (Join-Path $root 'tests/registry_postgres_fixture.py') -v
 if($LASTEXITCODE -ne 0){throw 'BLOCKED: PostgreSQL fixture tests failed'}
}
[pscustomobject]@{
 status='ALPHA_FIXTURES_PASS_NOT_PRODUCTION_CERTIFIED'
 python='PASS'; powershell='PASS'
 postgres=if($IncludeDisposablePostgres){'PASS'}else{'NOT_RUN'}
 releaseAuthorized=$false; companyWideEnforcement=$false
}|ConvertTo-Json
