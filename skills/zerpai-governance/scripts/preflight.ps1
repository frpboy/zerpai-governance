[CmdletBinding()] param([string]$ErpRoot='',[string]$PosRoot='',[string]$CortexRoot='')
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Continue'; $blocked=$false
function Result($State,$Name,$Detail) { Write-Output ("[{0}] {1}: {2}" -f $State,$Name,$Detail); if($State -eq 'BLOCKED'){ $script:blocked=$true } }
if($CortexRoot){
 if($ErpRoot -or $PosRoot){Result 'BLOCKED' 'Repository' 'Use separate Cortex preflight';exit 1}
 try{
  $repo=Resolve-GovernanceRepo $CortexRoot 'Cortex'
  if($repo.Remote -notmatch '(?i)^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)ZABNIX/zabnix-cortex(?:\.git)?$'){throw 'Cortex repository identity mismatch'}
  Result 'PASS' 'Cortex' "$($repo.Branch) @ $($repo.Head)"
  foreach($path in 'requirements.txt','requirements-dev.txt','cortex','tests'){
   if(-not(Test-Path -LiteralPath (Join-Path $repo.Root $path))){Result 'BLOCKED' $path 'Missing Cortex project input'}
  }
 }catch{Result 'BLOCKED' 'Cortex' $_.Exception.Message}
 foreach($tool in 'git','python'){if(-not(Get-Command $tool -ErrorAction SilentlyContinue)){Result 'BLOCKED' $tool 'Not on PATH'}}
 if(-not $blocked){& python -B -c 'import sys; assert sys.version_info >= (3,11); import pytest, fastapi';if($LASTEXITCODE -ne 0){Result 'BLOCKED' 'Python' 'Python 3.11+ and Cortex test dependencies required'}else{Result 'PASS' 'Python' 'Required imports checked'}}
 if($blocked){exit 1};exit 0
}
foreach($item in @(@{Name='ERP';Root=$ErpRoot;Env='ZERPAI_ERP_DIR'},@{Name='POS';Root=$PosRoot;Env='ZERPAI_POS_DIR'})) {
  try { $repo=Find-GovernanceRepo $item.Root $item.Env $item.Name; if($repo){ Result 'PASS' $item.Name "$($repo.Branch) @ $($repo.Head), dirty=$($repo.DirtyCount)" } else { Result 'INFO' $item.Name 'Not supplied or configured' } } catch { Result 'BLOCKED' $item.Name $_.Exception.Message }
}
if(-not $ErpRoot -and -not $PosRoot -and -not $env:ZERPAI_ERP_DIR -and -not $env:ZERPAI_POS_DIR){Result 'BLOCKED' 'Repository' 'Supply at least one repository'}
foreach($tool in 'git','node','npm','flutter','dart') { if(Get-Command $tool -ErrorAction SilentlyContinue){Result 'PASS' "Tool $tool" 'available'}else{Result 'BLOCKED' "Tool $tool" 'not on PATH'} }
if($blocked){exit 1}; exit 0
