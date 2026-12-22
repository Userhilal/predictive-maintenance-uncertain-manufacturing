# Matrice de conformité

« Validé » veut dire : exécuté sur ce poste, avec une preuve. « Testé » veut dire : couvert par des tests sur données simulées.

## Demandes

| Demande | État | Preuve ou manque |
|---|---|---|
| Inventaire, provenance, empreintes | Validé | [artifact_inventory.json](artifact_inventory.json) |
| Procédure de restauration des modèles | Testé | `tests/integration/test_artifacts_and_telemetry.py`. **Pas encore jouée avec les vrais paquets** |
| Parcours Manufacturing complet | **Bloqué** | `ai4i_modes`, `vision_defects` et index des manuels absents |
| Parcours SCANIA Fleet complet | **Bloqué** | `scania_c1` et `scania_survival` absents |
| Recherche SCANIA sans clé | Validé | [scania_rag_evaluation.json](../modeling/scania_rag_evaluation.json) : 15 questions justes sur 15, dont 4 refus attendus |
| Recherche dans les manuels | **Bloqué** | Téléchargement de 4 PDF publics à autoriser |
| Démarrage, ports, persistance, sécurité locale | Validé | [windows_validation.json](../acceptance/windows_validation.json) |
| Recette officielle | **Bloqué** | Quatre modèles absents. Preuve de Hind inchangée |
| Audit AI4I, Vision, SCANIA, incertitudes | Validé | [scientific_audit.md](../modeling/scientific_audit.md) |
| Protocole TWF avant tout entraînement | Rédigé | Section 2 de l'audit. Accord requis |
| Agent, étapes, branches et abstention | Testé | 59 tests. Vérifié en réel avec H1, les documents SCANIA et un modèle local |
| Agent avec modes de panne, flotte et proposition réelle | **Partiel** | Testé sur services simulés seulement |
| Mode sans clé | Validé | Règles seules, affiché dans la page |
| Groq | Non exécuté | Aucune clé, et l'envoi externe demande un accord |
| MLflow, 7 expériences | Validé | 40 exécutions, serveur local vérifié |
| Consultation dans Maintenance Lab | Validé | Administration, onglet Expériences |
| Suivi technique | Validé | Administration, onglet État du système |
| CI pour les nouveaux modules | Écrite | `agent-mlops-public.yml`. Résultat visible sur la PR |
| Docker | Hors périmètre | |

## Contraintes

| Contrainte | Respect | Vérification |
|---|---|---|
| `main` non modifiée, pas de push forcé ni de fusion | Oui | Historique Git |
| Stash et sauvegardes conservés | Oui | `git stash list` |
| Test protégés jamais ouverts | Oui | Garde de test, inventaire qui signale sans ouvrir |
| Aucun entraînement ni recalibration | Oui | `models_trained: 0`, étiquette MLflow |
| Modèles gelés et critères inchangés | Oui | `src/prediction`, `freezes` et `configs` sans différence avec `main` |
| Aucune approbation par l'agent | Oui | Aucun outil n'existe, tests 6 et 7 de l'agent |
| Aucun envoi externe | Oui | Groq non configuré, télémétrie MLflow et LangSmith coupées |
| Aucun secret ni image dans Git | Oui | Contrôle avant l'envoi |

## Statuts scientifiques

| Sujet | Statut conservé |
|---|---|
| AI4I G2 | Bloqué |
| RNF | Non pris en charge |
| SCANIA, Test officiel | Verrouillé |
| SCANIA, calibration | Non validée, 0 sur 4 |
| Vision | Vérité terrain et droits non résolus |
| Temps restant | Temps avant réparation enregistrée |
