[CmdletBinding()]param([Parameter(Mandatory)][string]$EvidencePath,[Parameter(Mandatory)][string]$RepoRoot,[int]$MaximumAgeHours=24)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop';$repo=Resolve-GovernanceRepo $RepoRoot 'Repository';if(-not(Test-Path $EvidencePath)){Write-Error 'BLOCKED: evidence file is missing.';exit 1};try{$e=Get-Content $EvidencePath -Raw|ConvertFrom-Json}catch{Write-Error 'BLOCKED: evidence is not valid JSON.';exit 1}
if($e.eligibility -eq 'DEPLOY_VERIFIED'){Write-Error 'BLOCKED: this standalone skill never accepts manufactured DEPLOY_VERIFIED evidence.';exit 1}
if($e.status -ne 'VERIFIED' -or $e.eligibility -ne 'VERIFIED' -or -not $e.timestamp -or -not $e.checks){Write-Error 'BLOCKED: incomplete or unsuccessful verification evidence.';exit 1}
try{$age=((Get-Date)-[datetime]$e.timestamp).TotalHours}catch{Write-Error 'BLOCKED: invalid evidence timestamp.';exit 1}
if($age -lt 0 -or $age -gt $MaximumAgeHours){Write-Error "BLOCKED: evidence timestamp is outside the permitted window ($([math]::Round($age,1))h).";exit 1}
$match=@($e.repositories|Where-Object {$_.root -eq $repo.Root -and $_.headSha -eq $repo.Head -and $_.branch -eq $repo.Branch -and $_.dirtyCount -eq 0})
if(-not $match -or $repo.DirtyCount -ne 0){Write-Error 'BLOCKED: evidence does not match a clean repository HEAD and branch.';exit 1}
if(@($e.checks|Where-Object {$_.status -ne 'PASS' -or $_.exitCode -ne 0}).Count){Write-Error 'BLOCKED: evidence contains failed checks.';exit 1}
$label=if($repo.Remote -match '(?i)/zerpai-new(?:\.git)?$|:ZABNIX/zerpai-new(?:\.git)?$'){'ERP'}elseif($repo.Remote -match '(?i)/zerpaiposnew(?:\.git)?$|:ZABNIX/zerpaiposnew(?:\.git)?$'){'POS'}else{''}
if(-not $label){Write-Error 'BLOCKED: evidence repository identity is not ERP or POS.';exit 1}
$required=@("$label-BE-BUILD","$label-BE-JEST","$label-FE-ANALYZE","$label-FE-TEST");if($label -eq 'POS'){$required+='POS-BE-TYPECHECK'}
foreach($id in $required){if(-not @($e.checks|Where-Object {$_.id -eq $id -and $_.status -eq 'PASS' -and $_.exitCode -eq 0})){Write-Error "BLOCKED: missing required check $id.";exit 1}}
Write-Output 'PASS: evidence matches the current repository state.'
