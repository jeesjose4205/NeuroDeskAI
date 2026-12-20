$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $python = '.\.venv\Scripts\python.exe'
    & $python -B main.py @args
    if ($LASTEXITCODE) { throw "NeuroDeskAI exited with code $LASTEXITCODE." }
} finally { Pop-Location }
