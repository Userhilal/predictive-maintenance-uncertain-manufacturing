# Journal des changements

## Branche `asmaa/agentic-maintenance-mlops`, 2026-12-22

### Ajouté

- **Agent de maintenance** facultatif (LangGraph) dans l'assistant, avec trois modes : modèle de langage local, règles seules
  et dégradé. Treize outils sur les services existants, aucun pour approuver. `src/agent/`, `agent_env/`.
- **Suivi MLflow** local : 7 expériences, 40 exécutions reliées à leur fichier de preuve. `src/mlops/`, `mlops_env/`,
  `scripts/start_mlflow.ps1`.
- **Suivi technique** : requêtes, erreurs, temps de réponse, abstention, modes de l'agent. `src/telemetry.py`.
- **Transfert des modèles privés** : inventaire, export et restauration contrôlés par SHA-256. `scripts/local_packages.py`.
- **Validation Windows** rejouable des sept espaces, qui sépare « bloqué » de « réussi ». `scripts/validate_windows.py`.
- **Audit scientifique** sans entraînement et proposition de protocole pour l'usure d'outil. `scripts/scientific_audit.py`.
- CI Windows et Linux pour l'agent et MLflow. `CLAUDE.md`, checkpoint et matrice de conformité.

### Corrigé

- L'index documentaire SCANIA était refusé après une conversion de fins de ligne. Reconstruit, ancien dossier conservé.
- Une demande de risque de panne sans mesures partait vers les manuels au lieu de demander les mesures.
- Le modèle de langage pouvait attribuer un résultat à un modèle non installé. Il ne reçoit plus que les résultats obtenus.
- Le dialogue de connexion plaçait le curseur sur « Fermer ».

### Inchangé

- Modèles gelés, seuils, registre SHA-256, critères d'acceptation, `pyproject.toml` et `uv.lock` de la racine.
- Preuve de recette de Hind, tests existants et statuts scientifiques bloqués.
- Aucun entraînement, aucun accès aux fichiers Test protégés.
