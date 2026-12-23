# Matrice de conformité

Mise à jour : 2026-12-22, branche `asmaa/agentic-maintenance-mlops`.

| État | Sens |
|---|---|
| **Vérifié** | Exécuté sur ce poste avec les vrais composants, avec une preuve |
| **Partiel** | Fonctionne avec les vrais modèles, mais une limite mesurée ou un accord manque |
| **Bloqué** | Impossible sans un fichier, une donnée ou un accord extérieur |

## 1. Exigences de l'encadrante

D'après les schémas et la vidéo transmis par Asmaa.

| Exigence | État | Ce qui existe | Preuve ou manque |
|---|---|---|---|
| Six mesures en entrée | Vérifié | Formulaire contrôlé, une mesure absente n'est jamais devinée | Validation Windows, étape E1 |
| Nommer le type de panne, plusieurs à la fois | Vérifié | Quatre modèles indépendants. L'utilisateur ne choisit pas la panne | Étapes E1, E2 et E17 de la [preuve](../acceptance/final/decision.json). Les 1 497 lignes de validation redonnent exactement les valeurs publiées |
| Cinq types de panne | Partiel | HDF, PWF, OSF fiables sur données simulées, TWF faible (F1 de 0,15) | **RNF non pris en charge** : aucune mesure ne l'explique, voir l'[audit](../modeling/scientific_audit.md) |
| Expliquer la prédiction | Vérifié | Mesures qui ont le plus compté, seuil et désaccord entre modèles | [31 scénarios](../acceptance/final/scenarios.json), navigateur |
| Photo facultative | Partiel | Modèle séparé, contrôle de qualité, « image non concluante » | Étape E3. Type de défaut juste à 44 % seulement, étiquettes non vérifiées par un expert |
| Accord entre photo et mesures | Partiel | Six états, aucun score combiné | Étape E3 et tests. Une photo de fissure reconnue avec assez de confiance n'a jamais été observée (M5) |
| Impact : production, arrêt, coûts, criticité | Vérifié | Valeurs de l'utilisateur, intervalles, scénario hypothétique signalé | Étapes E4 et E17, comparées à un calcul séparé |
| Propagation aux autres machines | Vérifié | Liens déclarés, réserve et part touchée | Étape E4 |
| Orientation : maintenance, réparer ou acheter, revue humaine | Partiel | Règles versionnées, raison de chaque critère | Étapes E5 et E7. Seuils à valider par l'exploitant ou l'encadrante |
| Réparer ou remplacer, plusieurs critères | Vérifié | Coût, arrêt, délai, durée de service, faisabilité, budget, fournisseur | Étape E6, avec des valeurs inventées et signalées. Aucun coût réel fourni |
| Recommandations documentées | Vérifié | 25 phrases liées à une page vérifiée des quatre manuels publics | Étapes E11 et E13. [Provenance et droits](../rag/manufacturing_sources.md) |
| Planifier l'intervention | Vérifié | Priorité, date, durée, responsable, ressources, conflits | Étape E9, `tests/integration/test_planning.py` |
| Validation humaine | Vérifié | Une autre personne, avec un motif. Journal chaîné | Étapes E8, E14 et E16 |
| Rapport final complet | Vérifié | 17 sections, des mesures à la validation | Étape E10, relu dans le navigateur |

## 2. Les dix demandes de développement

| Demande | État | Preuve |
|---|---|---|
| 1. Impact d'une panne | **Vérifié** | `src/decision_support/case.py`, `propagation.py`, étapes E4 et E17 |
| 2. Orientation justifiée | Partiel, seuils à valider | [`decision_routing.json`](../../configs/decision_routing.json), `routing.py`, étapes E5 et E7 |
| 3. Réparer ou remplacer | **Vérifié** | `options.py`, étape E6 |
| 4. Planning | **Vérifié** | `planning.py`, `src/store.py`, page Planning, étape E9 |
| 5. Documents et OCR dans l'application | **Vérifié** | Import, lecture d'une page numérisée, approbation par une autre personne et citation : [validation Windows](../acceptance/windows_validation.md) |
| 6. Agent relié aux nouveaux modules | **Vérifié** | 17 outils, 76 tests, étapes E12 et E13, 68 plans inchangés : [agent.md](../architecture/agent.md) |
| 7. Rapport final | **Vérifié** | `src/reports.py`, étape E10 |
| 8. Audit scientifique approfondi | **Vérifié** | [scientific_audit.md](../modeling/scientific_audit.md), [scientific_limits.json](../modeling/scientific_limits.json), sans entraînement |
| 9. Documentation | **Vérifié** | [Comparatif](../benchmark.md), [planning](planning.md), [diagrammes](../architecture/uml.md), [guide](../guide_utilisateur.md) |
| 10. Tests, Windows, MLflow, Docker, artefacts | **Vérifié** | Tableau des tests ci-dessous, [docker.md](../architecture/docker.md), [artifacts.md](artifacts.md) |

