[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$RepoRoot,
  [Parameter(Mandatory)][string]$TaskId,
  [Parameter(Mandatory)][string]$RequestedOutcome,
  [Parameter(Mandatory)][string[]]$AuthorizedFile,
  [string[]]$RelevantRegion=@(), [string[]]$RequiredTest=@(), [string[]]$ExplicitExclusion=@(),
  [string[]]$ProtectedPattern=@('(^|/)(\.github/|\.gitlab/|\.env($|\.)|prisma/|migrations?/|node_modules/)'),
  [string]$ScopePath='', [string]$RegistryBindingPath='', [string[]]$AuthorizedDeletedFile=@(), [switch]$AllowConfirmedLogAppend, [switch]$DeveloperConfirmed
)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'
$repo=Resolve-GovernanceRepo $RepoRoot 'Repository'
if(-not $RegistryBindingPath){$RegistryBindingPath=$env:ZERPAI_ZMIRS_BINDING_PATH}
if($RegistryBindingPath){$RegistryBindingPath=(Resolve-Path -LiteralPath $RegistryBindingPath -ErrorAction Stop).Path}
if($env:ZERPAI_ZMIRS_REQUIRE_REGISTRY -eq '1' -and -not $RegistryBindingPath){throw 'BLOCKED: current ZMIRS registry binding required'}
if($RegistryBindingPath -and $repo.DirtyCount -ne 0){throw 'BLOCKED: registry-bound scope requires isolated clean starting worktree'}
if(-not (Test-GovernanceAuthorizedRemote $repo)){throw 'BLOCKED: repository remote is not authorized for ZERPAI governance'}
if(-not $ScopePath){$ScopePath=Join-Path (Join-Path (Get-GovernanceRepoDataDir $repo) 'change-scopes') "$TaskId.json"}
$resolvedScope=[IO.Path]::GetFullPath($ScopePath)
if($resolvedScope.StartsWith($repo.Root.TrimEnd('\','/')+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'BLOCKED: task scope must be outside the application repository'}
if(Test-Path -LiteralPath $ScopePath){throw 'BLOCKED: task scope already exists and must not be overwritten'}
$parent=Split-Path -Parent $ScopePath; New-Item -ItemType Directory -Force -Path $parent|Out-Null
function GitText([string[]]$GitArgs){$v=& git -C $repo.Root @GitArgs; if($LASTEXITCODE){throw "git $GitArgs failed"}; return ($v -join "`n")}
$untracked=@(& git -C $repo.Root ls-files --others --exclude-standard)
$untrackedContent=@{}; foreach($file in $untracked){$untrackedContent[$file]=[Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $repo.Root $file)))}
$developerFiles=@((& git -C $repo.Root diff --cached --name-only)+(& git -C $repo.Root diff --name-only)|Sort-Object -Unique)
$stagedFiles=@(& git -C $repo.Root diff --cached --name-only)
$stagedEntries=@{}; foreach($file in $stagedFiles){$stagedEntries[$file]=((& git -C $repo.Root ls-files --stage -- $file) -join "`n")}
$developerContent=@{}; foreach($file in $developerFiles){$path=Join-Path $repo.Root $file;if(Test-Path -LiteralPath $path){$developerContent[$file]=[Convert]::ToBase64String([IO.File]::ReadAllBytes($path))}}
foreach($file in $AuthorizedDeletedFile){if($file -cnotin $AuthorizedFile){throw 'BLOCKED: deletion authorization must refer to an authorized file'}}
$appendOnlyLog=$null
if($AllowConfirmedLogAppend){
 if(-not $DeveloperConfirmed -or $RegistryBindingPath){throw 'BLOCKED: confirmed local log append is non-registry only; use external log in registry mode'}
 $log=Get-ConfiguredRepoLog $repo
 foreach($pattern in $ExplicitExclusion){if($log.Relative -like $pattern){throw 'BLOCKED: developer log is explicitly excluded'}}
 if($log.Relative -cin $AuthorizedFile -or $log.Relative -cin $AuthorizedDeletedFile){throw 'BLOCKED: log append must remain separate from application scope'}
 $appendOnlyLog=[ordered]@{relativePath=$log.Relative;baselineBytes=[Convert]::ToBase64String([IO.File]::ReadAllBytes($log.Path));indexEntry=(Get-LogIndexEntry $repo $log.Relative);developerConfirmed=$true}
}
$record=[ordered]@{
 schemaVersion=1; taskId=$TaskId; createdAt=(Get-Date).ToString('o'); repository=[ordered]@{root=$repo.Root;remote=$repo.Remote}; branch=$repo.Branch; startingHead=$repo.Head; requestedOutcome=$RequestedOutcome
 baseline=[ordered]@{status=(GitText @('status','--porcelain=v1'));stagedPatch=(GitText @('diff','--cached','--binary'));unstagedPatch=(GitText @('diff','--binary'));untracked=$untracked;untrackedContent=$untrackedContent;developerFiles=$developerFiles;developerContent=$developerContent;stagedEntries=$stagedEntries}
 appendOnlyLog=$appendOnlyLog; registryBindingPath=$RegistryBindingPath; authorizedFiles=$AuthorizedFile; authorizedDeletedFiles=$AuthorizedDeletedFile; relevantRegions=$RelevantRegion; requiredTests=$RequiredTest; explicitExclusions=$ExplicitExclusion; protectedPatterns=$ProtectedPattern; expansions=@()
}
$bytes=[Text.UTF8Encoding]::new($false).GetBytes(($record|ConvertTo-Json -Depth 10))
$sha=[Security.Cryptography.SHA256]::Create()
try{$scopeDigest=([BitConverter]::ToString($sha.ComputeHash($bytes)) -replace '-','').ToLowerInvariant()}finally{$sha.Dispose()}
$stream=[IO.File]::Open($resolvedScope,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
if($RegistryBindingPath){
  & python (Join-Path $PSScriptRoot 'registry_client.py') --repo $repo.Root --scope $resolvedScope --binding $RegistryBindingPath --scope-sha256 $scopeDigest
  if($LASTEXITCODE -ne 0){throw 'BLOCKED: registry scope verification failed; retain scope record for reconciliation, do not write application files'}
}
Write-Output "Scope initialized outside repository: $ScopePath"
