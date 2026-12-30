# Prépare les deux environnements verrouillés, importe l'historique MLflow s'il manque, puis lance tout.
# Au quotidien, la commande Python suffit : .\agent_env\.venv\Scripts\python.exe -m scripts.start_platform
param(
    [ValidateRange(1, 65535)][int]$Port = 8765,
    [ValidateRange(1, 65535)][int]$MlflowPort = 5000,
    [string]$VisionArchive,
    [string]$ScaniaTrainDir,
    [string]$Ai4iPackage,
    [string]$Ai4iIntegritySha256,
    [switch]$Ai4iExplain,
    [string]$Database,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$launchArgs = @('--port', $Port, '--mlflow-port', $MlflowPort)
foreach ($option in @(@('--vision-archive', $VisionArchive), @('--scania-train-dir', $ScaniaTrainDir), @('--ai4i-package', $Ai4iPackage), @('--database', $Database))) {
    if ($option[1]) { $launchArgs += @($option[0], $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($option[1])) }
}
if ($Ai4iIntegritySha256) { $launchArgs += @('--ai4i-integrity-sha256', $Ai4iIntegritySha256) }
if ($Ai4iExplain) { $launchArgs += '--ai4i-explain' }
if ($Check) { $launchArgs += '--check' }

Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    uv sync --locked --inexact --project agent_env --python 3.11.9
    if ($LASTEXITCODE) { throw "L'environnement de l'agent n'est pas prêt." }
    if (-not (Test-Path -LiteralPath 'data/processed/mlflow/mlflow.db')) { & (Join-Path $PSScriptRoot 'start_mlflow.ps1') -ImportOnly }
    & .\agent_env\.venv\Scripts\python.exe -m scripts.start_platform @launchArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
