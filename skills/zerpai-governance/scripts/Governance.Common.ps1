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
