[CmdletBinding()] param(
 [Parameter(Mandatory)][ValidateSet('Baseline','PrePush','MergeCandidate','Full')][string]$Mode,
 [string]$ErpRoot='',[string]$PosRoot='',
 [ValidateSet('Auto','GovernanceOnly','ErpOnly','PosOnly','CrossApp')][string]$Scope='Auto',
 [string[]]$ChangedFiles=@(),[string]$BaseSha='',[string]$TargetSha='',[switch]$AllowDirtyBaseline,
 [string]$SimulateFailureCheck='',[int]$CommandTimeoutSeconds=600
)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'; $checks=@(); $blockers=@()
try {$erp=Find-GovernanceRepo $ErpRoot 'ZERPAI_ERP_DIR' 'ERP'}catch{$erp=$null;$blockers+=$_.Exception.Message}
try {$pos=Find-GovernanceRepo $PosRoot 'ZERPAI_POS_DIR' 'POS'}catch{$pos=$null;$blockers+=$_.Exception.Message}
if($Scope -eq 'Auto') { if($Mode -in 'MergeCandidate','Full'){$Scope='CrossApp'} elseif($ChangedFiles -match '(^|/)(backend/src|lib/shared)/'){$Scope='CrossApp'} elseif($pos -and -not $erp){$Scope='PosOnly'} elseif($erp){$Scope='ErpOnly'} else {$Scope='GovernanceOnly'} }
$needsErp=$Scope -in 'ErpOnly','CrossApp'; $needsPos=$Scope -in 'PosOnly','CrossApp'
if($Scope -eq 'CrossApp' -and (-not $erp -or -not $pos)){$blockers+='CrossApp verification requires both ERP and POS roots'}
if($needsErp -and -not $erp){$blockers+='ERP root is required for selected scope'}
if($needsPos -and -not $pos){$blockers+='POS root is required for selected scope'}
foreach($repo in @($erp,$pos)|Where-Object {$_}) { if(-not(Test-GovernanceAuthorizedRemote $repo)){$blockers+="$($repo.Label) remote is not an authorized ZERPAI remote"}; if($repo.DirtyCount -gt 0 -and -not($Mode -eq 'Baseline' -and $AllowDirtyBaseline)){$blockers+="$($repo.Label) working tree is dirty"} }
function Add-Check($Id,$Status,$Detail,[int]$ExitCode=0){$script:checks += [pscustomobject]@{id=$Id;status=$Status;exitCode=$ExitCode;detail=$Detail}}
function Invoke-GateCommand($Id,$Repo,$Command) {
 if($SimulateFailureCheck -eq $Id){Add-Check $Id 'FAIL' 'Simulated failure' 1;return}
 $old=Get-Location; try {Set-Location $Repo.Root; & powershell -NoProfile -Command $Command; $code=$LASTEXITCODE; if($code -eq 0){Add-Check $Id 'PASS' $Command 0}else{Add-Check $Id 'FAIL' $Command $code}} catch {Add-Check $Id 'BLOCKED' $_.Exception.Message -1} finally {Set-Location $old}
}
if($blockers.Count -eq 0) {
 foreach($repo in @($erp,$pos)|Where-Object {$_}) { Add-Check "$($repo.Label)-IDENTITY" 'PASS' "$($repo.Head); dirty=$($repo.DirtyCount)" }
 foreach($repo in @(@($erp,$needsErp),@($pos,$needsPos))) { if($repo[1] -and $repo[0]) { $r=$repo[0]; if(Test-Path (Join-Path $r.Root 'backend/package.json')){Invoke-GateCommand "$($r.Label)-BE-BUILD" $r 'npm run build --prefix backend'}; if(Test-Path (Join-Path $r.Root 'pubspec.yaml')){Invoke-GateCommand "$($r.Label)-FE-ANALYZE" $r 'flutter analyze --no-pub'} } }
 if($Mode -eq 'Full') { foreach($r in @($erp,$pos)|Where-Object {$_}) { $evidence=Join-Path (Get-GovernanceRepoDataDir $r) 'release-evidence.json'; if(Test-Path $evidence){Add-Check "$($r.Label)-RELEASE-EVIDENCE" 'PASS' $evidence}else{Add-Check "$($r.Label)-RELEASE-EVIDENCE" 'BLOCKED' 'No valid skill-local release evidence' -1} } }
}
foreach($b in $blockers){Add-Check 'PREREQUISITE' 'BLOCKED' $b -1}
$status=if(@($checks|Where-Object {$_.status -ne 'PASS'}).Count){'BLOCKED'}else{'VERIFIED'}
$repos=@($erp,$pos)|Where-Object {$_}; $dir=Join-Path (Get-GovernanceDataRoot) 'runs'; New-Item -ItemType Directory -Force -Path $dir|Out-Null
$record=[ordered]@{timestamp=(Get-Date).ToString('o');mode=$Mode;scope=$Scope;status=$status;eligibility=if($Mode -eq 'Full' -and $status -eq 'VERIFIED'){'RELEASE_CANDIDATE'}elseif($status -eq 'VERIFIED'){'VERIFIED'}else{'BLOCKED'};repositories=@($repos|ForEach-Object @{label=$_.Label;root=$_.Root;headSha=$_.Head;branch=$_.Branch;dirtyCount=$_.DirtyCount});checks=$checks}
$file=Join-Path $dir ("run-{0}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss')); $record|ConvertTo-Json -Depth 8|Set-Content -Encoding utf8 $file; Write-Output "Evidence: $file"; $checks|Format-Table -AutoSize
if($status -ne 'VERIFIED'){exit 1};exit 0
