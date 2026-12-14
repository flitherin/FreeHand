param(
    [string]$Distribution = 'Ubuntu',
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$wslArgs = @('-d', $Distribution, '--exec', 'env', 'PYTHONPATH=src', '.venv/bin/python', '-m', 'freehand')
if ($Check) {
    & wsl.exe @wslArgs --version
    exit $LASTEXITCODE
}
$reply = & wsl.exe @wslArgs web --background
if ($LASTEXITCODE -ne 0) {
    throw 'Run uv sync in this folder inside WSL, then try again.'
}
try {
    $address = ($reply | ConvertFrom-Json).url
    if ($address -notmatch '^http://127\.0\.0\.1:[0-9]+/\?token=[a-zA-Z0-9_-]+$') {
        throw 'Unexpected address.'
    }
    Start-Process -FilePath $address
} catch {
    throw 'Could not open the local Freehand window.'
}
