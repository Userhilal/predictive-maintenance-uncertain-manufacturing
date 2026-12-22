# Artefacts locaux : état, empreintes et restauration

État relevé le 2026-12-22 sur le poste Windows d'Asmaa. Contrôle automatique :
`python -m scripts.local_packages inventory`, détail dans [artifact_inventory.json](artifact_inventory.json).
Git ne contient aucun de ces fichiers.

## Absents, à demander à Hind

Quatre paquets, onze fichiers. Chaque dossier commence par `data/processed/`.

| Paquet et version | Dossier attendu | Fichiers | SHA-256 attendu du fichier de tête | Module bloqué |
|---|---|---|---|---|
| `ai4i_modes`, 20261222T154032Z | `ai4i_modes_v1/20261222T154032Z` | `package.json`, `models.joblib` | `package.json` 6d1af42c7a746a3a71ddd7885603ac215ac7ddcd3b7a7648ca1b8d77fe229051 | Diagnostic industriel : prédiction des pannes, donc tout le parcours |
| `vision_defects`, 20261222T154905Z | `vision_defects_v1/20261222T154905Z` | `package.json`, `classifier.npz` | `package.json` 3bde93202cbcfb7e52527dcb10387716b42e3f69e210831a682f60a66711181e | Diagnostic industriel : analyse de la photo |
| `scania_c1`, 20261222T153633Z | `scania_c1_v1/20261222T153633Z` | `package.json`, `c1.joblib`, `fleet_sensors.npy`, `fleet_index.npz`, `fleet_specifications.json` | `package.json` a2af707b36480f1f578df2a9508c1ce948b34e99460017559f51af3e63b13d37 | Surveillance de flotte, propositions et ordres de travail de la flotte |
| `scania_survival`, 20261216T110204006015Z | `scania_rul_random_landmark_v1/20261216T110204006015Z` | `survival_report.json`, `survival_parameters.npz` | `survival_report.json` b25a7e5714287d06c18d66a39b257ca0315206d5211eb78acea26648fb7bf669 | Surveillance de flotte, survie et temps restant. La flotte exige aussi `scania_c1` |

Le fichier de tête contient l'empreinte des autres fichiers de son paquet. Leurs valeurs ne sont pas dans Git : elles
seront vérifiées à la réception.

**Aucune copie n'existe ailleurs :**

| Lieu | Vérification | Résultat |
|---|---|---|
| Disques de ce poste | Noms, contenu des ZIP et SHA-256 de chaque `package.json` et `survival_report.json`, hors dossiers système | Aucune copie |
| `C:\PFA_BACKUPS` | Quatre sauvegardes du 15 décembre | Antérieures aux quatre paquets |
| Images Docker locales | Six images de projets proches, du 16 au 19 décembre | Aucune copie |
| Git et GitHub | Toutes les branches, le stash, les versions publiées, les fichiers de la CI | Jamais publiés, ce qui est voulu |

## Absent, à reconstruire sans Hind

| Artefact | Dossier attendu | Source | Module bloqué |
|---|---|---|---|
| Index des manuels industriels | `data/processed/rag/manufacturing/index` | Quatre PDF publics, téléchargement à autoriser | Recherche dans les manuels, recommandations du diagnostic |
| Manifeste d'observations SCANIA | `data/processed/scania_training_manifest/` | Copie locale dans `data/processed/scania_s3_v1/20261215T141631775847Z/training/`, SHA-256 e4265f5f… | Option de recherche `-ScaniaTrainDir` seulement. Exige aussi `scania_survival`, dont le rapport dira si la copie convient |

| PDF | Octets | SHA-256 |
|---|---|---|
| `nbsir77-1423.pdf` | 1 457 737 | ccf4460ec0f5b6e0dddbad270fec96b9724c4ac52187edda3f437b42b2ac1779 |
| `OM_5.pdf` | 485 426 | 9d4c3c2675e0613b64f9774e460166c5fcf71db5634b4539d0238041e750fc68 |
| `OM_6.pdf` | 1 368 176 | a89e14238312418f88b8c478811958e216f5181c294b7d0751f2799be0dabaf8 |
| `OM_9.pdf` | 3 241 558 | a05f87c37eff07623b6f1bb05b9936c5ec8795fcfaeefa0ee97217f24afc98fc |

## Présents et authentifiés

