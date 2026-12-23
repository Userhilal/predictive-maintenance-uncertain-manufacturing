# Suivi MLflow et surveillance logicielle

MLflow complète le registre SHA-256 de [`configs/model_registry.json`](../../configs/model_registry.json). Le registre
Git reste seul à décider quel paquet se charge. MLflow garde l'historique des mesures et un statut par modèle.

```mermaid
flowchart LR
  E["Fichiers de preuve dans Git<br/>docs/modeling, freezes"] --> H["src/mlops/history.py<br/>chaque valeur est relue dans sa preuve"]
  L["Évaluations locales<br/>RAG SCANIA, agent"] --> E
  H --> T["src/mlops/track.py"]
  T --> DB[("SQLite et artefacts<br/>data/processed/mlflow, hors Git")]
  DB --> UI["Interface MLflow<br/>127.0.0.1:5000"]
  T --> S["summary.json"] --> A["Administration > Expériences"]
  R["Registre Git SHA-256"] --> P["Chargement des paquets"]
  R --> T
  P --> APP["Maintenance Lab"]
  APP --> M["Suivi technique<br/>requêtes, erreurs, temps, abstention"]
```

## Démarrer

```powershell
uv sync --locked --project mlops_env --python 3.11.9
```

```powershell
.\scripts\start_mlflow.ps1 -Import
```

L'interface est sur http://127.0.0.1:5000/. `-ImportOnly` importe sans lancer le serveur. Le serveur écoute seulement
sur cet ordinateur, et les statistiques d'usage de MLflow sont désactivées.

## Contenu

| Expérience | Exécutions | Origine |
|---|---:|---|
| AI4I Binary | 4 | Import historique |
| AI4I Multilabel | 18, dont 16 réglages comparés | Import historique, plus le plafond TWF simulé sur ce poste |
| SCANIA C1 | 7 : HGB, LSTM, sigmoïde, âge seul, C1, lecture par âge | Import historique, plus une lecture de scores déjà enregistrés |
| SCANIA Survival | 3 : Cox, Weibull, Kaplan-Meier | Import historique |
| Computer Vision | 4 | Import historique |
| RAG Evaluation | 4 | 2 historiques, 2 mesurées sur ce poste |
| Agent Evaluation | 2 | Mesurées sur ce poste |
| Decision Rules | 1 : version, seuils et poids de `configs/decision_routing.json` | Règles écrites, rien n'est appris |

**Aucun entraînement n'a été relancé.** Une exécution historique porte l'étiquette `origin = HISTORICAL_IMPORT` et
`trained_by_this_import = false`. Sa date dans MLflow est celle de l'import, pas celle du calcul d'origine. Le commit et
l'empreinte du fichier de preuve permettent de retrouver l'origine.

Si un fichier de preuve change, l'import ajoute de nouvelles exécutions et garde les anciennes, marquées `current = false`. Pour ne
voir que les 48 exécutions actuelles, filtrer dans MLflow avec `tags.current = 'true'`. L'application n'affiche que celles-là.

Chaque exécution garde : paramètres, mesures, protocole de validation, jeu de données et son SHA-256, empreinte du modèle,
fichier de preuve en artefact, commit de la preuve, environnement d'import et statut. Les poids ne sont jamais copiés.

## Statuts

| Modèle | Version | SHA-256 | Statut | Raison |
|---|---|---|---|---|
| `ai4i_h1` | ai4i-rf-sigmoid-v1.0.0 | 994e1cdd… | Mise en service bloquée | Jalon G2 non approuvé |
| `ai4i_modes` | 20261222T154032Z | 6d1af42c… | Validé en développement | TWF non fiable, RNF sans modèle |
| `vision_defects` | 20261222T154905Z | 3bde9320… | Expérimental | Vérité terrain et droits non résolus |
| `scania_c1` | 20261222T153633Z | a2af707b… | Mise en service bloquée | Seuil non approuvé, Test officiel verrouillé |
| `scania_survival` | 20261216T110204006015Z | b25a7e57… | Mise en service bloquée | 0 calibration acceptée sur 4 |

La recherche documentaire et l'agent sont expérimentaux. Les comparaisons et références sont archivées.

| Statut | Sens |
|---|---|
| Expérimental | Mesuré, mais preuve trop faible pour s'y fier |
| Validé en développement | Mesuré sur la Validation du jeu simulé, jamais sur le Test ni en usine |
| Mise en service bloquée | Un jalon scientifique ou une approbation manque |
| Archivé | Gardé pour comparaison |

Aucun modèle ne reçoit d'alias de production, et rien dans le code ne peut en promouvoir un. Changer un statut demande une
modification de `src/mlops/history.py`, donc une revue Git.

## Journaliser une nouvelle évaluation

1. Écrire le résultat dans un fichier JSON sous `docs/modeling/`, sans donnée privée.
2. Ajouter la ligne `run(...)` correspondante dans `src/mlops/history.py`, avec `origin="MEASURED_HERE"`.
3. Relancer `.\scripts\start_mlflow.ps1 -ImportOnly`. Une exécution identique n'est jamais ajoutée deux fois.

Pour un nouvel entraînement, il faut d'abord un protocole écrit et l'accord des responsables. Une valeur copiée depuis un
document Markdown est relue au moment de l'import : si elle a disparu du document, l'import s'arrête.

## Stockage

`data/processed/mlflow/` contient `mlflow.db` (SQLite), `artifacts/` et `summary.json`. Ce dossier est ignoré par Git et se
reconstruit par import. L'environnement `mlops_env` est verrouillé séparément, car le verrou de la racine est gelé.

## Surveillance dans l'application

Administration > État du système affiche les mesures suivantes, sans jamais enregistrer une question, une mesure ou un
véhicule dans les compteurs.

| Élément | Source |
|---|---|
| Disponibilité et intégrité des modèles | Chargement vérifié par SHA-256, affiché aussi dans Administration, onglet Modèles |
| Requêtes, refus, erreurs, temps de réponse | Table SQLite `requests`, par jour et par adresse |
| Diagnostics sans réponse ferme, mesures hors du domaine | États des diagnostics enregistrés |
| Disponibilité des documents | État de chaque index |
| Demandes et modes de l'agent | Table `agent_runs` et journal chaîné |
| Décisions humaines | Table `decisions` |

Ces chiffres décrivent le logiciel. Ils ne mesurent ni la qualité d'un modèle ni une performance industrielle.
