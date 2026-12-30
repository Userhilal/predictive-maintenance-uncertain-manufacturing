# Fichiers à demander à Asmaa

Comparaison du 30 décembre 2026 entre le poste de Hind et l'inventaire de la passation (`5ad6059`) : 15 fichiers identiques, 9 absents,
3 différents. **Les quatre modèles enregistrés, les manuels et l'index lexical sont présents et conformes.** L'application fonctionne sans
les fichiers ci-dessous : seule la recherche multilingue expérimentale en a besoin.

## 1. Encodeur et index multilingues (Round 2)

Version `intfloat/multilingual-e5-small`, révision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Les chemins qui commencent par `data/` partent
de la racine du dépôt. Les autres partent du cache Hugging Face, en général `%USERPROFILE%\.cache\huggingface\hub`.

| Chemin | Taille | SHA-256 |
|---|---:|---|
| `data/processed/rag/manufacturing/e5-small-v2/manifest.json` | 45143 octets | `bbd808469ff0bcdcf32a8ebb87d9649bd3b7ac63ed89af8305ff887a7dd813d3` |
| `data/processed/rag/manufacturing/e5-small-v2/vectors.npy` | 910976 octets | `e80959306787c62f25f0a686503fe626bbce23e3f98162f67a3ad7693b8849dc` |
| `data/processed/rag/manufacturing/e5-small-v2/owners.npy` | 2500 octets | `57a14c570c824e9657e62dd962ee0b7492581e49cfa94302be6aab947283d6e4` |
| `models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3/config.json` | 655 octets | `69137736cab8b8903a07fe8afaafdda25aac55415a12a55d1bffa9f581abf959` |
| `models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3/model.safetensors` | 470,6 Mo | `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477` |
| `models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3/tokenizer.json` | 17,1 Mo | `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39` |
| `models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3/tokenizer_config.json` | 443 octets | `a1d6bc8734a6f635dc158508bef000f8e2e5a759c7d92f984b2c86e5ff53425b` |
| `models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3/special_tokens_map.json` | 167 octets | `d05497f1da52c5e09554c0cd874037a083e1dc1b9cfd48034d1c717f1afc07a7` |
| `models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3/sentencepiece.bpe.model` | 5,1 Mo | `cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865` |

Il faut aussi l'environnement `vision_env` (torch 2.10.0 pour CPU, transformers 4.57.6), absent de ce poste. Prévoir environ 2 Go libres.

## 2. Preuves historiques du modèle binaire (H1)

**Reçues.** Le 30 décembre 2026, `tests/prediction` donne 509 réussis, 0 échec et 1 sauté sur ce poste. Sans ces fichiers, 16 tests échouent.

| Élément | Utilité |
|---|---|
| `ai4i-rf-sigmoid-v1.0.0-h1.zip`, intégrité `994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585` | Modèle binaire historique, facultatif |
| `reports/ai4i/step512_local/archive_baseline/` | 2 tests |
| `reports/ai4i/step513_local/20261209T020820416532Z/` | 1 test |
| `reports/ai4i/step513_local/task_b_20261215T031028510736Z/` | 6 tests |
| `reports/ai4i/step513_local/task_cd_20261215T032822751186Z/` | 4 tests |
| `reports/ai4i/step513_local/task_e_20261215T034359901551Z/` | 3 tests |

## 3. Données SCANIA de survie

`data/processed/scania_s5_v1/20261215T163803566426Z/` sert à recalculer `scripts/scientific_limits.py`. Les résultats publiés restent disponibles.

## Transmettre

Par un lien privé ou une clé USB, **jamais par Git**. À la réception, comparer chaque empreinte avant de copier :

```powershell
Get-FileHash -Algorithm SHA256 CHEMIN_DU_FICHIER
```

**Différences sans conséquence :** `agent_env/uv.lock` et `mlops_env/uv.lock` n'avaient que des fins de ligne Windows, corrigé dans
`.gitattributes`. `index_manifest.json` ne diffère que par sa date de création.
