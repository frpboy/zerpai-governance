[CmdletBinding()]param([Parameter(Mandatory)][string]$MessageFile)
$first=(Get-Content -LiteralPath $MessageFile|Where-Object {$_ -notmatch '^#'}|Select-Object -First 1);if($first -match '^(feat|fix|docs|test|chore|refactor|governance)(\(.+\))?: .{3,}$'){exit 0};Write-Error 'Invalid commit message: use conventional type: summary.';exit 1
