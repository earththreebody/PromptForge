# scripts/build_exe.ps1
$ErrorActionPreference = "Stop"

Write-Host "Starting build process..."

# 1. Clean previous builds
if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist") { Remove-Item "dist" -Recurse -Force }
if (Test-Path "PromptForge.spec") { Remove-Item "PromptForge.spec" -Force }

# 2. Determine Python Executable
$VenvPython = ".\.venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $PythonExe = $VenvPython
    Write-Host "Using venv python: $PythonExe"
} else {
    $PythonExe = "python"
    Write-Host "Using system python: $PythonExe"
}

# 3. Build command
# We use launcher.py as entry point
# We include src/promptforge/assets folder
Write-Host "Running PyInstaller..."

# Add --noupx to prevent DLL corruption which often causes "ImportError: DLL load failed" with Qt
& $PythonExe -m PyInstaller --noconfirm --clean --windowed --onefile --noupx `
    --name "PromptForge" `
    --add-data "src/promptforge/assets;promptforge/assets" `
    --paths "src" `
    --hidden-import "PySide6.QtXml" `
    launcher.py

if ($LASTEXITCODE -eq 0) {
    Write-Host "Build successful! Executable is in dist/PromptForge/"
} else {
    Write-Error "Build failed!"
}
