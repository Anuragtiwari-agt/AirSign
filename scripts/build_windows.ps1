# Build standalone Windows AirSign.exe (--onedir) with Shutter Frame icon
$ErrorActionPreference = "Stop"

$Py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    throw "Virtual environment .venv not found. Create it first."
}

& $Py -m pip show pyinstaller | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing PyInstaller into .venv..."
    & $Py -m pip install "pyinstaller>=6.10"
}

Write-Host "Building dist\AirSign\AirSign.exe using packaging\airsign.spec ..."
& $Py -m PyInstaller --noconfirm --clean packaging\airsign.spec
Write-Host "Build complete: dist\AirSign\AirSign.exe (icon: assets\brand\airsign.ico)"
