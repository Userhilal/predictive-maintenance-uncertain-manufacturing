# Lance les services Windows de Maintenance Lab sur la boucle locale.
param(
    [ValidateRange(1, 65535)][int]$Port = 8765,
    [ValidateRange(1, 65535)][int]$MlflowPort = 5000,
    [string]$VisionArchive,
    [string]$ScaniaTrainDir,
    [string]$Ai4iPackage,
    [string]$Ai4iIntegritySha256,
    [switch]$Ai4iExplain,
    [string]$EnvFile,
    [string]$Database
)

$ErrorActionPreference = 'Stop'
if ($Port -eq $MlflowPort) { throw 'Choisissez deux ports différents pour Maintenance Lab et MLflow.' }
if ([bool]$Ai4iPackage -ne [bool]$Ai4iIntegritySha256 -or ($Ai4iExplain -and !$Ai4iPackage)) {
    throw 'Pour charger H1, fournissez son dossier et son empreinte SHA-256.'
}

$dashboardArgs = @{ Port = $Port; Agent = $true }
$defaultArchive = Join-Path (Split-Path -Parent $PSScriptRoot) 'data/raw/industrial_fault_images.zip'
if (!$VisionArchive -and (Test-Path -LiteralPath $defaultArchive -PathType Leaf)) { $VisionArchive = $defaultArchive }
foreach ($name in @('VisionArchive', 'ScaniaTrainDir', 'Ai4iPackage', 'Ai4iIntegritySha256', 'Ai4iExplain', 'EnvFile', 'Database')) {
    $value = Get-Variable -Name $name -ValueOnly
    if ($value) { $dashboardArgs[$name] = $value }
}

# Fail before MLflow imports anything if either requested port is taken.
foreach ($binding in @(@{ Port = $Port; Option = '-Port' }, @{ Port = $MlflowPort; Option = '-MlflowPort' })) {
    $probe = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $binding.Port)
    try { $probe.Start() } catch { throw "Le port $($binding.Port) est déjà utilisé. Utilisez $($binding.Option)." } finally { $probe.Stop() }
}

$env:OPENBLAS_NUM_THREADS = '2'
$env:OMP_NUM_THREADS = '2'
$env:MAINTENANCE_LAB_MLFLOW_PORT = [string]$MlflowPort
$mlflow = Start-Job -ScriptBlock {
    param($launcher, $port)
    & $launcher -Import -Port $port
    if ($LASTEXITCODE) { throw "Le lanceur MLflow s'est arrêté (code $LASTEXITCODE)." }
} -ArgumentList (Join-Path $PSScriptRoot 'start_mlflow.ps1'), $MlflowPort

try {
    Write-Host 'Démarrage du registre MLflow. Le premier import peut prendre quelques minutes.'
    $health = "http://127.0.0.1:$MlflowPort/health"
    $deadline = [DateTime]::UtcNow.AddMinutes(5)
    $ready = $false
    while ([DateTime]::UtcNow -lt $deadline -and $mlflow.State -eq 'Running') {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri $health -TimeoutSec 2
            $ready = $response.StatusCode -eq 200 -and $response.Content -eq 'OK'
        } catch { }
        if ($ready) { break }
        Start-Sleep -Seconds 1
    }
    if (!$ready) {
        Receive-Job $mlflow -ErrorAction Continue
        throw "MLflow n'a pas répondu. Vérifiez son installation ou le port choisi."
    }
    Write-Host "Suivi des expériences : http://127.0.0.1:$MlflowPort/"
    & (Join-Path $PSScriptRoot 'start_dashboard.ps1') @dashboardArgs
    exit $LASTEXITCODE
} finally {
    Stop-Job $mlflow
    Remove-Job $mlflow
}
