[CmdletBinding(SupportsShouldProcess)]
param([Parameter(Mandatory)][string]$RepoRoot,[switch]$DeveloperConfirmed,[switch]$RestoreLegacyPath)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'
if(-not $DeveloperConfirmed){throw 'BLOCKED: developer confirmation required'}
$repo=Resolve-GovernanceRepo $RepoRoot 'Repository'
if(-not (Test-GovernanceAuthorizedRemote $repo)){throw 'BLOCKED: unauthorized repository'}
$hookDir=Join-Path (Join-Path (Get-GovernanceDataRoot) (Get-GovernanceRepoKey $repo)) 'hooks'
$statePath=Join-Path $hookDir 'state.json'
if(-not(Test-Path -LiteralPath $statePath -PathType Leaf)){throw 'BLOCKED: no recorded skill hook state'}
$state=Get-Content -Raw -LiteralPath $statePath|ConvertFrom-Json
if($state.repoRoot -cne $repo.Root){throw 'BLOCKED: saved hook state belongs to another checkout'}
$settings=Get-GovernanceHookConfig $repo
if($settings.Effective.Count -ne 1 -or $settings.Local.Count -ne 1 -or $settings.Effective[0] -cne $hookDir -or $settings.Local[0] -cne $hookDir){throw 'BLOCKED: active/effective hooks differ; nothing changed'}
if($state.previousHooksPath -and -not $RestoreLegacyPath){throw 'BLOCKED: explicitly inspect and confirm the saved legacy hook path before restoration'}
if(-not $PSCmdlet.ShouldProcess($repo.Root,'Restore saved repository-local hook configuration')){return}
if($state.previousHooksPath){
 & git -C $repo.Root config --local --fixed-value --replace-all core.hooksPath $state.previousHooksPath $hookDir
}else{
 & git -C $repo.Root config --local --fixed-value --unset-all core.hooksPath $hookDir
}
if($LASTEXITCODE -ne 0){throw 'BLOCKED: local hook configuration not restored; preserve state and reconcile'}
Write-Output 'Restored saved repository-local hook setting. Hook files and state retained for review.'
