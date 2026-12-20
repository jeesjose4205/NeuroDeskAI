param([string]$Python312, [string]$Wheelhouse)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $root
try {
    $python = Join-Path $root '.venv\Scripts\python.exe'
    if (!(Test-Path -LiteralPath $python)) {
        if ($Python312) {
            & $Python312 -m venv .venv
        } else {
            & py -3.12 -m venv .venv
        }
        if ($LASTEXITCODE) { throw 'Install Python 3.12 x64 with the Python launcher.' }
    }
    & $python -c 'import sys, struct; assert sys.version_info[:2] == (3,12) and struct.calcsize(chr(80)) == 8'
    if ($LASTEXITCODE) { throw 'Expected a Python 3.12 x64 virtual environment.' }
    $sources = @()
    if ($Wheelhouse) { $sources = @('--no-index','--find-links',$Wheelhouse) }
    & $python -m pip install @sources -r requirements-dev.txt
    if ($LASTEXITCODE) { throw 'Installing dependencies failed.' }
    & $python -m pip check
    if ($LASTEXITCODE) { throw 'Dependency check failed.' }
    & $python -c "from app.store import Store; import PySide6.QtWidgets, psutil, sklearn, sounddevice, win32api, PIL, qrcode, docx, pypdfium2, faster_whisper; s=Store(); print('Data directory',s.root); s.close()"
    if ($LASTEXITCODE) { throw 'Runtime import check failed.' }
    foreach ($tool in 'tesseract','ollama','git','iscc') {
        $found = Get-Command $tool -ErrorAction SilentlyContinue
        if ($found) { Write-Host "$tool found at $($found.Source)" }
        else { Write-Host "$tool unavailable on PATH (optional)." }
    }
    Write-Host 'Setup finished. Run .\scripts\run.ps1 or Run-local.cmd.'
} finally { Pop-Location }
