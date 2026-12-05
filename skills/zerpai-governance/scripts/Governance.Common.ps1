Set-StrictMode -Version Latest

function Get-GovernanceDataRoot {
  if ($env:ZERPAI_GOVERNANCE_DATA_DIR) { return $env:ZERPAI_GOVERNANCE_DATA_DIR }
  if ($env:XDG_STATE_HOME) { return (Join-Path $env:XDG_STATE_HOME 'zerpai-governance') }
  $base = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $HOME '.local\\state' }
  return (Join-Path $base 'ZERPAI\\governance')
}

function Resolve-GovernanceRepo([string]$Path,[string]$Label) {
  if (-not $Path) { return $null }
  if (-not (Test-Path -LiteralPath $Path)) { throw "$Label root not found: $Path" }
  $root = (git -C $Path rev-parse --show-toplevel 2>$null).Trim()
  if ($LASTEXITCODE -ne 0 -or -not $root) { throw "$Label is not a Git working tree: $Path" }
  $root = (Resolve-Path -LiteralPath $root).Path
  $remote = (git -C $root config --get remote.origin.url 2>$null).Trim()
  $head = (git -C $root rev-parse HEAD 2>$null).Trim()
  $branch = (git -C $root branch --show-current 2>$null).Trim()
  $dirty = @((git -C $root status --porcelain 2>$null)).Count
  [pscustomobject]@{ Label=$Label; Root=$root; Remote=$remote; Head=$head; Branch=$branch; DirtyCount=$dirty }
}

function Find-GovernanceRepo([string]$Explicit,[string]$EnvironmentName,[string]$Label) {
  $candidate = if ($Explicit) { $Explicit } elseif ([Environment]::GetEnvironmentVariable($EnvironmentName)) { [Environment]::GetEnvironmentVariable($EnvironmentName) } else { '' }
  if (-not $candidate) { return $null }
  return Resolve-GovernanceRepo $candidate $Label
}

function Get-GovernanceRepoKey($Repo) {
  $identity = "$($Repo.Remote)|$($Repo.Root)"
  $bytes = [Text.Encoding]::UTF8.GetBytes($identity)
  $hash = [Security.Cryptography.SHA256]::Create().ComputeHash($bytes)
  $suffix = ([BitConverter]::ToString($hash) -replace '-','').Substring(0,16).ToLowerInvariant()
  return ("{0}-{1}" -f (($Repo.Label).ToLowerInvariant()),$suffix)
}

function Get-GovernanceRepoDataDir($Repo) {
  $dir = Join-Path (Get-GovernanceDataRoot) (Get-GovernanceRepoKey $Repo)
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  return $dir
}

function Test-GovernanceAuthorizedRemote($Repo) {
  return $Repo.Remote -match '(?i)^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)(?:ZABNIX/(?:zerpai-new|zerpaiposnew|zabnix-cortex)|frpboy/zerpai-governance)(?:\.git)?$'
}


function Get-ConfiguredRepoLog($Repo) {
  $project=Resolve-GovernanceRepo $Repo.Root 'Project'
  $configPath=Join-Path (Join-Path (Get-GovernanceDataRoot) (Get-GovernanceRepoKey $project)) 'context-config.json'
  if(-not (Test-Path -LiteralPath $configPath -PathType Leaf)){throw 'BLOCKED: configured developer log required'}
  $config=Get-Content -Raw -LiteralPath $configPath|ConvertFrom-Json
  if($config.repository -cne $Repo.Root -or -not $config.logPath){throw 'BLOCKED: project log configuration does not match repository'}
  $item=Get-Item -LiteralPath $config.logPath -ErrorAction Stop
  if($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'BLOCKED: regular developer log required'}
  $prefix=$Repo.Root.TrimEnd('\','/')+[IO.Path]::DirectorySeparatorChar
  $comparison=if([IO.Path]::DirectorySeparatorChar -eq '\'){[StringComparison]::OrdinalIgnoreCase}else{[StringComparison]::Ordinal}
  if(-not $item.FullName.StartsWith($prefix,$comparison)){throw 'BLOCKED: append-only local exception requires an in-repository configured log; external logs need no exception'}
  $parent=$item.Directory
  while($parent -and -not $parent.FullName.Equals($Repo.Root,$comparison)){
    if($parent.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'BLOCKED: linked log directory unsupported'}
    $parent=$parent.Parent
  }
  if(-not $parent -or ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'BLOCKED: linked repository root unsupported'}
  $relative=$item.FullName.Substring($prefix.Length).Replace('\','/')
  if($relative -match '(^|/)(\.git|\.env[^/]*)(/|$)' -or $relative -notmatch '\.(md|txt|log)$'){throw 'BLOCKED: use a regular developer log text file'}
  return [pscustomobject]@{Path=$item.FullName;Relative=$relative}
}

function Get-LogIndexEntry($Repo,[string]$Relative) {
  $entry=((& git -C $Repo.Root ls-files --stage -- (':(literal)'+$Relative)) -join "`n")
  if($LASTEXITCODE -ne 0){throw 'BLOCKED: cannot inspect log index'}
  return $entry
}

function Test-LogBytePrefix([byte[]]$Before,[byte[]]$After) {
  if($After.Length -lt $Before.Length){return $false}
  for($i=0;$i -lt $Before.Length;$i++){if($Before[$i] -ne $After[$i]){return $false}}
  return $true
}


function Get-GovernanceHookConfig($Repo) {
  $effective=@(& git -C $Repo.Root config --get-all core.hooksPath 2>$null)
  if($LASTEXITCODE -notin 0,1){throw 'BLOCKED: cannot inspect effective Git hooks'}
  $local=@(& git -C $Repo.Root config --local --get-all core.hooksPath 2>$null)
  if($LASTEXITCODE -notin 0,1){throw 'BLOCKED: cannot inspect local Git hooks'}
  $default=((& git -C $Repo.Root rev-parse --git-path hooks)-join '').Trim()
  if($LASTEXITCODE -ne 0 -or -not $default){throw 'BLOCKED: cannot determine default Git hook path'}
  if(-not [IO.Path]::IsPathRooted($default)){$default=Join-Path $Repo.Root $default}
  $default=[IO.Path]::GetFullPath($default)
  $custom=@(if(Test-Path -LiteralPath $default){Get-ChildItem -LiteralPath $default -Force|Where-Object {$_.PSIsContainer -or $_.Name -notlike '*.sample'}})
  return [pscustomobject]@{Effective=$effective;Local=$local;DefaultPath=$default;DefaultCustomCount=$custom.Count}
}
