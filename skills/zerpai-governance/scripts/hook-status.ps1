[CmdletBinding()]param([Parameter(Mandatory)][string]$RepoRoot)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'
$repo=Resolve-GovernanceRepo $RepoRoot 'Repository'
if(-not (Test-GovernanceAuthorizedRemote $repo)){throw 'BLOCKED: unauthorized repository'}
$settings=Get-GovernanceHookConfig $repo
$expected=Join-Path (Join-Path (Get-GovernanceDataRoot) (Get-GovernanceRepoKey $repo)) 'hooks'
[pscustomobject]@{Repository=$repo.Root;EffectiveHooksPath=$settings.Effective;LocalHooksPath=$settings.Local;DefaultHooksPath=$settings.DefaultPath;DefaultCustomCount=$settings.DefaultCustomCount;ExpectedSkillPath=$expected;Installed=($settings.Effective.Count -eq 1 -and $settings.Local.Count -eq 1 -and $settings.Effective[0] -ceq $expected -and $settings.Local[0] -ceq $expected);StatePresent=(Test-Path -LiteralPath (Join-Path $expected 'state.json'))}|Format-List
