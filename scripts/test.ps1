$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$previous = $env:QT_QPA_PLATFORM
try {
    $env:QT_QPA_PLATFORM = 'offscreen'
    $python = '.\.venv\Scripts\python.exe'
    & $python -m pip check
    if ($LASTEXITCODE) { throw 'Dependency check failed.' }
    & $python -m pytest @args
    if ($LASTEXITCODE) { throw 'Unit tests failed.' }
    & $python -B main.py --smoke
    if ($LASTEXITCODE) { throw 'Startup smoke test failed.' }
} finally {
    $env:QT_QPA_PLATFORM = $previous
    Pop-Location
}
