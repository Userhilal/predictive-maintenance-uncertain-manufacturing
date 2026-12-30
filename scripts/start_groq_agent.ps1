param(
    [ValidateSet('openai/gpt-oss-20b')][string]$Model = 'openai/gpt-oss-20b',
    [switch]$VerifiedFree,
    [int]$Port = 8768
)
$ErrorActionPreference = 'Stop'
if (-not $VerifiedFree) { throw 'Vérifiez le plan Free, absence de facturation et quotas dans console.groq.com/settings/limits, puis utilisez -VerifiedFree.' }
if ($Model -notmatch '^[a-zA-Z0-9_./-]+$') { throw 'Identifiant de modèle invalide.' }
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskNames = @('GROQ_API_KEY','GROQ_TEXT_MODEL','GROQ_VISION_MODEL','GROQ_ALLOW_AGENT','GROQ_FREE_ACCOUNT_VERIFIED','GROQ_PROJECT_VERIFIED','AGENT_LLM_MODEL','MANUFACTURING_RAG_CONFIG','GROQ_ALLOW_PUBLIC_PDF_EXCERPTS','GROQ_ALLOW_IMAGE_UPLOADS')
$taskPrevious = @{}
foreach ($taskName in $taskNames) { $taskPrevious[$taskName] = [Environment]::GetEnvironmentVariable($taskName,'Process') }
Push-Location $taskRoot
try {
    Write-Host 'Dans Groq Console, sélectionnez le projet auquel appartient la clé.'
    Write-Host 'Vérifiez que openai/gpt-oss-20b est autorisé dans les permissions du projet.'
    Write-Host "Vérifiez les quotas DU PROJET (ils peuvent être plus restrictifs que ceux de l'organisation)."
    $taskProjectCheck = Read-Host 'Projet vérifié, modèle autorisé, quotas contrôlés ? Tapez OUI pour continuer'
    if ($taskProjectCheck -cne 'OUI') { throw 'Aucun appel effectué : contrôle du projet requis.' }
    $taskSecret = Read-Host 'Clé Groq (masquée, jamais enregistrée sur disque)' -AsSecureString
    $env:GROQ_API_KEY = [System.Net.NetworkCredential]::new('', $taskSecret).Password
    $env:GROQ_TEXT_MODEL = $Model
    $env:GROQ_VISION_MODEL = ''
    $env:GROQ_ALLOW_AGENT = '1'
    $env:GROQ_FREE_ACCOUNT_VERIFIED = '1'
    $env:GROQ_PROJECT_VERIFIED = '1'
    $env:AGENT_LLM_MODEL = ''
    $env:GROQ_ALLOW_PUBLIC_PDF_EXCERPTS = '0'
    $env:GROQ_ALLOW_IMAGE_UPLOADS = '0'
    $env:MANUFACTURING_RAG_CONFIG = 'configs/manufacturing_rag_round2_frozen.json'
    & .\agent_env\.venv\Scripts\python.exe -m scripts.check_groq_access --model $Model
    if ($LASTEXITCODE -ne 0) { throw 'Précontrôle Groq non validé. Aucune génération effectuée.' }
    Write-Host 'Précontrôle terminé sans génération. Laissez cette fenêtre ouverte.'
    Write-Host "Dashboard : http://127.0.0.1:$Port/ ; consentement distant désactivé par défaut."
    & .\agent_env\.venv\Scripts\python.exe -m dashboard.server --port $Port --database data/processed/agent_finalisation/app.sqlite3
} finally {
    foreach ($taskName in $taskNames) { [Environment]::SetEnvironmentVariable($taskName,$taskPrevious[$taskName],'Process') }
    if ($taskSecret) { $taskSecret.Dispose() }
    Pop-Location
}
