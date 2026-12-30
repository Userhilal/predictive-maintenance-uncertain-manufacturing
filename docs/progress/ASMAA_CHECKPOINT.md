# Checkpoint et passation

Branche `asmaa/agentic-maintenance-mlops`, issue de `main` à `1874674`. Dernière mise à jour : 2026-12-22.
Conformité détaillée : [COMPLIANCE_MATRIX.md](COMPLIANCE_MATRIX.md). Ancien journal : [CODEX_HANDOFF.md](CODEX_HANDOFF.md).

## Reprendre

```powershell
git switch asmaa/agentic-maintenance-mlops
```

```powershell
.venv\Scripts\python -m scripts.local_packages inventory
```

```powershell
.\scripts\start_dashboard.ps1 -Agent -VisionArchive data\raw\industrial_fault_images.zip -Ai4iPackage data\external\ai4i_h1_dashboard -Ai4iIntegritySha256 994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585
```

## Plan et avancement

| Phase | État | Preuve |
|---|---|---|
| 0. Audit et règles | Terminée | `CLAUDE.md`, matrice initiale ci-dessous |
| 1. Artefacts | Terminée : quatre modèles de Hind restaurés le 2026-12-22, manuels indexés | [artifacts.md](artifacts.md) |
| 2. Validation Windows | Terminée : 50 réussis, 0 échec, 5 couverts par la recette complète | [windows_validation.md](../acceptance/windows_validation.md) |
| 3. Audit scientifique | Terminée, sans entraînement | [scientific_audit.md](../modeling/scientific_audit.md) |
| 4. Agent | Terminée. Rejoué avec les vrais modèles, les manuels et les documents SCANIA | [agent.md](../architecture/agent.md) |
| 5. MLflow et suivi | Terminée | [mlops.md](../architecture/mlops.md) |
| 6. Finalisation | Terminée. Recette complète : `COMPLETE`. Reste la relecture de Hind | [demande de fusion](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/99), relecture demandée |
| 7. Exigences de l'encadrante | Rejouées avec les vrais modèles : diagnostic, photo, impact, orientation, réparer ou acheter, planning, documents, rapport | [COMPLIANCE_MATRIX.md](COMPLIANCE_MATRIX.md) |
| 8. Livrables | Terminés | [Comparatif](../benchmark.md), [planning](planning.md), [diagrammes](../architecture/uml.md), [Docker](../architecture/docker.md) |

## Ce qu'il reste à faire

| Ordre | Action | Qui |
|---|---|---|
| 1 | Répondre aux remarques de relecture de la [demande de fusion](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/99) | Asmaa |
| 2 | Relire et fusionner | Hind |
| 3 | Décider de l'affichage de la zone d'usure à la place d'une alerte TWF | Les deux |
| 4 | Faire valider les seuils de `configs/decision_routing.json` | Les deux, avec l'encadrante |
| 5 | Répéter la soutenance avec les vrais modèles | Les deux |

## Matrice de l'état initial

| Fonctionnalité | État réel au départ | Preuve disponible | Problème identifié | Action nécessaire | Critère d'acceptation |
|---|---|---|---|---|---|
| Vue d'ensemble | Fonctionnelle | Tests d'intégration | Aucun | Vérifier sous Windows | Chaque service annonce son état |
| Diagnostic industriel | Code complet, modèle absent de ce poste | Recette de Hind | `ai4i_modes` et `vision_defects` absents | Restaurer | Empreinte conforme, M1 à M16 rejoués |
| Modèle binaire H1 | Présent chez Asmaa, absent chez Hind | `integrity.json` | Non relié à la page principale | Relier à l'agent | Probabilité affichée avec sa limite |
| Suivi de flotte | Code complet, modèles absents | Recette de Hind | `scania_c1` et `scania_survival` absents | Restaurer | S1 à S15 rejoués |
| Centre de décision | Fonctionnel | Tests, recette de Hind | Aucune proposition possible sans modèle | Restaurer | Une approbation, un seul ordre de travail |
| Assistant documentaire | Partiel | Évaluations RAG | Index SCANIA refusé, index des manuels absent | Reconstruire | Réponse citée, refus hors sujet |
| Rapports | Fonctionnels | Tests | Aucune analyse réelle sans modèle | Restaurer | Rapport complet avec sources |
| Administration | Fonctionnelle | Tests | Pas de suivi technique ni d'expériences | Ajouter | Mesures logicielles et statuts visibles |
| Agent | Absent | `platform.md`, section 11 | À construire | Développer | 13 scénarios testés, aucune approbation possible |
| MLOps | Registre SHA-256 seul | `model_registry.json` | Pas d'historique d'expériences | Ajouter MLflow | 7 expériences reliées à leurs preuves |
| Audit scientifique | Rapport d'évaluation existant | `evaluation_report.md` | Causes de la faiblesse TWF non chiffrées | Recalculer | Rapport sans entraînement |

## Tests exécutés le 2026-12-22, sur ce poste

| Suite | Résultat |
|---|---|
| Intégration et documents | 250 réussis, 0 sauté |
| Agent, dont le vrai modèle H1 et les vrais manuels | 76 réussis |
| MLflow | 10 réussis |
| AI4I publique | 79 réussis |
| SCANIA publique | 182 réussis |
| Suite propriétaire, sous garde anti-ouverture du Test | 541 réussis, 0 ouverture |
| Syntaxe JavaScript | Tous les fichiers |
| Recette complète, avec les quatre modèles | `COMPLETE` : 31 scénarios identiques à ceux de Hind, 17 étapes de décision sur 17 |
| Validation Windows | 50 réussis, 0 échec, 5 bloqués et couverts par la recette |

## Choix techniques à connaître

- `pyproject.toml` et `uv.lock` de la racine sont gelés par SHA-256. LangGraph et MLflow ont donc leurs propres environnements.
  `agent_env` fixe les mêmes versions que la racine, sinon le modèle H1 refuse de se charger. Un test le vérifie.
- Le modèle de langage ne planifie que les demandes que les règles laissent indécises. Au premier essai, il dégradait les
  demandes claires.
- Il ne reçoit que les résultats obtenus. Le code annonce lui-même un modèle absent.
- L'import MLflow s'arrête si une valeur n'est plus dans son document de preuve.

- Au premier démarrage, la base locale passe à la version 1. Une copie `<nom>.before-v1.sqlite3` est gardée à côté.
- L'orientation est une règle écrite, pas un modèle. Changer un seuil change `configs/decision_routing.json`, donc une revue Git.
- Un document importé n'est jamais mélangé aux manuels vérifiés : l'écran et le rapport le disent.

## Points d'attention

- Le stash `Sauvegarde avant synchronisation PFA` et `C:\PFA_BACKUPS` sont intacts. Ne pas les supprimer.
- `data/processed/rag/scania-v2/index-groq-v1.crlf-manifest-20261216` est l'ancien index, conservé.
- Aucun modèle de langage local. Groq est facultatif et demande un accord pour chaque question. Sans lui, l'agent suit les règles.
