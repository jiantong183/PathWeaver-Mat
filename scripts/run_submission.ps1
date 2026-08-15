param(
    [ValidateSet('preflight', 'test', 'offline', 'hea', 'gold-eval', 'viewer-test', 'all')]
    [string]$Action = 'all',
    [string]$PythonPath = 'python',
    [string]$NpmPath = 'npm',
    [string]$OutputRoot = ''
)

$ErrorActionPreference = 'Stop'
$demoRoot = Split-Path -Parent $PSScriptRoot
if (-not $OutputRoot) {
    $OutputRoot = Join-Path $demoRoot 'runs'
}
New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null

function Invoke-Preflight {
    $arguments = @((Join-Path $PSScriptRoot 'preflight_submission.py'), '--root', $demoRoot)
    if (Test-Path -LiteralPath (Join-Path $demoRoot 'VERSION.json')) {
        $arguments += '--strict-package'
    }
    & $PythonPath @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Submission preflight failed.' }
}

function Invoke-PythonTests {
    Push-Location $demoRoot
    try {
        & $PythonPath -m unittest discover -s tests -v
        if ($LASTEXITCODE -ne 0) { throw 'Python tests failed.' }
    }
    finally { Pop-Location }
}

function Invoke-OfflineRun {
    $output = Join-Path $OutputRoot 'submission-offline'
    & $PythonPath (Join-Path $demoRoot 'run_demo.py') run --mode offline --output $output
    if ($LASTEXITCODE -ne 0) { throw 'Offline run failed.' }
}

function Invoke-HeaRun {
    $output = Join-Path $OutputRoot 'submission-hea-smoke'
    & $PythonPath (Join-Path $demoRoot 'run_demo.py') run --mode offline `
        --profile (Join-Path $demoRoot 'config\profiles\high_entropy_alloy_mechanical_properties.json') `
        --output $output
    if ($LASTEXITCODE -ne 0) { throw 'HEA profile smoke run failed.' }
}

function Invoke-GoldEvaluation {
    & $PythonPath (Join-Path $demoRoot 'gold_standard\evaluate_gold_set.py') `
        --input (Join-Path $demoRoot 'gold_standard\annotations') `
        --output (Join-Path $OutputRoot 'gold-metrics.json')
    if ($LASTEXITCODE -ne 0) { throw 'Gold-set evaluation failed.' }
}

function Invoke-ViewerTests {
    $viewerRoot = Join-Path $demoRoot 'viewer'
    Push-Location $viewerRoot
    try {
        if (-not (Test-Path -LiteralPath 'node_modules')) {
            & $NpmPath ci --ignore-scripts --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
        }
        & $NpmPath run test
        if ($LASTEXITCODE -ne 0) { throw 'Viewer tests failed.' }
    }
    finally { Pop-Location }
}

switch ($Action) {
    'preflight' { Invoke-Preflight }
    'test' { Invoke-PythonTests }
    'offline' { Invoke-OfflineRun }
    'hea' { Invoke-HeaRun }
    'gold-eval' { Invoke-GoldEvaluation }
    'viewer-test' { Invoke-ViewerTests }
    'all' {
        Invoke-Preflight
        Invoke-PythonTests
        Invoke-OfflineRun
        Invoke-HeaRun
        Invoke-GoldEvaluation
        Invoke-ViewerTests
    }
}