**« Vérifié » décrit le logiciel avec les modèles enregistrés, pas la justesse d'un modèle ni une utilisation en usine.**

## 3. Autres parties du projet

| Sujet | État | Preuve ou manque |
|---|---|---|
| Inventaire des modèles et empreintes | Vérifié | [artifact_inventory.json](artifact_inventory.json) |
| Restauration des modèles | Vérifié | Les 11 fichiers d'origine de Hind, installés avec `scripts/restore_models.ps1`, empreintes conformes |
| Manuels industriels | Vérifié | 4 PDF conformes, 592 passages. Questions françaises jamais vues : 2 sur 10 seulement, voir le [rapport](../modeling/evaluation_report.md#5-manufacturing-documents) |
| Modèle binaire H1 | Vérifié | Chargé et authentifié. Mise en service bloquée (G2) |
| Flotte SCANIA | Vérifié | Quinze scénarios S1 à S15 identiques à ceux de Hind, étape E14. Score de classement, jamais une probabilité |
| Documents SCANIA | Vérifié | 15 questions justes sur 15, dont 4 refus attendus |
| Agent sans clé et avec modèle local | Vérifié | Mode toujours affiché |
| Groq | Non exécuté | Aucune clé, et l'envoi externe demande un accord |
| MLflow | Vérifié | 8 expériences, 43 exécutions, chacune reliée à sa preuve |
| Recette de bout en bout | Vérifié | [Verdict `COMPLETE`](../acceptance/README.md#complete-acceptance) avec les vrais modèles. Preuve de Hind inchangée |
| CI sur GitHub | Vérifié | 13 contrôles. État à jour dans la [demande de fusion](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/99), en relecture et non fusionnée |

## 4. Tests exécutés

Sur ce poste, le 2026-12-22, après le dernier changement de code.

| Suite | Résultat |
|---|---|
| Application, documents, livrables | 250 réussis, 0 sauté |
| Agent, dont le vrai modèle H1 et les vrais manuels | 76 réussis |
| MLflow | 10 réussis |
| AI4I publique | 79 réussis |
| SCANIA publique | 182 réussis |
| Suite complète des modèles, avec le garde du Test | 541 réussis, 0 ouverture |
| 31 scénarios de Hind | 30 réussis, 0 échec, 1 non observé (M5) |
| Parcours de décision | 17 réussis sur 17 |
| Validation Windows, vraies requêtes HTTP | 50 réussis, 0 échec, 5 bloqués et couverts par les deux lignes ci-dessus |
| Docker, conteneur réel, avant la restauration des modèles | Démarrage, H1 authentifié, agent, page numérisée lue par Tesseract, approbation par une autre personne, données en lecture seule : tout est correct |

## 5. Contraintes respectées

| Contrainte | Vérification |
|---|---|
| `main` non modifiée, pas de push forcé ni de fusion | Historique Git |
| Stash et sauvegardes conservés | `git stash list` |
| Fichiers Test protégés jamais ouverts | Garde pendant la suite complète : 0 ouverture |
| Aucun entraînement, aucune recalibration | `models_trained: 0`, étiquettes MLflow |
| Modèles, empreintes et seuils scientifiques inchangés | `freezes`, `configs/model_registry.json`, `src/prediction` identiques à `main` |
| L'agent n'approuve rien | Aucun outil n'existe, tests dédiés |
| Aucun envoi externe | Aucune clé, télémétrie coupée |
| Aucune donnée inventée | Aucun coût par défaut. Une valeur simulée est nommée « simulée » ou « hypothétique » |

## 6. Statuts scientifiques conservés

| Sujet | Statut |
|---|---|
| AI4I G2 | Bloqué |
| RNF | Non pris en charge |
| SCANIA, Test officiel | Verrouillé |
| SCANIA, calibration | Non validée, 0 sur 4 |
| Vision | Vérité terrain et droits non résolus |
| Temps restant | Temps avant réparation enregistrée, pas une durée de vie |

## 7. Blocages réels

| Blocage | Ce qu'il faut | Qui |
|---|---|---|
| Seuils d'orientation | Validation écrite | Exploitant ou encadrante |
| TWF fiable, RNF | Données réelles : ce jeu ne le permet pas | — |
| Vision qualifiée | Environ 100 images par classe, vérifiées, avec droits | Expert et ayants droit |
| Calibration SCANIA | Protocole nouveau et approuvé | Les deux, avec revue |
