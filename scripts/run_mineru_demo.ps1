param(
    [string]$InputPath = "demo\data\pdfs\pathflow-2022.pdf",
    [string]$DocId = "pathflow-2022",
    [string]$OutputRoot = "demo\data\parsed-mineru",
    [string]$ModelSource = "modelscope"
)

$ErrorActionPreference = "Stop"
$workspace = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$substExe = Join-Path $env:SystemRoot "System32\subst.exe"
$driveLetter = $null

foreach ($candidate in @("P", "R", "S", "T")) {
    if (-not (Get-PSDrive -Name $candidate -ErrorAction SilentlyContinue)) {
        $driveLetter = $candidate
        break
    }
}
if (-not $driveLetter) {
    throw "No free drive letter is available from P, R, S, T."
}

& $substExe "${driveLetter}:" $workspace
if ($LASTEXITCODE -ne 0) {
    throw "Failed to map the workspace to ${driveLetter}:"
}

try {
    $mappedRoot = "${driveLetter}:\"
    $python = Join-Path $mappedRoot "demo\.venv-mineru\Scripts\python.exe"
    $runner = Join-Path $mappedRoot "demo\run_demo.py"
    $mappedInput = Join-Path $mappedRoot $InputPath
    $mappedOutput = Join-Path $mappedRoot $OutputRoot

    if (-not (Test-Path -LiteralPath $python)) {
        throw "MinerU Python environment not found: $python"
    }
    if (-not (Test-Path -LiteralPath $mappedInput)) {
        throw "Input PDF not found: $mappedInput"
    }

    $env:MINERU_MODEL_SOURCE = $ModelSource
    & $python $runner parse-pdf `
        --input $mappedInput `
        --doc-id $DocId `
        --output-root $mappedOutput `
        --backend mineru
    if ($LASTEXITCODE -ne 0) {
        throw "MinerU Demo parsing failed with exit code $LASTEXITCODE"
    }
}
finally {
    & $substExe "${driveLetter}:" /D
}
