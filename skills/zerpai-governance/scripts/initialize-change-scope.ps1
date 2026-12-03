[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$RepoRoot,
  [Parameter(Mandatory)][string]$TaskId,
  [Parameter(Mandatory)][string]$RequestedOutcome,
  [Parameter(Mandatory)][string[]]$AuthorizedFile,
  [string[]]$RelevantRegion=@(), [string[]]$RequiredTest=@(), [string[]]$ExplicitExclusion=@(),
  [string[]]$ProtectedPattern=@('(^|/)(\.github/|\.gitlab/|\.env($|\.)|prisma/|migrations?/|node_modules/)'),
  [string]$ScopePath=''
)
. (Join-Path $PSScriptRoot 'Governance.Common.ps1')
$ErrorActionPreference='Stop'
$repo=Resolve-GovernanceRepo $RepoRoot 'Repository'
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
$record=[ordered]@{
 schemaVersion=1; taskId=$TaskId; createdAt=(Get-Date).ToString('o'); repository=[ordered]@{root=$repo.Root;remote=$repo.Remote}; branch=$repo.Branch; startingHead=$repo.Head; requestedOutcome=$RequestedOutcome
 baseline=[ordered]@{status=(GitText @('status','--porcelain=v1'));stagedPatch=(GitText @('diff','--cached','--binary'));unstagedPatch=(GitText @('diff','--binary'));untracked=$untracked;untrackedContent=$untrackedContent;developerFiles=$developerFiles;developerContent=$developerContent;stagedEntries=$stagedEntries}
 authorizedFiles=$AuthorizedFile; authorizedDeletedFiles=@(); relevantRegions=$RelevantRegion; requiredTests=$RequiredTest; explicitExclusions=$ExplicitExclusion; protectedPatterns=$ProtectedPattern; expansions=@()
}
$record|ConvertTo-Json -Depth 10|Set-Content -LiteralPath $ScopePath -Encoding utf8
Write-Output "Scope initialized outside repository: $ScopePath"
