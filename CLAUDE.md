# Règles du dépôt

Prototype académique EMSI d'Asmaa El Rherari et Hind Hilal. Application locale, interface en français. **Aucune qualification
industrielle.**

## Interdits

- Pas de commit direct sur `main`, pas de `push --force`, pas de fusion automatique d'une PR.
- Ne jamais ouvrir les fichiers Test protégés (`test_*.csv` de SCANIA, partition Test d'AI4I).
- Pas d'entraînement, de recalibration ni de changement de seuil sans accord écrit d'Asmaa et de Hind.
- Ne pas modifier un modèle gelé ni une empreinte du registre pour faire passer un chargement.
- Ne pas modifier `pyproject.toml`, `uv.lock` et `.python-version` à la racine : leur SHA-256 est gelé. Une nouvelle
  dépendance va dans un environnement séparé (`agent_env`, `mlops_env`, `rag_env`, `vision_env`).
- Ne pas supprimer le stash, les sauvegardes, `data/` ou un ancien index.
- Aucun secret, donnée privée, image Kaggle ou fichier de poids dans Git.
- Aucun résultat inventé. Une donnée simulée est signalée comme telle et ne sert jamais de preuve.

## Statuts à conserver

| Sujet | Statut |
|---|---|
| AI4I G2 | Bloqué |
| AI4I RNF | Non pris en charge |
| SCANIA, Test officiel | Verrouillé |
| SCANIA, calibration | Non validée, 0 candidat sur 4 |
| Vision | Vérité terrain et droits non résolus |
| Temps restant | Temps avant réparation enregistrée, pas une durée de vie physique |

Un score n'est pas une probabilité. AI4I, Kaggle et SCANIA n'ont aucune machine en commun : ne jamais fusionner leurs résultats.

## Repères

| Besoin | Fichier |
|---|---|
| Reprendre le travail | `docs/progress/ASMAA_CHECKPOINT.md` |
| Architecture, agent, MLflow | `docs/architecture/platform.md`, `agent.md`, `mlops.md` |
| Modèles et empreintes | `configs/model_registry.json`, `docs/progress/artifacts.md` |
| Mesures et limites | `docs/modeling/evaluation_report.md`, `scientific_audit.md` |

- `dashboard/` : serveur HTTP de la bibliothèque standard et JavaScript simple, sans étape de construction.
- `src/store.py` : SQLite, comptes, décisions, journal chaîné. Toute approbation passe par lui.
- `src/agent/` : agent LangGraph. Il ne peut ni approuver, ni fermer un ordre de travail, ni modifier une prédiction.
- `src/mlops/` : suivi MLflow. Le registre Git reste seul à décider quel modèle se charge.

## Vérifier un changement

Commandes et durées : `tests/README.md`. Au minimum :

```powershell
uv run --locked --python 3.11.9 --group dev --group plots python -m pytest -q tests/integration tests/rag
uv run --locked --project agent_env --python 3.11.9 --group dev python -m pytest -q tests/agent
uv run --locked --project mlops_env --python 3.11.9 --group dev python -m pytest -q tests/mlops
```

- Un défaut corrigé reçoit un test de non-régression. Un test qui échoue ou qui est sauté est annoncé, jamais masqué.
- `docs/architecture/agent.md` contient le diagramme exact du graphe : un test le compare au code.
- Une valeur importée dans MLflow doit exister dans son fichier de preuve, sinon l'import échoue.
- Dans une page destinée à l'opérateur, ne pas écrire AI4I, SCANIA ou Kaggle : un test le vérifie.
- `docs/acceptance/platform_acceptance.json` est la preuve de Hind : utiliser `--output` pour une nouvelle exécution.
