[CmdletBinding()] param(
 [Parameter(Mandatory)][ValidateSet('Baseline','PrePush','MergeCandidate','Full')][string]$Mode,
 [string]$ErpRoot='',[string]$PosRoot='',
 [ValidateSet('Auto','GovernanceOnly','ErpOnly','PosOnly','CrossApp','CortexOnly')][string]$Scope='Auto',
 [string[]]$ChangedFiles=@(),[string]$BaseSha='',[string]$TargetSha='',[switch]$AllowDirtyBaseline,
 [switch]$EnforceChangeScope,[string]$ChangeScopePath='',
 [string]$SimulateFailureCheck='',[int]$CommandTimeoutSeconds=600,[string]$CortexRoot=''
)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'; $checks=@(); $blockers=@()
$cortex=$null
if($CortexRoot -and $Scope -ne 'CortexOnly'){$blockers+='CortexRoot requires CortexOnly scope'}
if($Scope -eq 'CortexOnly'){
 if($Mode -ne 'Baseline'){$blockers+='CortexOnly supports Baseline only'}
 if($ErpRoot -or $PosRoot){$blockers+='CortexOnly requires a separate ERP/POS gate'}
 try{$cortex=Find-GovernanceRepo $CortexRoot 'ZABNIX_CORTEX_DIR' 'Cortex'}catch{$blockers+=$_.Exception.Message}
 if(-not $cortex){$blockers+='Cortex root required'}
 elseif($cortex.Remote -notmatch '(?i)^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)ZABNIX/zabnix-cortex(?:\.git)?$'){$blockers+='Cortex repository identity mismatch'}
 elseif($cortex.DirtyCount -gt 0 -and -not $AllowDirtyBaseline){$blockers+='Cortex working tree is dirty'}
 if($env:ZERPAI_ZMIRS_REQUIRE_REGISTRY -eq '1' -and -not $EnforceChangeScope){$blockers+='Registry-required Cortex gate requires enforced change scope'}
}
if($EnforceChangeScope){
 if(-not $ChangeScopePath){$blockers+='SMCP-001 enforcement requires ChangeScopePath'}
 else {$scopeRepo=if($Scope -eq 'CortexOnly' -and $cortex){$cortex.Root}elseif($ErpRoot){$ErpRoot}elseif($PosRoot){$PosRoot}else{''};if(-not $scopeRepo){$blockers+='SMCP-001 enforcement requires an explicitly supplied repository root'}else{& (Join-Path $PSScriptRoot 'validate-change-scope.ps1') -RepoRoot $scopeRepo -ScopePath $ChangeScopePath;if($LASTEXITCODE -ne 0){$blockers+='SMCP-001 change-scope validation failed'}}}
}
$erp=$null;$pos=$null
if($Scope -ne 'CortexOnly'){
 try {$erp=Find-GovernanceRepo $ErpRoot 'ZERPAI_ERP_DIR' 'ERP'}catch{$erp=$null;$blockers+=$_.Exception.Message}
 try {$pos=Find-GovernanceRepo $PosRoot 'ZERPAI_POS_DIR' 'POS'}catch{$pos=$null;$blockers+=$_.Exception.Message}
}
if($Scope -eq 'Auto') { if($Mode -in 'MergeCandidate','Full'){$Scope='CrossApp'} elseif($ChangedFiles -match '(^|/)(backend/src|lib/shared)/'){$Scope='CrossApp'} elseif($pos -and -not $erp){$Scope='PosOnly'} elseif($erp){$Scope='ErpOnly'} else {$Scope='GovernanceOnly'} }
$needsErp=$Scope -in 'ErpOnly','CrossApp'; $needsPos=$Scope -in 'PosOnly','CrossApp'
if($Mode -eq 'Full' -and $Scope -ne 'CrossApp'){$blockers+='Full verification requires CrossApp scope and both ERP and POS roots'}
if($Scope -eq 'CrossApp' -and (-not $erp -or -not $pos)){$blockers+='CrossApp verification requires both ERP and POS roots'}
if($needsErp -and -not $erp){$blockers+='ERP root is required for selected scope'}
if($needsPos -and -not $pos){$blockers+='POS root is required for selected scope'}
foreach($repo in @($erp,$pos)|Where-Object {$_}) { if(-not(Test-GovernanceAuthorizedRemote $repo)){$blockers+="$($repo.Label) remote is not an authorized ZERPAI remote"}; if($repo.DirtyCount -gt 0 -and -not($Mode -eq 'Baseline' -and $AllowDirtyBaseline)){$blockers+="$($repo.Label) working tree is dirty"} }
if($erp -and $erp.Remote -notmatch '(?i)^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)ZABNIX/zerpai-new(?:\.git)?$'){$blockers+='ERP repository identity mismatch'}
if($pos -and $pos.Remote -notmatch '(?i)^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)ZABNIX/zerpaiposnew(?:\.git)?$'){$blockers+='POS repository identity mismatch'}
function Add-Check($Id,$Status,$Detail,[int]$ExitCode=0){$script:checks += [pscustomobject]@{id=$Id;status=$Status;exitCode=$ExitCode;detail=$Detail}}
function Invoke-GateCommand($Id,$Repo,$Command) {
 if($SimulateFailureCheck -eq $Id){Add-Check $Id 'FAIL' 'Simulated failure' 1;return}
 try {
  if($CommandTimeoutSeconds -le 0){throw 'Command timeout must be positive'}
  # Capture actual native exit codes and fail on PowerShell errors/missing commands.
  # EncodedCommand also avoids nested quoting errors in fixed suite commands.
  $body='$ErrorActionPreference=''Stop''; $global:LASTEXITCODE=0; try { '+$Command+'; $success=$?; $native=$LASTEXITCODE; if($native -ne 0){exit $native}; if(-not $success){exit 1}; exit 0 } catch [System.Management.Automation.CommandNotFoundException] { [Console]::Error.WriteLine($_.Exception.Message); exit 127 } catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }'
  $encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($body))
  $psi=New-Object System.Diagnostics.ProcessStartInfo; $psi.FileName='powershell'; $psi.Arguments='-NoProfile -NonInteractive -EncodedCommand '+$encoded; $psi.WorkingDirectory=$Repo.Root; $psi.UseShellExecute=$false; $psi.RedirectStandardOutput=$true; $psi.RedirectStandardError=$true
  $proc=New-Object System.Diagnostics.Process; $proc.StartInfo=$psi; [void]$proc.Start(); $out=$proc.StandardOutput.ReadToEndAsync(); $err=$proc.StandardError.ReadToEndAsync()
  if(-not $proc.WaitForExit($CommandTimeoutSeconds*1000)){& taskkill /T /F /PID $proc.Id 2>$null|Out-Null;Add-Check $Id 'BLOCKED' "Timed out after $CommandTimeoutSeconds seconds" 124;return}
  $stdout=$out.Result; $stderr=$err.Result; if($stdout){Write-Output $stdout};if($stderr){Write-Output $stderr};$code=$proc.ExitCode;if($code -eq 0){Add-Check $Id 'PASS' $Command 0}elseif($code -eq 127){Add-Check $Id 'BLOCKED' 'Required executable not found' 127}else{Add-Check $Id 'FAIL' $Command $code}
 } catch {Add-Check $Id 'BLOCKED' $_.Exception.Message -1}
}
if($blockers.Count -eq 0 -and $Scope -eq 'CortexOnly'){
 Add-Check 'CORTEX-IDENTITY' 'PASS' "$($cortex.Head); dirty=$($cortex.DirtyCount)"
 $missing=@(@('requirements.txt','requirements-dev.txt','tests','scripts/demo.py')|Where-Object {-not(Test-Path -LiteralPath (Join-Path $cortex.Root $_))})
 if($missing.Count){Add-Check 'CORTEX-MANIFEST' 'BLOCKED' ("Missing: "+($missing -join ', ')) -1}
 else{
  Invoke-GateCommand 'CORTEX-PYTEST' $cortex '$env:PYTHONDONTWRITEBYTECODE=1; python -B -m pytest -p no:cacheprovider -q'
  Invoke-GateCommand 'CORTEX-DEMO' $cortex '$env:PYTHONDONTWRITEBYTECODE=1; python -B scripts/demo.py'
 }
}
if($blockers.Count -eq 0 -and $Scope -ne 'CortexOnly') {
 $registry=Join-Path (Split-Path $PSScriptRoot) 'references\erp\scripts-regression-registry.json';if(-not (Test-Path -LiteralPath $registry)){Add-Check 'GOV-REGISTRY' 'BLOCKED' 'Missing regression registry' -1}else{try{$registryData=Get-Content -Raw -LiteralPath $registry|ConvertFrom-Json;if(-not $registryData.regressions){throw 'Missing regressions'};$pending=@($registryData.regressions|Where-Object {$_.status -ne 'IMPLEMENTED'});Add-Check 'GOV-REGISTRY' 'PASS' "Pending automation: $($pending.Count)" 0}catch{Add-Check 'GOV-REGISTRY' 'BLOCKED' $_.Exception.Message -1}}
 if($Scope -eq 'GovernanceOnly' -or $Mode -eq 'Full'){
  $parseErrors=@();Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.ps1'|ForEach-Object {$tokens=$null;$errors=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($_.FullName,[ref]$tokens,[ref]$errors);$parseErrors+=@($errors)}
  if($parseErrors.Count){Add-Check 'GOV-PS-PARSE' 'FAIL' ($parseErrors -join '; ') 1}else{Add-Check 'GOV-PS-PARSE' 'PASS' 'Skill PowerShell scripts parsed' 0}
  $hooks=Join-Path (Split-Path $PSScriptRoot) 'hooks';$git=(Get-Command git -ErrorAction SilentlyContinue);$shell=if($git){Join-Path (Split-Path (Split-Path $git.Source)) 'bin\sh.exe'}else{''};if($shell -and (Test-Path $shell)){$syntaxOk=$true;foreach($hook in 'pre-commit','pre-push','commit-msg'){& $shell -n (Join-Path $hooks $hook);if($LASTEXITCODE -ne 0){$syntaxOk=$false}};if($syntaxOk){Add-Check 'GOV-SH-SYNTAX' 'PASS' 'Hook shell syntax' 0}else{Add-Check 'GOV-SH-SYNTAX' 'FAIL' 'Hook shell syntax' 1}}else{Add-Check 'GOV-SH-SYNTAX' 'BLOCKED' 'Git shell unavailable' -1}
 }
 foreach($repo in @($erp,$pos)|Where-Object {$_}) { Add-Check "$($repo.Label)-IDENTITY" 'PASS' "$($repo.Head); dirty=$($repo.DirtyCount)" }
 foreach($repo in @(@($erp,$needsErp),@($pos,$needsPos))) { if($repo[1] -and $repo[0]) { $r=$repo[0]; if(Test-Path (Join-Path $r.Root 'backend/package.json')){Invoke-GateCommand "$($r.Label)-BE-BUILD" $r 'npm run build --prefix backend';if($r.Label -eq 'POS'){Invoke-GateCommand 'POS-BE-TYPECHECK' $r 'npm run typecheck --prefix backend'};Invoke-GateCommand "$($r.Label)-BE-JEST" $r 'Set-Location backend; cmd.exe /c npm test -- --runInBand --ci'}else{Add-Check "$($r.Label)-BE-MANIFEST" 'BLOCKED' 'Missing backend/package.json' -1}; if(Test-Path (Join-Path $r.Root 'pubspec.yaml')){Invoke-GateCommand "$($r.Label)-FE-ANALYZE" $r 'flutter analyze --no-pub';Invoke-GateCommand "$($r.Label)-FE-TEST" $r 'flutter test --reporter=compact'}else{Add-Check "$($r.Label)-FE-MANIFEST" 'BLOCKED' 'Missing pubspec.yaml' -1} } }
 if($Mode -eq 'Full') { if($erp -and $pos){if($env:PLAYWRIGHT_BASE_URL){Invoke-GateCommand 'ERP-E2E-PLAYWRIGHT' $erp 'npx playwright test'}else{Add-Check 'ERP-E2E-PLAYWRIGHT' 'BLOCKED' 'Live Playwright target not configured' -1};Invoke-GateCommand 'ERP-FE-RELEASE' $erp 'flutter build web --release --pwa-strategy=none';Invoke-GateCommand 'POS-FE-RELEASE' $pos 'flutter build web --release --pwa-strategy=none'};foreach($r in @($erp,$pos)|Where-Object {$_}) { $evidence=Join-Path (Get-GovernanceRepoDataDir $r) 'release-evidence.json'; try { & (Join-Path $PSScriptRoot 'validate-release-evidence.ps1') -EvidencePath $evidence -RepoRoot $r.Root; if($LASTEXITCODE -eq 0){Add-Check "$($r.Label)-RELEASE-EVIDENCE" 'PASS' $evidence}else{Add-Check "$($r.Label)-RELEASE-EVIDENCE" 'BLOCKED' 'Invalid release evidence' -1} } catch {Add-Check "$($r.Label)-RELEASE-EVIDENCE" 'BLOCKED' $_.Exception.Message -1} } }
}
foreach($b in $blockers){Add-Check 'PREREQUISITE' 'BLOCKED' $b -1}
if(@($checks|Where-Object {$_.id -match '^(GOV-PS-PARSE|GOV-SH-SYNTAX|CORTEX-PYTEST|CORTEX-DEMO)$|-(BE-BUILD|BE-JEST|FE-ANALYZE|FE-TEST)$'}).Count -eq 0){Add-Check 'EXECUTED-CHECKS' 'BLOCKED' 'No applicable checks executed' -1}
$status=if(@($checks|Where-Object {$_.status -ne 'PASS'}).Count){'BLOCKED'}else{'VERIFIED'}
$repos=@($erp,$pos,$cortex)|Where-Object {$_}; $dir=Join-Path (Get-GovernanceDataRoot) 'runs'; New-Item -ItemType Directory -Force -Path $dir|Out-Null
$record=[ordered]@{timestamp=(Get-Date).ToString('o');mode=$Mode;scope=$Scope;status=$status;eligibility=if($Mode -eq 'Full' -and $status -eq 'VERIFIED'){'RELEASE_CANDIDATE'}elseif($status -eq 'VERIFIED'){'VERIFIED'}else{'BLOCKED'};repositories=@($repos|ForEach-Object { @{label=$_.Label;root=$_.Root;headSha=$_.Head;branch=$_.Branch;dirtyCount=$_.DirtyCount} });checks=$checks}
$file=Join-Path $dir ("run-{0}-{1}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss'),[guid]::NewGuid().ToString('N')); $data=[Text.UTF8Encoding]::new($false).GetBytes(($record|ConvertTo-Json -Depth 8)); $stream=[IO.File]::Open($file,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None); try {$stream.Write($data,0,$data.Length);$stream.Flush($true)} finally {$stream.Dispose()}; Write-Output "Evidence: $file"; $checks|Format-Table -AutoSize
if($status -ne 'VERIFIED'){exit 1};exit 0
