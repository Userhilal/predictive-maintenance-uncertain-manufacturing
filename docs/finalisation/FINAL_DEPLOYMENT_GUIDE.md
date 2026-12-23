# Guide de déploiement

## 1. Sous Windows, voie recommandée

Il faut Windows 10 ou 11, Git et [uv](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing.git
```

Copiez ensuite les quatre paquets de modèles, transmis en privé, puis vérifiez-les :

```powershell
.\scripts\restore_models.ps1 C:\transfert\maintenance-lab-packages.zip
```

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
.\scripts\start_dashboard.ps1 -Agent -VisionArchive "$HOME\Downloads\archive.zip"
```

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
| Port déjà utilisé | Ajoutez `-Port 8790` |
| « SHA-256 mismatch » | Un modèle a changé. Restaurez l'original, ne modifiez pas le registre |
| Une page dit « Non installé » | Le paquet manque. Relancez l'inventaire |
| Photos jamais analysées sous Docker | Ajoutez `compose.pictures.yaml` |
| Compte bloqué | Attendez 15 minutes après cinq échecs |
| Ordinateur lent | Fermez les autres programmes : la première photo charge 600 Mo de poids |
| Construction Docker bloquée à la fin | Arrêtez avec `Ctrl+C`, puis lancez `docker compose up` sans `--build` |

**À ne pas faire :** exposer l'application sur un réseau. Elle n'est pas prévue pour cela.
