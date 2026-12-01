[CmdletBinding()]param([Parameter(Mandatory)][string]$Hook,[Parameter(Mandatory)][string]$RepoRoot,[string]$Args='')
$state=Get-Content (Join-Path $PSScriptRoot 'state.json') -Raw|ConvertFrom-Json
$script=Join-Path $state.skillRoot 'scripts'
switch($Hook){
 'pre-commit' { & (Join-Path $script 'validate-staged-scope.ps1') -RepoRoot $RepoRoot; exit $LASTEXITCODE }
 'commit-msg' { & (Join-Path $script 'validate-commit-message.ps1') -MessageFile $Args; exit $LASTEXITCODE }
 'pre-push' { & (Join-Path $script 'quality-gate.ps1') -Mode PrePush -ErpRoot $(if($env:ZERPAI_ERP_DIR){$env:ZERPAI_ERP_DIR}else{$RepoRoot}) -AllowDirtyBaseline; exit $LASTEXITCODE }
}
