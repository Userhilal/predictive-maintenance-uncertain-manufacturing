# Rétablir H1 et sa chaîne de vérification

Deux transferts distincts sont nécessaires. Le ZIP H1 sert au démarrage de l’inférence binaire et au test Agent concerné. Les archives privées 5.1.2 et 5.1.3 servent aux tests scientifiques du responsable du gel. Le ZIP ne contient pas ces archives.

La recherche sur `Desktop`, `Documents` et `Downloads` a contrôlé les noms attendus, les tailles de 169 466 fichiers accessibles et le répertoire central de 124 ZIP, sans en extraire les membres. Aucun ZIP H1 authentique, binaire candidat ou dossier de preuve attendu n’a été trouvé. La copie locale des métadonnées Validation AI4I, `data/processed/ai4i_kaggle_multimodal_canonical/corrected_review_v1/eligible_ai4i/validation.csv`, correspond déjà à son empreinte `1a4f9febc8cc703c8c30e0e9caf80d5ecff0ebfc9ceed2461344220044192e0d`. Elle n’est pas à retransférer.

## ZIP d’inférence à demander à Asmaa

`ai4i-rf-sigmoid-v1.0.0-h1.zip`, construction `h1_20261215T043621530647Z`, 1 105 426 octets, SHA‑256 `80538907dc02fdfd0d4d4c32947ccff12f09b74ce8a3355a656fc1f1b4a31e8e`. Le dossier déployé doit rester intact sous `data/external/ai4i_h1_dashboard`. Le script contrôle le ZIP, l’inventaire de ses membres, le manifeste d’intégrité et chaque contenu avant extraction. Il refuse tout écrasement.

```powershell
$h1Archive = '<chemin privé vers ai4i-rf-sigmoid-v1.0.0-h1.zip>'
$h1Destination = 'data/external/ai4i_h1_dashboard'
$h1Pin = '994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585'
& .\.venv\Scripts\python.exe -B -m scripts.restore_ai4i_h1 $h1Archive --check
if ($LASTEXITCODE -ne 0) { throw 'H1 non authentifié' }
& .\.venv\Scripts\python.exe -B -m scripts.restore_ai4i_h1 $h1Archive $h1Destination
if ($LASTEXITCODE -ne 0) { throw 'Installation H1 interrompue' }
.\scripts\start_platform.ps1 -Ai4iPackage $h1Destination -Ai4iIntegritySha256 $h1Pin
```

Le binaire de 1 100 656 octets porte l’empreinte `d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a`. Le manifeste F est `8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46`. Le runtime d’origine est CPython 3.11.9. Les versions exactes se trouvent dans les deux listes authentifiées du ZIP, dont SHAP 0.51.0 pour l’explication. [Guide H1](../modeling/ai4i_h1_inference.md) · [Preuve de construction](../modeling/ai4i_h1_verification.md)

## Preuves scientifiques à demander à Asmaa

Conserver ces chemins relatifs à la racine du projet et les octets d’origine, y compris les fins de ligne. Pour B, C/D et E, transmettre chaque arbre d’origine avec tous les fichiers référencés par `output_sha256` et son `provenance.json`. Le [gel F](../modeling/ai4i_step513_task_f_verification.md) documente respectivement 13, 42 et 15 sorties. Les fichiers de Test protégés restent hors transfert.

| Destination | Fichiers et empreintes SHA‑256 attendues |
| --- | --- |
| `reports/ai4i/step512_local/archive_baseline/` | `validation_report.json` → `4d3123c7efc1adc86d45e301834602a16daa767494cc2589bdcc00e39f4dd5cc` · `validation_predictions.csv` → `89e1889eb890e0a49febba88354048c1ff573a28c1aab210b54d49e28ecec3a2` |
| `reports/ai4i/step513_local/20261209T020820416532Z/` | `calibration_report.json` → `cba1e909a10dfad0e481e31cada3a93574bdbd2b7b1ef6c2d122ee2f3961b5ad` · `validation_calibration_scores.csv` → `82a74132766cf2570ee724806106c382a08a2950c3decaad479c752f9ee050ed` · `train_oof_scores.csv` → `26e09d3577d641057fc3cdfed12c7b576e44335fe9d6dd1385d1ac896819268a` |
| `reports/ai4i/step513_local/task_b_20261215T031028510736Z/` | `provenance.json` → `46dd06c28f4ea3c59c4d5ea74c7ae25ae97811ccc0592c43e066b5885c14eb02` · `candidate.joblib` → `d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a` · toutes les sorties du manifeste |
| `reports/ai4i/step513_local/task_cd_20261215T032822751186Z/` | `provenance.json` → `d82940eba031da2b92512cd941249a52cedbdf386c06bea2d2318cc1fea9373e` · toutes les sorties du manifeste |
| `reports/ai4i/step513_local/task_e_20261215T034359901551Z/` | `provenance.json` → `1962cd28da226caff5054baea6ed224a173ae043a6d881a05dd9b4b3665aa9de` · toutes les sorties du manifeste |
| `reports/ai4i/step513_local/task_f_20261215T040334798915Z/` | `verification.json` → `64cd5715548b806f6fe0db5c867ca177a30abc839683102ade92fab6f74c72c8` |

Authentifier les empreintes de confiance avant la copie, puis utiliser le vérificateur historique qui réconcilie les manifestes. Son point d’entrée installe une protection d’accès aux partitions puis authentifie les données et le binaire avant désérialisation. Le profil Agent se vérifie dans son propre environnement.

```powershell
uv run --locked --group plots --group explain python -B -m src.prediction.ai4i.frozen_v1
uv run --locked --group plots --group explain python -B -m pytest -q tests/prediction tests/preprocessing
uv run --locked --project agent_env --python 3.11.9 --group dev python -B -m pytest -q tests/agent
```

Sur ce poste, le vérificateur H1 scientifique s’arrête au manifeste E absent. Le nouveau mode `--check` a rejeté une archive Kaggle authentique fournie comme entrée H1, avec le code 2 avant extraction. Le chemin positif reste à vérifier avec le ZIP original.
