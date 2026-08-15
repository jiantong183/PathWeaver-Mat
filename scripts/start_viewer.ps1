$ErrorActionPreference = 'Stop'

$demoRoot = Split-Path -Parent $PSScriptRoot
$viewerRoot = Join-Path $demoRoot 'viewer'

python (Join-Path $PSScriptRoot 'build_viewer_data.py')

Push-Location $viewerRoot
try {
    if (-not (Test-Path -LiteralPath 'node_modules')) {
        npm ci --ignore-scripts --no-audit --no-fund
    }
    npm run dev
}
finally {
    Pop-Location
}
