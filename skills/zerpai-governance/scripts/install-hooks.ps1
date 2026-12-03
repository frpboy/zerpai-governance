[CmdletBinding()]param([Parameter(Mandatory)][string]$RepoRoot,[switch]$ReplaceExisting)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1');$ErrorActionPreference='Stop';$repo=Resolve-GovernanceRepo $RepoRoot 'Repository';$current=((git -C $repo.Root config --local --get core.hooksPath 2>$null) -join '').Trim();$data=Get-GovernanceRepoDataDir $repo;$hookDir=Join-Path $data 'hooks'
if($current -and $current -ne $hookDir -and -not $ReplaceExisting){throw "BLOCKED: custom repository-local core.hooksPath '$current' is preserved. Re-run with -ReplaceExisting after review."}
if($current -eq $hookDir){$saved=Join-Path $hookDir 'state.json';if(-not (Test-Path $saved)){throw 'BLOCKED: existing hook state missing'};$current=(Get-Content -Raw $saved|ConvertFrom-Json).previousHooksPath}
New-Item -ItemType Directory -Force -Path $hookDir|Out-Null;Copy-Item (Join-Path (Split-Path $PSScriptRoot) 'hooks\\*') $hookDir -Force
$state=@{schema=1;skillRoot=(Split-Path $PSScriptRoot);previousHooksPath=$current;installedAt=(Get-Date).ToString('o');repoRoot=$repo.Root}|ConvertTo-Json;Set-Content (Join-Path $hookDir 'state.json') $state -Encoding utf8
git -C $repo.Root config --local core.hooksPath $hookDir;if($LASTEXITCODE){throw 'Failed to set repository-local core.hooksPath'};Write-Output "Installed hooks outside repository: $hookDir"
