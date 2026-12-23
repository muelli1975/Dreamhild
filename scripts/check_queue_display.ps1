param([Parameter(Mandatory)][string]$Package)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path $Package).Path
$dir = Join-Path $root 'work/queue-display'
New-Item $dir -ItemType Directory -Force | Out-Null
$p = Start-Process (Join-Path $root 'Dreamhild.exe') -ArgumentList '--queue-display-check' -PassThru
if (-not $p.WaitForExit(90000)) { $p.Kill(); throw 'Queue display check timed out' }
if (Test-Path "$dir/error.txt") { Get-Content "$dir/error.txt"; throw 'Queue display check failed' }
if ($p.ExitCode -ne 0 -or -not (Test-Path "$dir/result.json")) { throw 'No passing display check' }
Get-Content "$dir/result.json"