| Artefact | Emplacement | Preuve |
|---|---|---|
| Modèle binaire AI4I H1, v1.0.0 | `data/external/ai4i_h1_dashboard` | `integrity.json` 994e1cdd…, 9 fichiers conformes |
| Poids CLIP ViT-B/32 | cache Hugging Face | SHA-256 99d28a65… |
| Index documentaire SCANIA | `data/processed/rag/scania-v2/index-groq-v1` | 2 documents, 13 pages, 43 passages |
| AI4I 2020 | `data/raw/ai4i2020.csv` | SHA-256 dc6630cd… |
| Photos Kaggle | `data/raw/industrial_fault_images.zip` | SHA-256 d30ffdcd… |
| SCANIA Train, relevés et réparations | `data/raw/scania/` | SHA-256 e01cb0bd… et d8c2379e… |

Les fichiers Test protégés sont présents. L'inventaire les signale sans jamais les ouvrir.

## Anciens paquets présents, qui ne remplacent rien

| Paquet | Emplacement | Pourquoi il ne remplace pas un paquet absent |
|---|---|---|
| H1, `ai4i-rf-sigmoid-v1.0.0` | `data/external/ai4i_h1_dashboard` | Dit panne ou absence de panne, sans dire laquelle. Ne remplace pas `ai4i_modes` |
| SCANIA S4, HGB | `data/processed/scania_s4_v1/20261215T162140988405Z` | Étude antérieure, sans index de flotte ni règle de revue. Ne remplace pas `scania_c1` |
| SCANIA S5, `scania-x-h48-boost-v0.1.0` | `data/processed/scania_s5_v1/20261215T163803566426Z` | Modèle d'origine que Hind a reconstruit pour `scania_c1`. Il manque l'index de flotte, le seuil de revue et l'empreinte attendue. L'utiliser demanderait un nouveau paquet et votre accord à deux |
| Vision OpenCLIP v0.1.0 | `data/processed/vision/20261215T173847Z` | Démonstration technique par ressemblance, sans classifieur de défauts. Ne remplace pas `vision_defects` |

Le chargement compare l'empreinte au registre : installer un ancien paquet à la place d'un absent est refusé.

## Restaurer les quatre paquets

1. Sur le poste de Hind, depuis le dossier du projet. Aucun changement de branche n'est nécessaire :

   ```powershell
   tar.exe -a -c -f "$HOME\Desktop\maintenance-lab-packages.zip" data/processed/ai4i_modes_v1/20261222T154032Z/package.json data/processed/ai4i_modes_v1/20261222T154032Z/models.joblib data/processed/vision_defects_v1/20261222T154905Z/package.json data/processed/vision_defects_v1/20261222T154905Z/classifier.npz data/processed/scania_c1_v1/20261222T153633Z data/processed/scania_rul_random_landmark_v1/20261216T110204006015Z/survival_report.json data/processed/scania_rul_random_landmark_v1/20261216T110204006015Z/survival_parameters.npz
   ```

2. Transférer le ZIP par un canal privé, clé USB ou partage restreint. Jamais par Git ni par un lien public.
3. Sur ce poste :

   ```powershell
   .venv\Scripts\python -m scripts.local_packages restore "$HOME\Downloads\maintenance-lab-packages.zip"
   ```

La restauration compare chaque fichier aux empreintes, refuse le paquet à la première différence et n'écrase jamais un
dossier existant. Relancer ensuite `inventory`, puis les tests et le script d'acceptation.

Un réentraînement local produirait d'autres empreintes. Il exige un accord écrit et une modification revue de
`configs/model_registry.json`, et ne restaure pas les modèles évalués par Hind. Aucun n'a été lancé.

## Restaurer l'index des manuels industriels

La commande télécharge quatre PDF publics (6,6 Mo) depuis `nvlpubs.nist.gov` et `www1.eere.energy.gov`, puis vérifie
leurs SHA-256 :

```powershell
rag_env\.venv\Scripts\python.exe -B -m scripts.build_manufacturing_rag --download
```

## Incident corrigé pendant l'inventaire

L'index SCANIA était refusé au chargement : il épinglait l'empreinte du manifeste avec des fins de ligne Windows
(355e02c8…), alors que le dépôt impose maintenant des fins de ligne Unix (2b1e1833…). L'index a été reconstruit depuis
les deux PDF locaux authentiques. Les 43 passages sont identiques, identifiants et textes compris. L'ancien dossier est
conservé sous le nom `index-groq-v1.crlf-manifest-20261216`.
