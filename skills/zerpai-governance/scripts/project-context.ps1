[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('Discover','Configure','AppendLog','AppendContext')][string]$Action,
 [Parameter(Mandatory)][string]$RepoRoot,[string]$LogPath='', [string]$Text='', [switch]$DeveloperConfirmed,[string]$ScopePath='', [string]$RegistryBindingPath='', [string]$CortexQuery='', [switch]$CortexQueryApproved)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'
$repo=Resolve-GovernanceRepo $RepoRoot 'Project'
if(-not (Test-GovernanceAuthorizedRemote $repo)){throw 'BLOCKED: unauthorized repository'}
$dir=Get-GovernanceRepoDataDir $repo
$configPath=Join-Path $dir 'context-config.json';$contextPath=Join-Path $dir 'CONTEXT.md'
$ist=[TimeZoneInfo]::FindSystemTimeZoneById('India Standard Time')
$timestamp=[TimeZoneInfo]::ConvertTimeFromUtc([DateTime]::UtcNow,$ist).ToString('yyyy-MM-dd HH:mm:ss')+' IST (+05:30)'
function Append-Safely([string]$Path,[string]$Entry) {
 if(-not (Test-Path -LiteralPath $Path)){throw "BLOCKED: existing file required: $Path"}
 $stream=[IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 try {
  $original=New-Object byte[] $stream.Length;[void]$stream.Read($original,0,$original.Length)
  $encoding=if($original.Length -ge 2 -and $original[0] -eq 255 -and $original[1] -eq 254){[Text.UnicodeEncoding]::new($false,$false,$true)}elseif($original.Length -ge 2 -and $original[0] -eq 254 -and $original[1] -eq 255){[Text.UnicodeEncoding]::new($true,$false,$true)}else{[Text.UTF8Encoding]::new($false,$true)}
  $decoded=$encoding.GetString($original)
  $newline=if($decoded.Contains("`r`n")){"`r`n"}else{"`n"}
  $bytes=$encoding.GetBytes($newline+"[$timestamp] "+($Entry -replace "`r?`n",$newline)+$newline)
  $stream.Seek(0,[IO.SeekOrigin]::End)|Out-Null;$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)
  $stream.Seek(0,[IO.SeekOrigin]::Begin)|Out-Null;$after=New-Object byte[] $original.Length;[void]$stream.Read($after,0,$after.Length)
  for($i=0;$i -lt $original.Length;$i++){if($original[$i] -ne $after[$i]){throw 'BLOCKED: original byte prefix changed'}}
 } finally {$stream.Dispose()}
}
switch($Action){
 'Discover' {
  $registryContext=$null
  if($ScopePath -or $RegistryBindingPath){if(-not $ScopePath -or -not $RegistryBindingPath){throw 'BLOCKED: both scope and registry binding required'};$registryJson=& python (Join-Path $PSScriptRoot 'registry_client.py') --repo $repo.Root --scope $ScopePath --binding $RegistryBindingPath;if($LASTEXITCODE -ne 0){throw 'BLOCKED: current scope context unavailable'};$registryContext=$registryJson|ConvertFrom-Json}
  $cortexContext=$null
  if($CortexQuery){
    if(-not $CortexQueryApproved){throw 'BLOCKED: confirm sanitized Cortex search terms before sending'}
    $cortexJson=& python (Join-Path $PSScriptRoot 'cortex_context.py') --repo $repo.Root --query $CortexQuery --confirm-sanitized
    if($LASTEXITCODE -ne 0){throw 'BLOCKED: requested Cortex context unavailable; local context remains unchanged'}
    $cortexContext=$cortexJson|ConvertFrom-Json
  }
  $config=if(Test-Path -LiteralPath $configPath){Get-Content -Raw -LiteralPath $configPath|ConvertFrom-Json}else{$null}
  $revision=@(if(Test-Path -LiteralPath $contextPath){Select-String -LiteralPath $contextPath -Pattern '^Verified revision: ([0-9a-f]+)$'|Select-Object -Last 1})
  $recorded=if($revision.Count){$revision[0].Matches[0].Groups[1].Value}else{''}
  [pscustomobject]@{repository=$repo.Root;branch=$repo.Branch;head=$repo.Head;remote=$repo.Remote;dirtyCount=$repo.DirtyCount;contextPath=$contextPath;contextExists=(Test-Path -LiteralPath $contextPath);recordedRevision=$recorded;contextStale=($recorded -ne $repo.Head);logPath=if($config){$config.logPath}else{''};logConfirmationRequired=$true;timestamp=$timestamp;registryContext=$registryContext;cortexContext=$cortexContext}|ConvertTo-Json -Depth 10
 }
 'Configure' {
  if(-not $DeveloperConfirmed -or -not $LogPath){throw 'BLOCKED: explicit developer confirmation and log path are required'}
  if(-not (Test-Path -LiteralPath $LogPath)){$newLog=[IO.File]::Open($LogPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);$newLog.Dispose()}
  @{logPath=(Resolve-Path -LiteralPath $LogPath).Path;repository=$repo.Root}|ConvertTo-Json|Set-Content -LiteralPath $configPath -Encoding utf8
 }
 'AppendLog' {
  if(-not $DeveloperConfirmed -or -not (Test-Path -LiteralPath $configPath) -or -not $Text){throw 'BLOCKED: confirmed log configuration and entry required'}
  $config=Get-Content -Raw -LiteralPath $configPath|ConvertFrom-Json;Append-Safely $config.logPath $Text
 }
 'AppendContext' {
  if(-not $Text){throw 'BLOCKED: verified context entry required'}
  if(-not (Test-Path -LiteralPath $contextPath)){
   try {$created=[IO.File]::Open($contextPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);try{$heading=[Text.Encoding]::UTF8.GetBytes('# Project context');$created.Write($heading,0,$heading.Length);$created.Flush($true)}finally{$created.Dispose()}} catch [IO.IOException] {throw 'BLOCKED: concurrent context creation; retry after reviewing the existing context'}
  }
  Append-Safely $contextPath ($Text+"`nVerified revision: $($repo.Head)")
 }
}
