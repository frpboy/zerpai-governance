<# Historical-reference locator. Does not write to application repositories. #>
[CmdletBinding()] param()
$root = Split-Path -Parent $PSScriptRoot
Write-Output "Historical ERP references: $(Join-Path $root 'references\\erp')"
Write-Output "Historical POS references: $(Join-Path $root 'references\\pos')"
Write-Output 'No governance files were imported into an application repository.'
