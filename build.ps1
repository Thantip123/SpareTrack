$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    $python = Join-Path (Split-Path $PSScriptRoot -Parent) ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) { throw "Create the .venv first. See README_TH.md." }
}
& $python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }
& $python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
& $python -m PyInstaller --noconfirm --clean --onefile --windowed --name SpareTrack --icon assets/sparetrack.ico --add-data "assets;assets" main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }
$exe = Join-Path $PSScriptRoot "dist\SpareTrack.exe"
$report = Join-Path $PSScriptRoot "dist\self-test-$([guid]::NewGuid().ToString('N')).json"
# GUI subsystem executable: use Start-Process -Wait to obtain its actual exit code.
$process = Start-Process -FilePath $exe -ArgumentList @("--self-test", ('"' + $report + '"')) -Wait -PassThru
if (-not (Test-Path $report)) { throw "Packaged self-test did not create a report" }
Get-Content $report
if ($process.ExitCode -ne 0 -or (Get-Content $report -Raw | ConvertFrom-Json).status -ne "ok") {
    throw "Packaged self-test failed. See $report"
}
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  SpareTrack.exe" | Set-Content -Encoding ascii (Join-Path $PSScriptRoot "dist\SHA256SUMS.txt")
Write-Host "Created dist\SpareTrack.exe. Packaged self-test passed; manually verify GUI and PDF on Windows before publishing."
