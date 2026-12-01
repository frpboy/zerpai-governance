[CmdletBinding()] param([string]$ErpRoot='',[string]$PosRoot='')
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Continue'; $blocked=$false
function Result($State,$Name,$Detail) { Write-Output ("[{0}] {1}: {2}" -f $State,$Name,$Detail); if($State -eq 'BLOCKED'){ $script:blocked=$true } }
foreach($item in @(@{Name='ERP';Root=$ErpRoot;Env='ZERPAI_ERP_DIR'},@{Name='POS';Root=$PosRoot;Env='ZERPAI_POS_DIR'})) {
  try { $repo=Find-GovernanceRepo $item.Root $item.Env $item.Name; if($repo){ Result 'PASS' $item.Name "$($repo.Branch) @ $($repo.Head), dirty=$($repo.DirtyCount)" } else { Result 'BLOCKED' $item.Name 'Not supplied or configured' } } catch { Result 'BLOCKED' $item.Name $_.Exception.Message }
}
foreach($tool in 'git','node','npm','flutter','dart') { if(Get-Command $tool -ErrorAction SilentlyContinue){Result 'PASS' "Tool $tool" 'available'}else{Result 'BLOCKED' "Tool $tool" 'not on PATH'} }
if($blocked){exit 1}; exit 0
