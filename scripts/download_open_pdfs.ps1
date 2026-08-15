$ErrorActionPreference = 'Stop'

$demoRoot = Split-Path -Parent $PSScriptRoot
$targetDir = Join-Path $demoRoot 'data\pdfs'
New-Item -ItemType Directory -Path $targetDir -Force | Out-Null

Invoke-WebRequest `
    -Uri 'https://proceedings.mlr.press/v180/liu22b/liu22b.pdf' `
    -UseBasicParsing `
    -OutFile (Join-Path $targetDir 'pathflow-2022.pdf')

Invoke-WebRequest `
    -Uri 'https://arxiv.org/pdf/1406.1512' `
    -UseBasicParsing `
    -OutFile (Join-Path $targetDir 'idpp-2014.pdf')

Get-ChildItem -LiteralPath $targetDir -Filter '*.pdf' | Select-Object Name, Length, LastWriteTime
