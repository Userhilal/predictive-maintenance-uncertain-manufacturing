# Artefacts locaux : état, empreintes et restauration

État relevé le 2026-12-22 sur le poste Windows d'Asmaa, par
`python -m scripts.local_packages inventory`. Le détail lisible par une machine est dans
[artifact_inventory.json](artifact_inventory.json). Git ne contient aucun de ces fichiers.

## Présents et authentifiés

| Artefact | Emplacement | Preuve |
|---|---|---|
| Modèle binaire AI4I H1 | `data/external/ai4i_h1_dashboard` | `integrity.json` 994e1cdd…, 9 fichiers conformes |
| SCANIA S5, HistGradientBoosting | `data/processed/scania_s5_v1/20261215T163803566426Z/…` | 9 fichiers conformes à `package.json` |
| Vision OpenCLIP, version d'origine | `data/processed/vision/20261215T173847Z` | 48 fichiers conformes à `provenance.json` |
| Poids CLIP ViT-B/32 | cache Hugging Face | SHA-256 99d28a65… |
| Index documentaire SCANIA | `data/processed/rag/scania-v2/index-groq-v1` | 2 documents, 13 pages, 43 passages |
| Données AI4I, Kaggle, SCANIA Train | `data/raw/` | SHA-256 conformes aux valeurs documentées |

Les fichiers Test protégés sont présents. L'inventaire les signale sans jamais les ouvrir.

## Absents de ce poste

| Artefact | Chemin attendu | Fichier de tête et SHA-256 attendu |
|---|---|---|
| `ai4i_modes_v1` | `data/processed/ai4i_modes_v1/20261222T154032Z` | `package.json` 6d1af42c7a746a3a71ddd7885603ac215ac7ddcd3b7a7648ca1b8d77fe229051 |
| `vision_defects_v1` | `data/processed/vision_defects_v1/20261222T154905Z` | `package.json` 3bde93202cbcfb7e52527dcb10387716b42e3f69e210831a682f60a66711181e |
| `scania_c1_v1` | `data/processed/scania_c1_v1/20261222T153633Z` | `package.json` a2af707b36480f1f578df2a9508c1ce948b34e99460017559f51af3e63b13d37 |
| `scania_rul_random_landmark_v1` | `data/processed/scania_rul_random_landmark_v1/20261216T110204006015Z` | `survival_report.json` b25a7e5714287d06c18d66a39b257ca0315206d5211eb78acea26648fb7bf669 |
| Index des manuels industriels | `data/processed/rag/manufacturing/index` | reconstruit à partir de 4 PDF publics épinglés |

Ces quatre modèles ont été entraînés le 22 décembre sur le poste de Hind. Recherche faite dans `C:\PFA`,
`C:\PFA_BACKUPS`, Téléchargements (dont `PFA_TRANSFER.zip`), Documents et Bureau : aucune copie. Aucun modèle n'a été
réentraîné et aucun substitut n'a été installé. L'application affiche « Non installé » pour chacun.

## Restaurer les quatre modèles

1. Sur le poste de Hind, avec cette branche :

   ```powershell
   .venv\Scripts\python -m scripts.local_packages export C:\transfert\maintenance-lab-packages.zip
   ```

2. Transférer le fichier ZIP par un canal privé (clé USB ou partage restreint). Jamais par Git ni par un lien public.
3. Sur ce poste :

   ```powershell
   .venv\Scripts\python -m scripts.local_packages restore C:\transfert\maintenance-lab-packages.zip
   ```

La restauration compare chaque fichier aux empreintes du registre Git, refuse le paquet à la première différence et
n'écrase jamais un dossier existant. Relancer ensuite `inventory`, puis les tests et le script d'acceptation.

Un réentraînement local reste possible, mais il produirait d'autres empreintes. Il exige l'accord d'Asmaa et une
modification revue de `src/registry.json`. Il ne restaure pas les modèles évalués par Hind.

## Restaurer l'index des manuels industriels

La commande télécharge quatre PDF publics (6,6 Mo) depuis `nvlpubs.nist.gov` et `www1.eere.energy.gov`, puis vérifie
leurs SHA-256 :

```powershell
uv run --locked --project rag_env --python 3.11.9 python -B -m scripts.build_manufacturing_rag --download
```

## Incident corrigé pendant l'inventaire

L'index SCANIA était refusé au chargement : il épinglait l'empreinte du manifeste avec des fins de ligne Windows
(355e02c8…), alors que le dépôt impose maintenant des fins de ligne Unix (2b1e1833…). L'index a été reconstruit depuis
les deux PDF locaux authentiques. Les 43 passages sont identiques, identifiants et textes compris. L'ancien dossier est
conservé sous le nom `index-groq-v1.crlf-manifest-20261216`.
