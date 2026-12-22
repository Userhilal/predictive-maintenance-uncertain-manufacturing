param(
    [ValidateRange(1, 65535)][int]$Port = 8765,
    [string]$VisionArchive,
    [string]$ScaniaTrainDir,
    [string]$Ai4iPackage,
    [string]$Ai4iIntegritySha256,
    [switch]$Ai4iExplain,
    [string]$VerifiedPython,
    [string]$EnvFile
)

$ErrorActionPreference = 'Stop'
if ($EnvFile) {
    $allowedKeys = @('GROQ_API_KEY', 'GROQ_TEXT_MODEL', 'GROQ_VISION_MODEL',
        'GROQ_TIMEOUT_SECONDS', 'GROQ_ALLOW_PUBLIC_PDF_EXCERPTS', 'GROQ_ALLOW_IMAGE_UPLOADS',
        'RAG_ENABLE_LOCAL_HYBRID')
    foreach ($line in Get-Content -LiteralPath $EnvFile) {
        if ($line -match '^\s*([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$' -and $allowedKeys -contains $Matches[1]) {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
        }
    }
}

$launchArgs = @('-m', 'dashboard.server', '--port', $Port)
if ($VisionArchive) { $launchArgs += @('--vision-archive', (Resolve-Path -LiteralPath $VisionArchive).Path) }
if ($ScaniaTrainDir) { $launchArgs += @('--scania-train-dir', (Resolve-Path -LiteralPath $ScaniaTrainDir).Path) }
if ($Ai4iPackage) { $launchArgs += @('--ai4i-package', (Resolve-Path -LiteralPath $Ai4iPackage).Path) }
if ($Ai4iIntegritySha256) { $launchArgs += @('--ai4i-integrity-sha256', $Ai4iIntegritySha256) }
if ($Ai4iExplain) { $launchArgs += '--ai4i-explain' }
if ($VerifiedPython) { $VerifiedPython = (Resolve-Path -LiteralPath $VerifiedPython).Path }

Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($VerifiedPython) {
        & $VerifiedPython @launchArgs
    } else {
        uv run --locked --python 3.11.9 --group plots python @launchArgs
    }
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
