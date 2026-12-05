[CmdletBinding()]
param([string]$WorkRoot=(Join-Path ([IO.Path]::GetTempPath()) ('zerpai-smcp-'+[guid]::NewGuid())))
$ErrorActionPreference='Stop'
$skillRoot=Split-Path $PSScriptRoot
$init=Join-Path $skillRoot 'scripts\initialize-change-scope.ps1';$validate=Join-Path $skillRoot 'scripts\validate-change-scope.ps1';$gate=Join-Path $skillRoot 'scripts\quality-gate.ps1'
$cases=@();function Check($Name,[scriptblock]$Action,[bool]$ExpectPass){try{& $Action;$ok=($LASTEXITCODE -eq 0)}catch{$ok=$false};$script:cases+=[pscustomobject]@{case=$Name;passed=($ok -eq $ExpectPass)};if($ok -ne $ExpectPass){throw "Acceptance failure: $Name"}}
New-Item -ItemType Directory -Force $WorkRoot|Out-Null
function Fixture([string]$Name){$p=Join-Path $WorkRoot $Name;New-Item -ItemType Directory -Force $p|Out-Null;git -C $p init -q;git -C $p config user.email test@example.invalid;git -C $p config user.name test;git -C $p remote add origin https://github.com/frpboy/zerpai-governance.git;Set-Content (Join-Path $p 'app.txt') 'base';git -C $p add .;git -C $p commit -qm initial;return $p}
function Scope($Repo,[string[]]$Files){$s=Join-Path $WorkRoot ((Split-Path $Repo -Leaf)+'.json');& $init -RepoRoot $Repo -TaskId (Split-Path $Repo -Leaf) -RequestedOutcome test -AuthorizedFile $Files -ScopePath $s|Out-Null;return $s}
$r=Fixture 'authorized';$s=Scope $r @('app.txt');Add-Content (Join-Path $r 'app.txt') 'one';Check 'authorized one-line modification' {& $validate -RepoRoot $r -ScopePath $s} $true
git -C $r add app.txt;git -C $r commit -qm authorized;Check 'authorized committed change retains baseline' {& $validate -RepoRoot $r -ScopePath $s} $true
Set-Content (Join-Path $r 'unapproved.txt') x;git -C $r add unapproved.txt;git -C $r commit -qm unauthorized;Check 'unauthorized committed change rejected' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'multi';$s=Scope $r @('app.txt','new.txt');Add-Content (Join-Path $r 'app.txt') 'one';Set-Content (Join-Path $r 'new.txt') x;Check 'authorized multi-file feature' {& $validate -RepoRoot $r -ScopePath $s} $true
$report=(& $validate -RepoRoot $r -ScopePath $s | Out-String | ConvertFrom-Json);if($report.addedLines -ne 2){throw "Expected two added lines, got $($report.addedLines)"}
$r=Fixture 'unauthorized';$s=Scope $r @('app.txt');Set-Content (Join-Path $r 'other.txt') x;Check 'unauthorized one-line modification' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'additional-file';$s=Scope $r @('app.txt');Set-Content (Join-Path $r 'extra.txt') x;Check 'unauthorized additional file' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'excluded';$s=Scope $r @('app.txt');$o=Get-Content -Raw $s|ConvertFrom-Json;$o.explicitExclusions=@('app.txt');$o|ConvertTo-Json -Depth 8|Set-Content $s;Add-Content (Join-Path $r 'app.txt') x;Check 'explicit exclusion takes precedence' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'formatting';$s=Scope $r @('app.txt');Set-Content (Join-Path $r 'app.txt') ' base ';Check 'formatting-only modification' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'deletion';$s=Scope $r @('app.txt');Remove-Item (Join-Path $r 'app.txt');Check 'unauthorized file deletion' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'rename';$s=Scope $r @('app.txt');Move-Item (Join-Path $r 'app.txt') (Join-Path $r 'renamed.txt');Check 'unauthorized file rename' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'dependency';$s=Scope $r @('app.txt');Set-Content (Join-Path $r 'package-lock.json') '{}';Check 'unexpected dependency modification' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'migration';$s=Scope $r @('app.txt');New-Item -ItemType Directory (Join-Path $r 'migrations')|Out-Null;Set-Content (Join-Path $r 'migrations\1.sql') x;Check 'unauthorized database migration' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'deploy';$s=Scope $r @('app.txt');New-Item -ItemType Directory (Join-Path $r '.github')|Out-Null;Set-Content (Join-Path $r '.github\workflow.yml') x;Check 'unauthorized deployment configuration' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'unstaged';Add-Content (Join-Path $r 'app.txt') dev;$s=Scope $r @('new.txt');Set-Content (Join-Path $r 'new.txt') x;Check 'existing unstaged developer changes' {& $validate -RepoRoot $r -ScopePath $s} $true
$report=(& $validate -RepoRoot $r -ScopePath $s | Out-String | ConvertFrom-Json);if($report.addedLines -ne 1 -or $report.removedLines -ne 0 -or $report.changedHunks -ne 0){throw 'Dirty baseline statistics include developer work'}
$r=Fixture 'staged';Add-Content (Join-Path $r 'app.txt') dev;git -C $r add app.txt;$s=Scope $r @('new.txt');Set-Content (Join-Path $r 'new.txt') x;Check 'existing staged developer changes' {& $validate -RepoRoot $r -ScopePath $s} $true
$r=Fixture 'staged-altered';Add-Content (Join-Path $r 'app.txt') dev;git -C $r add app.txt;$s=Scope $r @('new.txt');git -C $r reset -q HEAD -- app.txt;Check 'altered staged developer changes' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'untracked';Set-Content (Join-Path $r 'developer.txt') dev;$s=Scope $r @('new.txt');Set-Content (Join-Path $r 'new.txt') x;Check 'existing untracked developer files' {& $validate -RepoRoot $r -ScopePath $s} $true
$r=Fixture 'overlap';Add-Content (Join-Path $r 'app.txt') dev;$s=Scope $r @('app.txt');Add-Content (Join-Path $r 'app.txt') agent;Check 'overlapping developer and agent modifications' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'expansion';$s=Scope $r @('app.txt');$o=Get-Content -Raw $s|ConvertFrom-Json;$o.expansions=@([pscustomobject]@{authorizedFiles=@('new.txt');approvedBy='developer';approvedAt='2026-01-01 12:00:00 IST (+05:30)';approvalStatement='Approved new.txt';sessionId='fixture';reason='feature'});$o|ConvertTo-Json -Depth 8|Set-Content $s;Set-Content (Join-Path $r 'new.txt') x;Check 'approved scope expansion' {& $validate -RepoRoot $r -ScopePath $s} $true
$r=Fixture 'unapproved-expansion';$s=Scope $r @('app.txt');Set-Content (Join-Path $r 'new.txt') x;Check 'unapproved scope expansion' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'invalid-expansion';$s=Scope $r @('app.txt');$o=Get-Content -Raw $s|ConvertFrom-Json;$o.expansions=@([pscustomobject]@{authorizedFiles=@('new.txt');approvedBy='';approvedAt=''});$o|ConvertTo-Json -Depth 8|Set-Content $s;Set-Content (Join-Path $r 'new.txt') x;Check 'invalid scope expansion approval' {& $validate -RepoRoot $r -ScopePath $s} $false
$o.expansions[0].approvedBy='agent';$o.expansions[0].approvedAt='2026-01-01';$o|ConvertTo-Json -Depth 8|Set-Content $s;Check 'agent scope expansion rejected' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'missing';Check 'missing task scope metadata' {& $validate -RepoRoot $r -ScopePath (Join-Path $r 'none.json')} $false
$r=Fixture 'invalid';$s=Join-Path $r 'bad.json';Set-Content $s '{}';Check 'invalid task scope metadata' {& $validate -RepoRoot $r -ScopePath $s} $false
$r=Fixture 'no-enforcement';Add-Content (Join-Path $r 'app.txt') 'developer';Check 'developer without skill enforcement activated' {git -C $r add app.txt;git -C $r commit -qm 'ordinary developer commit'} $true
$r=Fixture 'external-evidence';$s=Scope $r @('app.txt');Check 'scope evidence outside application repository' {if((Test-Path -LiteralPath $s) -and -not $s.StartsWith($r+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){git -C $r status --porcelain}else{throw 'Scope is not external'}} $true
$r=Fixture 'hook';$hookDir=Join-Path $WorkRoot 'hook-runner';New-Item -ItemType Directory $hookDir|Out-Null;Copy-Item (Join-Path $skillRoot 'hooks\run-hook.ps1') $hookDir;@{skillRoot=$skillRoot}|ConvertTo-Json|Set-Content (Join-Path $hookDir 'state.json');$env:ZERPAI_CHANGE_SCOPE_ENFORCE='1';$env:ZERPAI_CHANGE_SCOPE_PATH='';Check 'opted-in hook rejects missing scope' {& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $hookDir 'run-hook.ps1') -Hook pre-commit -RepoRoot $r} $false;Remove-Item Env:ZERPAI_CHANGE_SCOPE_ENFORCE
$s=Scope $r @('app.txt');Add-Content (Join-Path $r 'app.txt') 'authorized';git -C $r add app.txt;$env:ZERPAI_CHANGE_SCOPE_ENFORCE='1';$env:ZERPAI_CHANGE_SCOPE_PATH=$s;Check 'opted-in hook accepts authorized change' {& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $hookDir 'run-hook.ps1') -Hook pre-commit -RepoRoot $r} $true
Set-Content (Join-Path $r 'unauthorized.txt') x;Check 'opted-in hook rejects out-of-scope change' {& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $hookDir 'run-hook.ps1') -Hook pre-commit -RepoRoot $r} $false;Remove-Item Env:ZERPAI_CHANGE_SCOPE_ENFORCE;Remove-Item Env:ZERPAI_CHANGE_SCOPE_PATH
$r=Fixture 'unrelated';git -C $r remote set-url origin https://example.invalid/other.git;Check 'unrelated repository' {& $init -RepoRoot $r -TaskId x -RequestedOutcome x -AuthorizedFile app.txt -ScopePath (Join-Path $r x.json)} $false
Check 'governance checks execute' {& powershell -NoProfile -ExecutionPolicy Bypass -File $gate -Mode Baseline -Scope GovernanceOnly} $true
$r=Fixture 'wrong-identity';Check 'gate rejects incorrect ERP repository identity' {& powershell -NoProfile -ExecutionPolicy Bypass -File $gate -Mode Baseline -Scope ErpOnly -ErpRoot $r} $false
$r=Fixture 'timeout';git -C $r remote set-url origin https://github.com/ZABNIX/zerpai-new.git;New-Item -ItemType Directory (Join-Path $r 'backend')|Out-Null;Set-Content (Join-Path $r 'backend\package.json') '{"scripts":{"build":"node -e \"setTimeout(()=>{},10000)\"","test":"node -e \"process.exit(0)\""}}';Set-Content (Join-Path $r 'pubspec.yaml') 'name: timeout_fixture';git -C $r add .;git -C $r commit -qm manifests;$env:ZERPAI_GOVERNANCE_DATA_DIR=Join-Path $WorkRoot 'gate-data';Check 'gate timeout fails' {& powershell -NoProfile -ExecutionPolicy Bypass -File $gate -Mode Baseline -Scope ErpOnly -ErpRoot $r -CommandTimeoutSeconds 1} $false;$run=Get-ChildItem (Join-Path $env:ZERPAI_GOVERNANCE_DATA_DIR 'runs')|Sort-Object LastWriteTime -Descending|Select-Object -First 1;$runRecord=Get-Content -Raw $run.FullName|ConvertFrom-Json;if(-not @($runRecord.checks|Where-Object {$_.id -eq 'ERP-BE-BUILD' -and $_.exitCode -eq 124 -and $_.status -eq 'BLOCKED'})){throw 'Timeout was not recorded'};if(-not(Get-Command flutter -ErrorAction SilentlyContinue)){if(@($runRecord.checks|Where-Object {$_.id -in 'ERP-FE-ANALYZE','ERP-FE-TEST' -and $_.status -eq 'PASS'})){throw 'Missing Flutter command falsely passed'}};Remove-Item Env:ZERPAI_GOVERNANCE_DATA_DIR
$r=Fixture 'failed-command';git -C $r remote set-url origin https://github.com/ZABNIX/zerpai-new.git;New-Item -ItemType Directory (Join-Path $r 'backend')|Out-Null;Set-Content (Join-Path $r 'backend\package.json') '{"scripts":{"build":"node -e \"process.exit(7)\"","test":"node -e \"process.exit(0)\" --"}}';git -C $r add .;git -C $r commit -qm manifests;$env:ZERPAI_GOVERNANCE_DATA_DIR=Join-Path $WorkRoot 'failure-data';Check 'gate preserves failing command result' {& powershell -NoProfile -ExecutionPolicy Bypass -File $gate -Mode Baseline -Scope ErpOnly -ErpRoot $r -CommandTimeoutSeconds 30} $false;$run=Get-ChildItem (Join-Path $env:ZERPAI_GOVERNANCE_DATA_DIR 'runs')|Select-Object -First 1;$runRecord=Get-Content -Raw $run.FullName|ConvertFrom-Json;if(-not @($runRecord.checks|Where-Object {$_.id -eq 'ERP-BE-BUILD' -and $_.exitCode -eq 7 -and $_.status -eq 'FAIL'})){throw 'Failed command exit code was not recorded'};Remove-Item Env:ZERPAI_GOVERNANCE_DATA_DIR
if(-not @($runRecord.checks|Where-Object {$_.id -eq 'ERP-BE-JEST' -and $_.exitCode -eq 0 -and $_.status -eq 'PASS'})){throw 'Backend test command did not execute successfully'}
$r=Fixture 'evidence';git -C $r remote set-url origin https://github.com/ZABNIX/zerpai-new.git;$head=(git -C $r rev-parse HEAD).Trim();$branch=(git -C $r branch --show-current).Trim();$evidence=Join-Path $WorkRoot 'release-evidence.json';$record=@{timestamp=(Get-Date).ToString('o');status='VERIFIED';eligibility='VERIFIED';repositories=@(@{root=$r;headSha=$head;branch=$branch;dirtyCount=0});checks=@('ERP-BE-BUILD','ERP-BE-JEST','ERP-FE-ANALYZE','ERP-FE-TEST'|ForEach-Object {@{id=$_;status='PASS';exitCode=0}})};$record|ConvertTo-Json -Depth 8|Set-Content $evidence;$evidenceValidator=Join-Path $skillRoot 'scripts\validate-release-evidence.ps1';Check 'valid release evidence' {& $evidenceValidator -EvidencePath $evidence -RepoRoot $r} $true
$record.checks[0].status='FAIL';$record.checks[0].exitCode=1;$record|ConvertTo-Json -Depth 8|Set-Content $evidence;Check 'failed release evidence rejected' {& $evidenceValidator -EvidencePath $evidence -RepoRoot $r} $false
$r=Fixture 'context';$env:ZERPAI_GOVERNANCE_DATA_DIR=Join-Path $WorkRoot 'context-data';$contextScript=Join-Path $skillRoot 'scripts\project-context.ps1';$log=Join-Path $WorkRoot 'developer-log.md';[IO.File]::WriteAllText($log,"original`r`n",[Text.UTF8Encoding]::new($false));$original=[IO.File]::ReadAllBytes($log)
$discovery=(& $contextScript -Action Discover -RepoRoot $r|Out-String|ConvertFrom-Json);if(-not $discovery.logConfirmationRequired -or -not $discovery.contextStale){throw 'Missing context discovery must require confirmation and report stale'}
$newLog=Join-Path $WorkRoot 'new-authorized-log.md';$refused=$false;try{& $contextScript -Action Configure -RepoRoot $r -LogPath $newLog}catch{$refused=$true};if(-not $refused -or (Test-Path $newLog)){throw 'Unconfirmed log creation was not blocked'};& $contextScript -Action Configure -RepoRoot $r -LogPath $newLog -DeveloperConfirmed;if(-not (Test-Path $newLog)){throw 'Confirmed log creation failed'}
& $contextScript -Action Configure -RepoRoot $r -LogPath $log -DeveloperConfirmed
& $contextScript -Action AppendLog -RepoRoot $r -Text 'fixture entry' -DeveloperConfirmed
$lock=[IO.File]::Open($log,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None);try{$conflict=$false;try{& $contextScript -Action AppendLog -RepoRoot $r -Text 'conflicting entry' -DeveloperConfirmed}catch{$conflict=$true};if(-not $conflict){throw 'Concurrent log lock was ignored'}}finally{$lock.Dispose()}
$appended=[IO.File]::ReadAllBytes($log);for($i=0;$i -lt $original.Length;$i++){if($original[$i] -ne $appended[$i]){throw 'Log prefix changed'}}
$content=Get-Content -Raw $log;if($content -notmatch '\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} IST \(\+05:30\)'){throw 'Missing IST timestamp'}
foreach($bigEndian in @($false,$true)){$utfLog=Join-Path $WorkRoot "utf16-$bigEndian.log";$enc=[Text.UnicodeEncoding]::new($bigEndian,$true);[IO.File]::WriteAllText($utfLog,'original',$enc);$before=[IO.File]::ReadAllBytes($utfLog);& $contextScript -Action Configure -RepoRoot $r -LogPath $utfLog -DeveloperConfirmed;& $contextScript -Action AppendLog -RepoRoot $r -Text 'utf entry' -DeveloperConfirmed;$after=[IO.File]::ReadAllBytes($utfLog);for($i=0;$i -lt $before.Length;$i++){if($before[$i] -ne $after[$i]){throw 'UTF-16 prefix changed'}};if($enc.GetString($after) -notmatch 'utf entry'){throw 'UTF-16 append encoding incorrect'}}
& $contextScript -Action AppendContext -RepoRoot $r -Text 'Verified fixture context'
$first=(& $contextScript -Action Discover -RepoRoot $r|Out-String|ConvertFrom-Json);$second=(& $contextScript -Action Discover -RepoRoot $r|Out-String|ConvertFrom-Json);if($first.contextPath -ne $second.contextPath -or $first.contextStale -or -not $first.logConfirmationRequired){throw 'Shared context discovery failed'}
$other=Fixture 'context-other';$otherDiscovery=(& $contextScript -Action Discover -RepoRoot $other|Out-String|ConvertFrom-Json);if($otherDiscovery.contextPath -eq $first.contextPath -or $otherDiscovery.logPath){throw 'Workspace context was not isolated'}
Add-Content (Join-Path $r 'app.txt') changed;git -C $r add app.txt;git -C $r commit -qm changed;$stale=(& $contextScript -Action Discover -RepoRoot $r|Out-String|ConvertFrom-Json);if(-not $stale.contextStale){throw 'Changed HEAD must mark context stale'};Remove-Item Env:ZERPAI_GOVERNANCE_DATA_DIR
$lifecycle=Fixture 'hook-lifecycle';$env:ZERPAI_GOVERNANCE_DATA_DIR=Join-Path $WorkRoot 'hook-data';$install=Join-Path $skillRoot 'scripts\install-hooks.ps1';$uninstall=Join-Path $skillRoot 'scripts\uninstall-hooks.ps1';& $install -RepoRoot $lifecycle -DeveloperConfirmed;Check 'managed hook refresh requires separate reconciliation' {& $install -RepoRoot $lifecycle -DeveloperConfirmed} $false;Add-Content (Join-Path $lifecycle 'app.txt') test;git -C $lifecycle add app.txt;git -C $lifecycle commit -qm 'test: valid commit';if($LASTEXITCODE){throw 'Installed commit hooks failed'};& $uninstall -RepoRoot $lifecycle -DeveloperConfirmed;$restored=(git -C $lifecycle config --local --get core.hooksPath);if($restored){throw 'Hook uninstall did not restore unset path'};Remove-Item Env:ZERPAI_GOVERNANCE_DATA_DIR
$r=Fixture 'atomic-init';$s=Join-Path $WorkRoot 'atomic-init.json'
$jobArgs=@($init,$r,$s)
$runInit={param($script,$repo,$scope) try{& $script -RepoRoot $repo -TaskId 'atomic' -RequestedOutcome 'fixture' -AuthorizedFile 'app.txt' -ScopePath $scope|Out-Null; 'SUCCESS'}catch{'BLOCKED'}}
$j1=Start-Job -ScriptBlock $runInit -ArgumentList $jobArgs
$j2=Start-Job -ScriptBlock $runInit -ArgumentList $jobArgs
try {
 $results=@(Receive-Job -Job $j1,$j2 -Wait)
 if(@($results|Where-Object {$_ -eq 'SUCCESS'}).Count -ne 1 -or @($results|Where-Object {$_ -eq 'BLOCKED'}).Count -ne 1){throw 'Atomic scope initialization did not select exactly one writer'}
 $original=[IO.File]::ReadAllBytes($s)
 try{& $init -RepoRoot $r -TaskId 'atomic' -RequestedOutcome 'different' -AuthorizedFile 'app.txt' -ScopePath $s|Out-Null}catch{}
 if([Convert]::ToBase64String([IO.File]::ReadAllBytes($s)) -ne [Convert]::ToBase64String($original)){throw 'Scope record overwritten'}
 $script:cases+=[pscustomobject]@{case='atomic scope initialization';passed=$true}
} finally {Remove-Job -Job $j1,$j2 -Force}
$r=Fixture 'relative-registry-binding';$s=Join-Path $WorkRoot 'relative-registry-binding.json'
$binding=Join-Path $WorkRoot 'relative-binding.json';Set-Content -LiteralPath $binding '{}'
# Only test path resolution/persistence here; the Python suite tests registry inspection.
function python { $global:LASTEXITCODE=0 }
Push-Location $WorkRoot
try{
 & $init -RepoRoot $r -TaskId 'relative' -RequestedOutcome 'fixture' -AuthorizedFile 'app.txt' -ScopePath $s -RegistryBindingPath 'relative-binding.json'|Out-Null
 $record=Get-Content -Raw -LiteralPath $s|ConvertFrom-Json
 if($record.registryBindingPath -ne (Resolve-Path -LiteralPath $binding).Path){throw 'Registry binding was not resolved to an absolute path'}
 $script:cases+=[pscustomobject]@{case='absolute registry binding path';passed=$true}
}finally{Pop-Location;Remove-Item Function:python}
$r=Fixture 'cortex-identity';git -C $r remote set-url origin https://github.com/ZABNIX/ZABNIX-Cortex.git
$s=Scope $r @('app.txt')
Check 'Cortex exact scope repository identity' {& $validate -RepoRoot $r -ScopePath $s} $true
$env:ZERPAI_GOVERNANCE_DATA_DIR=Join-Path $WorkRoot 'cortex-context-data'
try{
 $context=(& (Join-Path $skillRoot 'scripts/project-context.ps1') -Action Discover -RepoRoot $r|Out-String|ConvertFrom-Json)
 if($context.remote -ne 'https://github.com/ZABNIX/ZABNIX-Cortex.git' -or -not $context.logConfirmationRequired){throw 'Cortex context identity invalid'}
 $script:cases+=[pscustomobject]@{case='Cortex PCMP discovery';passed=$true}
}finally{Remove-Item Env:ZERPAI_GOVERNANCE_DATA_DIR}
git -C $r remote set-url origin https://github.com/ZABNIX/ZABNIX-Cortex-copy.git
Check 'Cortex lookalike denied' {& $init -RepoRoot $r -TaskId fake -RequestedOutcome fake -AuthorizedFile app.txt -ScopePath (Join-Path $WorkRoot 'cortex-lookalike.json')} $false
$r=Fixture 'confirmed-local-log'
$env:ZERPAI_GOVERNANCE_DATA_DIR=Join-Path $WorkRoot 'local-log-data'
try{
 $ctx=Join-Path $skillRoot 'scripts/project-context.ps1'
 $log=Join-Path $r 'log.md';Set-Content -LiteralPath $log 'prior developer history'
 & $ctx -Action Configure -RepoRoot $r -LogPath $log -DeveloperConfirmed
 $s=Join-Path $WorkRoot 'confirmed-local-log.json'
 & $init -RepoRoot $r -TaskId log -RequestedOutcome fixture -AuthorizedFile app.txt -ScopePath $s -AllowConfirmedLogAppend -DeveloperConfirmed|Out-Null
 & $ctx -Action AppendLog -RepoRoot $r -DeveloperConfirmed -Text 'fixture append'
 Add-Content (Join-Path $r 'app.txt') 'authorized'
 Check 'confirmed log preserves original prefix' {& $validate -RepoRoot $r -ScopePath $s} $true
 git -C $r add log.md
 Check 'confirmed log staging blocked' {& $validate -RepoRoot $r -ScopePath $s} $false
 git -C $r reset -q HEAD -- log.md
 Set-Content -LiteralPath $log 'rewritten'
 Check 'confirmed log rewrite blocked' {& $validate -RepoRoot $r -ScopePath $s} $false
 Remove-Item -LiteralPath $log
 Check 'confirmed log deletion blocked' {& $validate -RepoRoot $r -ScopePath $s} $false
}finally{Remove-Item Env:ZERPAI_GOVERNANCE_DATA_DIR}
$r=Fixture 'hook-install-safety'
$env:ZERPAI_GOVERNANCE_DATA_DIR=Join-Path $WorkRoot 'optional-hook-data'
$installer=Join-Path $skillRoot 'scripts/install-hooks.ps1'
$uninstaller=Join-Path $skillRoot 'scripts/uninstall-hooks.ps1'
try{
 Check 'hook installation requires developer confirmation' {& $installer -RepoRoot $r} $false
 git -C $r config --local core.hooksPath 'existing-custom-hooks'
 Check 'hook installer preserves custom local configuration' {& $installer -RepoRoot $r -DeveloperConfirmed} $false
 Check 'legacy replace switch cannot override hooks' {& $installer -RepoRoot $r -DeveloperConfirmed -ReplaceExisting} $false
 if((git -C $r config --local --get core.hooksPath) -ne 'existing-custom-hooks'){throw 'Custom hook path changed'}
 git -C $r config --local --unset-all core.hooksPath
 $default=Join-Path $r '.git/hooks/pre-commit';Set-Content -LiteralPath $default 'fixture'
 Check 'hook installer preserves default hooks' {& $installer -RepoRoot $r -DeveloperConfirmed} $false
 Remove-Item -LiteralPath $default
 $priorGlobal=$env:GIT_CONFIG_GLOBAL
 try{
  $env:GIT_CONFIG_GLOBAL=Join-Path $WorkRoot 'fixture-global-git-config'
  git -C $r config --global core.hooksPath 'inherited-custom-hooks'
  Check 'hook installer preserves inherited hooks' {& $installer -RepoRoot $r -DeveloperConfirmed} $false
  if((git -C $r config --get core.hooksPath) -ne 'inherited-custom-hooks'){throw 'Inherited hook path changed'}
 }finally{if($null -eq $priorGlobal){Remove-Item Env:GIT_CONFIG_GLOBAL}else{$env:GIT_CONFIG_GLOBAL=$priorGlobal}}
 Check 'explicit installation in clean fixture' {& $installer -RepoRoot $r -DeveloperConfirmed} $true
 Check 'explicit uninstall restores absence' {& $uninstaller -RepoRoot $r -DeveloperConfirmed} $true
 $remaining=@(git -C $r config --local --get-all core.hooksPath)
 if($remaining.Count){throw 'Local hooksPath retained unexpectedly'}
}finally{Remove-Item Env:ZERPAI_GOVERNANCE_DATA_DIR}
$cases|Format-Table -AutoSize;if(@($cases|Where-Object {-not $_.passed}).Count){exit 1};exit 0
