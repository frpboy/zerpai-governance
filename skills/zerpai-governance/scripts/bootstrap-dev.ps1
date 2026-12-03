<# Standalone, non-mutating environment bootstrap. #>
[CmdletBinding()] param([string]$ErpRoot="",[string]$PosRoot="")
$ErrorActionPreference='Stop'
& (Join-Path $PSScriptRoot 'preflight.ps1') -ErpRoot $ErpRoot -PosRoot $PosRoot
exit $LASTEXITCODE
