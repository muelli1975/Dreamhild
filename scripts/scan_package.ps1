param([Parameter(Mandatory)][string]$Package)
$ErrorActionPreference = 'Stop'
$packagePath = (Resolve-Path -LiteralPath $Package).Path
$status = Get-MpComputerStatus
if (!$status.AntivirusEnabled) { throw 'Microsoft Defender is unavailable' }
# Definitions on a fresh runner are often already up to date. Updating
# them unnecessarily can restart Defender while its scan is starting.
if (!$status.AntivirusSignatureLastUpdated -or $status.AntivirusSignatureLastUpdated -lt (Get-Date).AddDays(-1)) {
  Update-MpSignature -ErrorAction Continue
  for ($attempt=0; $attempt -lt 24; $attempt++) {
    $status = Get-MpComputerStatus -ErrorAction SilentlyContinue
    if ($status.AntivirusEnabled -and $status.AntivirusSignatureLastUpdated -ge (Get-Date).AddDays(-1)) { break }
    Start-Sleep -Seconds 5
  }
  if (!$status.AntivirusEnabled -or $status.AntivirusSignatureLastUpdated -lt (Get-Date).AddDays(-1)) { throw 'Defender definitions unavailable or stale' }
}
$status | Format-List AntivirusEnabled,AntivirusSignatureVersion,AntivirusSignatureLastUpdated
$defender = Get-ChildItem "$env:ProgramData/Microsoft/Windows Defender/Platform/*/MpCmdRun.exe" -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($defender) { $scanner = $defender.FullName }
else { $scanner = "$env:ProgramFiles/Windows Defender/MpCmdRun.exe" }
if (-not (Test-Path $scanner)) { throw 'Defender command line scanner is missing' }
& $scanner -Scan -ScanType 3 -File $packagePath -DisableRemediation
if ($LASTEXITCODE -ne 0) { throw "Microsoft Defender scan returned $LASTEXITCODE" }
Write-Output "Defender completed the scan of $packagePath without detections."
