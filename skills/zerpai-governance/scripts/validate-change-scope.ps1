[CmdletBinding()]
param([Parameter(Mandatory)][string]$RepoRoot,[Parameter(Mandatory)][string]$ScopePath,[switch]$AllowFormattingOnly)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'; $violations=@()
if(-not (Test-Path -LiteralPath $ScopePath)){Write-Error 'BLOCKED_SCOPE_VIOLATION: missing task-scope metadata';exit 1}
try{$scope=Get-Content -Raw -LiteralPath $ScopePath|ConvertFrom-Json}catch{Write-Error "BLOCKED_SCOPE_VIOLATION: invalid task-scope metadata: $($_.Exception.Message)";exit 1}
if($scope.schemaVersion -ne 1 -or -not $scope.startingHead -or -not $scope.authorizedFiles){Write-Error 'BLOCKED_SCOPE_VIOLATION: incomplete task-scope metadata';exit 1}
$repo=Resolve-GovernanceRepo $RepoRoot 'Repository'
if($scope.repository.root -ne $repo.Root -or $scope.branch -ne $repo.Branch){Write-Error 'BLOCKED_SCOPE_VIOLATION: scope repository or branch does not match';exit 1}
if($scope.repository.remote -ne $repo.Remote -or -not (Test-GovernanceAuthorizedRemote $repo)){Write-Error 'BLOCKED_SCOPE_VIOLATION: repository identity changed';exit 1}
if($scope.startingHead -ne $repo.Head){& git -C $repo.Root merge-base --is-ancestor $scope.startingHead $repo.Head;if($LASTEXITCODE -ne 0 -or $scope.baseline.status){Write-Error 'BLOCKED_SCOPE_VIOLATION: cannot safely attribute committed changes to the original baseline';exit 1}}
$bindingProperty=$scope.PSObject.Properties['registryBindingPath']
$binding=if($bindingProperty){[string]$bindingProperty.Value}else{''}
if($env:ZERPAI_ZMIRS_REQUIRE_REGISTRY -eq '1' -and -not $binding){throw 'BLOCKED: registry-bound scope required'}
if($binding){
  & python (Join-Path $PSScriptRoot 'registry_client.py') --repo $repo.Root --scope $ScopePath --binding $binding | Out-Host
  if($LASTEXITCODE -ne 0){throw 'BLOCKED: live registry scope validation failed'}
}
$currentStatus=((& git -C $repo.Root status --porcelain=v1) -join "`n")
$baselineStatus=[string]$scope.baseline.status
$currentPatch=((& git -C $repo.Root diff $scope.startingHead --binary) -join "`n")
$baselinePatch=([string]$scope.baseline.stagedPatch)+[string]$scope.baseline.unstagedPatch
$changed=@(& git -C $repo.Root diff $scope.startingHead --name-only); $untracked=@(& git -C $repo.Root ls-files --others --exclude-standard)
$all=@($changed+$untracked|Sort-Object -Unique)
$baselineFiles=@($scope.baseline.developerFiles)+@($scope.baseline.untracked)
$logRelative=''
$appendProperty=$scope.PSObject.Properties['appendOnlyLog']
if($appendProperty -and $appendProperty.Value){
 try{
  if($binding -or $appendProperty.Value.developerConfirmed -ne $true){throw 'invalid append-only log consent'}
  $log=Get-ConfiguredRepoLog $repo
  $recordedLog=$appendProperty.Value
  if($log.Relative -cne $recordedLog.relativePath -or $scope.startingHead -ne $repo.Head){throw 'log path or baseline changed'}
  foreach($pattern in @($scope.explicitExclusions)){if($log.Relative -like $pattern){throw 'log explicitly excluded'}}
  $original=[Convert]::FromBase64String($recordedLog.baselineBytes)
  $current=[IO.File]::ReadAllBytes($log.Path)
  if(-not (Test-LogBytePrefix $original $current)){throw 'original log bytes changed'}
  if((Get-LogIndexEntry $repo $log.Relative) -cne $recordedLog.indexEntry){throw 'developer log index changed'}
  foreach($entry in @($scope.baseline.developerContent.PSObject.Properties)+@($scope.baseline.untrackedContent.PSObject.Properties)){
   if($entry.Name -ceq $log.Relative -and $entry.Value -cne $recordedLog.baselineBytes){throw 'log baseline mismatch'}
  }
  $logRelative=$log.Relative
  $baselineFiles=@((@($baselineFiles)+@($logRelative))|Sort-Object -Unique)
 }catch{$violations+='confirmed developer log preservation failed'}
}
$allowed=@($scope.authorizedFiles)
foreach($expansion in @($scope.expansions)){if($expansion.approvedBy -ne 'developer' -or $expansion.approvedAt -notmatch '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} IST \(\+05:30\)$' -or -not $expansion.authorizedFiles -or -not $expansion.approvalStatement -or -not $expansion.sessionId -or -not $expansion.reason){$violations+='invalid scope expansion approval'}else{$allowed+=@($expansion.authorizedFiles)}}
foreach($file in $all){
 if($logRelative -and $file -ceq $logRelative){continue}
 if($file -in $baselineFiles){continue}
 foreach($excluded in @($scope.explicitExclusions)){if($file -like $excluded){$violations+="explicitly excluded file: $file"}}
 if($file -notin $allowed){$violations+="out-of-scope file: $file"}
 foreach($pattern in @($scope.protectedPatterns)){if($file -match $pattern -and $file -notin $allowed){$violations+="protected file: $file"}}
}
foreach($line in @(& git -C $repo.Root diff $scope.startingHead --name-status)){if($line -match '^D\s+(.+)$' -and $Matches[1] -notin @($scope.authorizedDeletedFiles)){$violations+="unauthorized file deletion: $($Matches[1])"}}
if($baselineStatus -and $currentStatus -ne $baselineStatus){
 foreach($file in @($scope.baseline.untracked)){if(-not (Test-Path -LiteralPath (Join-Path $repo.Root $file))){$violations+="pre-existing developer untracked file removed: $file"}}
}
foreach($property in $scope.baseline.developerContent.psobject.Properties){if($logRelative -and $property.Name -ceq $logRelative){continue};$path=Join-Path $repo.Root $property.Name;if(-not (Test-Path -LiteralPath $path)){$violations+="pre-existing developer file removed: $($property.Name)"}elseif([Convert]::ToBase64String([IO.File]::ReadAllBytes($path)) -ne $property.Value){$violations+="overlapping modification of pre-existing developer change: $($property.Name)"}}
foreach($property in $scope.baseline.stagedEntries.psobject.Properties){$entry=((& git -C $repo.Root ls-files --stage -- $property.Name) -join "`n");if($entry -ne $property.Value){$violations+="pre-existing staged developer change altered: $($property.Name)"}}
foreach($property in $scope.baseline.untrackedContent.psobject.Properties){if($logRelative -and $property.Name -ceq $logRelative){continue};$path=Join-Path $repo.Root $property.Name;if(-not (Test-Path -LiteralPath $path) -or [Convert]::ToBase64String([IO.File]::ReadAllBytes($path)) -ne $property.Value){$violations+="pre-existing untracked developer file changed: $($property.Name)"}}
$stat=& git -C $repo.Root diff $scope.startingHead --numstat; $added=0;$removed=0;foreach($line in $stat){$p=$line -split "`t";if($p.Count -ge 2 -and $p[0]-match '^\d+$'){$added+=[int]$p[0];$removed+=[int]$p[1]}}
foreach($file in $baselineFiles){foreach($line in @(& git -C $repo.Root diff HEAD --numstat -- $file)){$p=$line -split "`t";if($p.Count -ge 2 -and $p[0] -match '^\d+$'){$added-=[int]$p[0];$removed-=[int]$p[1]}}}
foreach($file in $untracked){if($file -notin $baselineFiles){$added+=@(Get-Content -LiteralPath (Join-Path $repo.Root $file)).Count}}
$hunks=0;foreach($file in $changed){if($file -notin $baselineFiles){$hunks+=@(& git -C $repo.Root diff $scope.startingHead --unified=0 -- $file | Select-String '^@@').Count}}
& git -C $repo.Root diff $scope.startingHead --ignore-all-space --quiet
$formattingOnly=($LASTEXITCODE -eq 0 -and [bool]$currentPatch)
if(-not $AllowFormattingOnly -and $formattingOnly){$violations+='formatting-only modification detected'}
$result=[ordered]@{taskId=$scope.taskId;files=$all;confirmedAppendOnlyLog=$logRelative;addedLines=$added;removedLines=$removed;changedHunks=$hunks;baselineHadChanges=[bool]$baselineStatus;violations=$violations;status=if($violations.Count){'BLOCKED_SCOPE_VIOLATION'}else{'PASS'}}
$result|ConvertTo-Json -Depth 6
if($violations.Count){exit 1};exit 0
