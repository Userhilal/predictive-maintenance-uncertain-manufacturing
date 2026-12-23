# Import the documented results, then serve MLflow on this computer only.
param([switch]$Import, [switch]$ImportOnly)

$ErrorActionPreference = 'Stop'
$env:MLFLOW_DISABLE_TELEMETRY = 'true'
$env:DO_NOT_TRACK = 'true'
$env:MLFLOW_DISABLE_AGENT_HINT = '1'

Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($Import -or $ImportOnly) {
        uv run --locked --project mlops_env --python 3.11.9 python -m scripts.import_mlflow_history
        if ($LASTEXITCODE -ne 0 -or $ImportOnly) { exit $LASTEXITCODE }
    }
    $store = Join-Path (Get-Location) 'data\processed\mlflow'
    if (-not (Test-Path -LiteralPath (Join-Path $store 'mlflow.db'))) { throw 'Nothing is imported yet. Add -Import.' }
    if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) { throw 'Port 5000 is already used on this computer.' }
    $path = $store.Replace('\', '/')
    Write-Host 'MLflow at http://127.0.0.1:5000/ (Ctrl+C to stop)'
    uv run --locked --project mlops_env --python 3.11.9 mlflow server --host 127.0.0.1 --port 5000 `
        --backend-store-uri "sqlite:///$path/mlflow.db" --default-artifact-root "file:///$path/artifacts" --workers 1
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
