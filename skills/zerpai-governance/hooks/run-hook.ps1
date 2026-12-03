[CmdletBinding()]param([Parameter(Mandatory)][string]$Hook,[Parameter(Mandatory)][string]$RepoRoot,[string]$Args='')
$state=Get-Content (Join-Path $PSScriptRoot 'state.json') -Raw|ConvertFrom-Json
$script=Join-Path $state.skillRoot 'scripts'
if($Hook -eq 'pre-push'){$head=(git -C $RepoRoot rev-parse HEAD).Trim();$seen=$false;while($line=[Console]::In.ReadLine()){if(-not $line.Trim()){continue};$parts=$line -split '\s+';if($parts.Count -ne 4 -or $parts[1] -ne $head){Write-Error 'BLOCKED: outgoing ref is not the verified HEAD';exit 1};$seen=$true};if(-not $seen){Write-Error 'BLOCKED: no outgoing refs supplied';exit 1}}
if($env:ZERPAI_CHANGE_SCOPE_ENFORCE -eq '1' -and $Hook -in 'pre-commit','pre-push'){
 if(-not $env:ZERPAI_CHANGE_SCOPE_PATH){Write-Error 'BLOCKED: ZERPAI_CHANGE_SCOPE_PATH is required';exit 1}
 & (Join-Path $script 'validate-change-scope.ps1') -RepoRoot $RepoRoot -ScopePath $env:ZERPAI_CHANGE_SCOPE_PATH
 if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
}
switch($Hook){
 'pre-commit' { & (Join-Path $script 'validate-staged-scope.ps1') -RepoRoot $RepoRoot; exit $LASTEXITCODE }
 'commit-msg' { & (Join-Path $script 'validate-commit-message.ps1') -MessageFile $Args; exit $LASTEXITCODE }
 'pre-push' { $remote=(git -C $RepoRoot config --get remote.origin.url);if($remote -match '(?i)^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)ZABNIX/zerpai-new(?:\.git)?$'){& (Join-Path $script 'quality-gate.ps1') -Mode PrePush -Scope ErpOnly -ErpRoot $RepoRoot} elseif($remote -match '(?i)^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)ZABNIX/zerpaiposnew(?:\.git)?$'){& (Join-Path $script 'quality-gate.ps1') -Mode PrePush -Scope PosOnly -PosRoot $RepoRoot}else{Write-Error 'BLOCKED: unrecognized repository remote';exit 1};exit $LASTEXITCODE }
}
