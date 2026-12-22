<#
.SYNOPSIS
Restaure les quatre paquets de modèles reçus de Hind, après contrôle de leurs empreintes.

.DESCRIPTION
1. Contrôle chaque fichier du ZIP avec le registre Git, sans rien installer.
2. Installe les paquets manquants. Un paquet déjà présent n'est jamais remplacé.
3. Relit ce qui est installé, puis dit quoi lancer ensuite.

Une seule différence d'empreinte arrête tout. Aucun modèle n'est entraîné et rien n'est envoyé.

.EXAMPLE
.\scripts\restore_models.ps1 "$HOME\Downloads\maintenance-lab-packages.zip"

.EXAMPLE
.\scripts\restore_models.ps1 "$HOME\Downloads\maintenance-lab-packages.zip" -CheckOnly
#>
param(
    [Parameter(Mandatory)][string]$Archive,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$archivePath = (Resolve-Path -LiteralPath $Archive).Path
$names = @('ai4i_modes', 'vision_defects', 'scania_c1', 'scania_survival')

function Invoke-Packages {
    uv run --locked --python 3.11.9 python -m scripts.local_packages @args
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Transfert refusé. Aucun paquet existant n'a été modifié. Demandez à nouveau le fichier nommé ci-dessus."
        exit 1
    }
}

Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    Write-Host '1. Contrôle des empreintes'
    $found = (Invoke-Packages check $archivePath) -join "`n" | ConvertFrom-Json
    foreach ($name in $names) { Write-Host ('   {0,-16} {1}' -f $name, $found.$name) }
    $absent = @($names | Where-Object { $found.$_ -eq 'NOT_IN_TRANSFER' })
    if ($CheckOnly) {
        if ($absent) { Write-Host "Absents de ce transfert : $($absent -join ', ')." }
        Write-Host 'Contrôle terminé. Rien n''a été installé.'
        exit [int]($absent.Count -gt 0)
    }

    Write-Host '2. Installation'
    $done = (Invoke-Packages restore $archivePath) -join "`n" | ConvertFrom-Json
    foreach ($name in $names) { Write-Host ('   {0,-16} {1}' -f $name, $done.$name) }

    Write-Host '3. Relecture'
    $rows = Invoke-Packages inventory | Where-Object { $_ -match 'registered model' }
    $rows | ForEach-Object { Write-Host "   $_" }
    if (@($rows | Where-Object { $_ -notmatch '^VERIFIED' }).Count) {
        Write-Host 'Il manque encore au moins un paquet. La validation complète attend les quatre.'
        exit 1
    }
    Write-Host 'Les quatre paquets sont en place. Lancez maintenant la recette complète :'
    Write-Host '   uv run --locked --python 3.11.9 --group dev --group plots python -m scripts.final_acceptance --vision-archive data/raw/industrial_fault_images.zip'
    exit 0
} finally {
    Pop-Location
}
