$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    & .\.venv\Scripts\python.exe -m tools.release installer
    if ($LASTEXITCODE) { throw 'Release stage failed.' }
} finally { Pop-Location }
