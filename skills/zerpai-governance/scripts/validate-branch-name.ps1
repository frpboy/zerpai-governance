[CmdletBinding()]param([Parameter(Mandatory)][string]$Branch)
if($Branch -match '^(feature|fix|chore|docs|governance)/[A-Za-z0-9][A-Za-z0-9._-]*$'){exit 0}; Write-Error 'Invalid branch name: expected type/slug.';exit 1
