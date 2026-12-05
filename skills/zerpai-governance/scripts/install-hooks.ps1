[CmdletBinding(SupportsShouldProcess)]
param([Parameter(Mandatory)][string]$RepoRoot,[switch]$DeveloperConfirmed,[switch]$ReplaceExisting)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'
if(-not $DeveloperConfirmed){throw 'BLOCKED: developer must run and explicitly confirm optional hook installation'}
if($ReplaceExisting){throw 'BLOCKED: replacing existing effective hooks is no longer supported; preserve and integrate them separately'}
$repo=Resolve-GovernanceRepo $RepoRoot 'Repository'
if(-not (Test-GovernanceAuthorizedRemote $repo)){throw 'BLOCKED: unauthorized repository'}
$settings=Get-GovernanceHookConfig $repo
$data=Join-Path (Get-GovernanceDataRoot) (Get-GovernanceRepoKey $repo)
$hookDir=Join-Path $data 'hooks'
if($settings.Effective.Count -or $settings.Local.Count){throw 'BLOCKED: existing effective Git hook configuration preserved; no override or automatic refresh'}
if($settings.DefaultCustomCount){throw 'BLOCKED: existing default Git hooks preserved'}
if(Test-Path -LiteralPath $hookDir){throw 'BLOCKED: previous hook data exists; preserve it and reconcile with developer before reinstalling'}
if(-not $PSCmdlet.ShouldProcess($repo.Root,'Install optional repository-local governance hooks')){return}
New-Item -ItemType Directory -Path $hookDir -ErrorAction Stop|Out-Null
Copy-Item -Path (Join-Path (Split-Path $PSScriptRoot) 'hooks/*') -Destination $hookDir -ErrorAction Stop
$state=@{schema=1;skillRoot=(Split-Path $PSScriptRoot);previousHooksPath='';installedAt=(Get-Date).ToString('o');repoRoot=$repo.Root}|ConvertTo-Json
$statePath=Join-Path $hookDir 'state.json'
$stream=[IO.File]::Open($statePath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try{$bytes=[Text.UTF8Encoding]::new($false).GetBytes($state);$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
# Recheck immediately before changing repository-local configuration. No automatic overwrite.
$settings=Get-GovernanceHookConfig $repo
if($settings.Effective.Count -or $settings.Local.Count -or $settings.DefaultCustomCount){throw 'BLOCKED: hook state changed during preparation; preserve all state and reconcile'}
& git -C $repo.Root config --local --add core.hooksPath $hookDir
if($LASTEXITCODE -ne 0){throw 'BLOCKED: Git hook configuration failed; preserve prepared state'}
$settings=Get-GovernanceHookConfig $repo
if($settings.Effective.Count -ne 1 -or $settings.Local.Count -ne 1 -or $settings.Effective[0] -cne $hookDir -or $settings.Local[0] -cne $hookDir){throw 'BLOCKED: concurrent hook configuration detected; preserve all settings and reconcile manually'}
Write-Output "Installed optional hooks outside repository: $hookDir"
