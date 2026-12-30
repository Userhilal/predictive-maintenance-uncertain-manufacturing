param(
    [Parameter(Mandatory=$true)][string]$Model,
    [switch]$VerifiedFree,
    [int]$Port = 8768
)
$ErrorActionPreference = 'Stop'
if (-not $VerifiedFree) { throw 'Vérifiez le plan Free, absence de facturation et quotas dans console.groq.com/settings/limits, puis utilisez -VerifiedFree.' }
if ($Model -notmatch '^[a-zA-Z0-9_./-]+$') { throw 'Identifiant de modèle invalide.' }
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskNames = @('GROQ_API_KEY','GROQ_TEXT_MODEL','GROQ_VISION_MODEL','GROQ_ALLOW_AGENT','GROQ_FREE_ACCOUNT_VERIFIED','AGENT_LLM_MODEL','MANUFACTURING_RAG_CONFIG','GROQ_ALLOW_PUBLIC_PDF_EXCERPTS','GROQ_ALLOW_IMAGE_UPLOADS')
$taskPrevious = @{}
foreach ($taskName in $taskNames) { $taskPrevious[$taskName] = [Environment]::GetEnvironmentVariable($taskName,'Process') }
Push-Location $taskRoot
try {
    $taskSecret = Read-Host 'Clé Groq (masquée, jamais enregistrée sur disque)' -AsSecureString
    $env:GROQ_API_KEY = [System.Net.NetworkCredential]::new('', $taskSecret).Password
    $env:GROQ_TEXT_MODEL = $Model
    $env:GROQ_VISION_MODEL = ''
    $env:GROQ_ALLOW_AGENT = '1'
    $env:GROQ_FREE_ACCOUNT_VERIFIED = '1'
    $env:AGENT_LLM_MODEL = ''
    $env:GROQ_ALLOW_PUBLIC_PDF_EXCERPTS = '0'
    $env:GROQ_ALLOW_IMAGE_UPLOADS = '0'
    $env:MANUFACTURING_RAG_CONFIG = 'configs/manufacturing_rag_round2_frozen.json'
    & .\agent_env\.venv\Scripts\python.exe -m dashboard.server --port $Port --database data/processed/agent_finalisation/app.sqlite3
} finally {
    foreach ($taskName in $taskNames) { [Environment]::SetEnvironmentVariable($taskName,$taskPrevious[$taskName],'Process') }
    if ($taskSecret) { $taskSecret.Dispose() }
    Pop-Location
}
