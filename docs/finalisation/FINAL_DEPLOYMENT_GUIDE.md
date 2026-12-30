# Guide de déploiement

## 1. Sous Windows, voie recommandée

Il faut Windows 10 ou 11, Git et [uv](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing.git
```

**Le dépôt seul ne suffit pas.** Il ne contient ni modèle, ni photo, ni manuel : l'application s'ouvre, mais presque vide. Copiez les fichiers
du tableau depuis un poste déjà installé, par clé USB. **Jamais par Git ni par un lien public** : les droits des photos ne sont pas vérifiés.

| Fichier | Taille | Où le mettre | Sans lui |
|---|---|---|---|
| ZIP des quatre modèles | 51 Mo | Commande `restore_models.ps1` ci-dessous | Ni diagnostic, ni flotte |
| `model.safetensors`, poids CLIP publics | 605 Mo | Profil Windows, voir plus bas | Les photos ne sont pas analysées |
| `data/raw/industrial_fault_images.zip` | 15 Mo | Même chemin | Pas de catalogue de photos |
| `data/processed/rag/manufacturing/` | 8 Mo | Même chemin | Pas de recherche dans les manuels |
| `data/processed/rag/scania-v2/` | 1 Mo | Même chemin | Pas de recherche dans les documents de la flotte |
| `data/raw/ai4i2020.csv`, et les fichiers `ai4i_train_…` et `ai4i_validation_…` de `data/processed/stage5_eligible_splits/` | 1 Mo | Même chemin | Pas d'exemples de mesures dans le formulaire |
| `data/external/ai4i_h1_dashboard/`, facultatif | 1 Mo | Même chemin | L'ancien modèle AI4I n'est pas affiché |

Ne copiez pas les fichiers Test protégés. L'application n'en a pas besoin.

Installez les modèles :

```powershell
.\scripts\restore_models.ps1 C:\transfert\maintenance-lab-packages.zip
```

Placez les poids CLIP dans le profil Windows. Sans copie, ce fichier public se télécharge :

```powershell
$clip = "$HOME\.cache\huggingface\hub\models--sentence-transformers--clip-ViT-B-32\snapshots\327ab6726d33c0e22f920c83f2ff9e4bd38ca37f\0_CLIPModel"
```

```powershell
New-Item -ItemType Directory -Force $clip
```

```powershell
curl.exe -L -o "$clip\model.safetensors" https://huggingface.co/sentence-transformers/clip-ViT-B-32/resolve/327ab6726d33c0e22f920c83f2ff9e4bd38ca37f/0_CLIPModel/model.safetensors
```

Pour importer des PDF ou des photos dans la bibliothèque, installez aussi leur environnement :

```powershell
uv venv --python 3.11.9 rag_env/.venv
```

```powershell
uv pip install --python rag_env/.venv/Scripts/python.exe -r rag_env/requirements.txt
```

Vérifiez ensuite chaque empreinte. Chaque fichier copié doit être `VERIFIED` :

```powershell
uv run --locked --python 3.11.9 python -m scripts.local_packages inventory
```

Créez deux comptes, puis lancez :

```powershell
uv run --locked --python 3.11.9 python -m src.store NOM_OPERATEUR --role operator
```

```powershell
uv run --locked --python 3.11.9 python -m src.store NOM_APPROBATEUR --role approver
```

```powershell
.\scripts\start_dashboard.ps1 -Agent -VisionArchive data\raw\industrial_fault_images.zip
```

**Internet est nécessaire la première fois,** pour Python et les bibliothèques. Ensuite, l'application démarre sans connexion. Les comptes et
les diagnostics restent sur l'ancien poste : créez de nouveaux comptes, ou restaurez une [sauvegarde](#4-sauvegarder-et-restaurer).

Ouvrez http://127.0.0.1:8765/. Détails : [guide Windows](../../dashboard/README.md).

## 2. Avec Docker

```powershell
docker compose -f compose.yaml -f compose.pictures.yaml up --build
```

Première construction : environ 8 minutes, image de 1,3 Go. Détails et contrôles : [docker.md](../architecture/docker.md).

## 3. Vérifier

| Contrôle | Attendu |
|---|---|
| `http://127.0.0.1:8765/api/health` | `READY` |
| **Administration**, onglet **Modèles** | Quatre fois « Chargé, empreinte vérifiée » |
| **Administration**, onglet **Journal d'audit** | Chaîne intacte |

## 4. Sauvegarder et restaurer

```powershell
uv run --locked --python 3.11.9 python -m src.backup create
```

La sauvegarde est restaurée à blanc pour la vérifier. Une restauration va toujours dans un dossier nouveau.

## 5. Problèmes fréquents

| Problème | Solution |
|---|---|
| « L'exécution de scripts est désactivée sur ce système » | Lancez `powershell -ExecutionPolicy Bypass -File .\scripts\start_dashboard.ps1 -Agent`. Même principe pour `restore_models.ps1`. Le réglage de Windows ne change pas |
| `-Ai4iPackage` : « Impossible de trouver le chemin d'accès » | Copiez `data/external/ai4i_h1_dashboard/`, ou retirez `-Ai4iPackage` et `-Ai4iIntegritySha256` |
| Port déjà utilisé | Ajoutez `-Port 8790` |
| « SHA-256 mismatch » | Un modèle a changé. Restaurez l'original, ne modifiez pas le registre |
| Une page dit « Non installé » | Le paquet manque. Relancez l'inventaire |
| Photos jamais analysées sous Docker | Ajoutez `compose.pictures.yaml` |
| Compte bloqué | Attendez 15 minutes après cinq échecs |
| Ordinateur lent | Fermez les autres programmes : la première photo charge 600 Mo de poids |
| « La base de données ne s'ouvre pas » | Le fichier est abîmé et n'a pas été modifié. Restaurez une sauvegarde dans un nouveau dossier |
| Docker Desktop s'arrête avec « dockerInference : The file cannot be accessed by the system » | Fermez Docker, renommez `%LOCALAPPDATA%\Docker\run` en `run-ancien`, puis relancez Docker. Ce dossier ne contient que des fichiers de communication, recréés au démarrage |
| Construction Docker bloquée à la fin | Arrêtez avec `Ctrl+C`, puis lancez `docker compose up` sans `--build` |

**À ne pas faire :** exposer l'application sur un réseau. Elle n'est pas prévue pour cela.
