[CmdletBinding()]param([string]$RepoRoot=(Get-Location).Path,[int]$MaxFiles=25)
$files=@(git -C $RepoRoot diff --cached --name-only);if($files.Count -gt $MaxFiles){Write-Error "BLOCKED: $($files.Count) staged files exceeds $MaxFiles.";exit 1};if($files -match '(^|/)node_modules/|^AGENTS\.md$'){Write-Error 'BLOCKED: forbidden staged path.';exit 1};exit 0
