# Matrice de conformité

Mise à jour : 2026-12-22, branche `asmaa/agentic-maintenance-mlops`.

| État | Sens |
|---|---|
| **Vérifié** | Exécuté sur ce poste avec les vrais composants, avec une preuve |
| **Partiel** | Code terminé et testé, mais sur des prédictions simulées, car un modèle manque ici |
| **Bloqué** | Impossible sans un fichier, une donnée ou un accord extérieur |

## 1. Exigences de l'encadrante

D'après les schémas et la vidéo transmis par Asmaa.

| Exigence | État | Ce qui existe | Preuve ou manque |
|---|---|---|---|
| Six mesures en entrée | Vérifié | Formulaire contrôlé, une mesure absente n'est jamais devinée | Validation Windows |
| Nommer le type de panne, plusieurs à la fois | Partiel | Quatre modèles indépendants. L'utilisateur ne choisit pas la panne | Mesuré chez Hind. Paquet `ai4i_modes` absent ici |
| Cinq types de panne | Partiel | HDF, PWF, OSF fiables sur données simulées, TWF faible (F1 de 0,15) | **RNF non pris en charge** : aucune mesure ne l'explique, voir l'[audit](../modeling/scientific_audit.md) |
| Expliquer la prédiction | Partiel | Mesures qui ont le plus compté, seuil et désaccord entre modèles | Même paquet |
| Photo facultative | Partiel | Modèle séparé, contrôle de qualité, « image non concluante » | Paquet `vision_defects` absent. Type de défaut juste à 44 % seulement |
| Accord entre photo et mesures | Partiel | Six états, aucun score combiné | Tests d'intégration |
| Impact : production, arrêt, coûts, criticité | Partiel | Valeurs de l'utilisateur, intervalles, scénario hypothétique signalé | `tests/integration/test_decision_case.py`, contrôle à la main dans le navigateur |
| Propagation aux autres machines | Partiel | Liens déclarés, réserve et part touchée | Mêmes preuves |
| Orientation : maintenance, réparer ou acheter, revue humaine | Partiel | Règles versionnées, raison de chaque critère | Seuils à valider par l'exploitant |
| Réparer ou remplacer, plusieurs critères | Partiel | Coût, arrêt, délai, durée de service, faisabilité, budget, fournisseur | Aucun coût réel fourni |
| Recommandations documentées | Partiel | 25 phrases liées à une page vérifiée des quatre manuels publics | [Provenance et droits](../rag/manufacturing_sources.md). Pannes de départ simulées, faute de modèle |
| Planifier l'intervention | Partiel | Priorité, date, durée, responsable, ressources, conflits | `tests/integration/test_planning.py` |
| Validation humaine | Partiel | Une autre personne, avec un motif. Journal chaîné | Refus vérifiés en réel, approbation testée sur diagnostic simulé |
| Rapport final complet | Partiel | 17 sections, des mesures à la validation | Rapport ouvert et relu sur diagnostic simulé |

## 2. Les dix demandes de développement

| Demande | État | Preuve |
|---|---|---|
| 1. Impact d'une panne | Partiel | `src/decision_support/case.py`, `propagation.py` |
| 2. Orientation justifiée | Partiel | [`decision_routing.json`](../../configs/decision_routing.json), `routing.py` |
| 3. Réparer ou remplacer | Partiel | `options.py` |
| 4. Planning | Partiel | `planning.py`, `src/store.py`, page Planning |
| 5. Documents et OCR dans l'application | **Vérifié** | Import, lecture d'une page numérisée, approbation par une autre personne et citation : [validation Windows](../acceptance/windows_validation.md) |
| 6. Agent relié aux nouveaux modules | Partiel | 17 outils, 73 tests, réponses à partir des vrais manuels, 68 plans inchangés : [agent.md](../architecture/agent.md) |
| 7. Rapport final | Partiel | `src/reports.py` |
| 8. Audit scientifique approfondi | **Vérifié** | [scientific_audit.md](../modeling/scientific_audit.md), [scientific_limits.json](../modeling/scientific_limits.json), sans entraînement |
| 9. Documentation | **Vérifié** | [Comparatif](../benchmark.md), [planning](planning.md), [diagrammes](../architecture/uml.md), [guide](../guide_utilisateur.md) |
| 10. Tests, Windows, MLflow, Docker, artefacts | **Vérifié** | Tableau des tests ci-dessous, [docker.md](../architecture/docker.md), [artifacts.md](artifacts.md) |

« Partiel » a ici une seule cause : le modèle `ai4i_modes` manque, donc aucun diagnostic réel ne peut alimenter ces modules sur ce poste.

## 3. Autres parties du projet

| Sujet | État | Preuve ou manque |
|---|---|---|
| Inventaire des modèles et empreintes | Vérifié | [artifact_inventory.json](artifact_inventory.json) |
| Restauration des modèles | Partiel | `scripts/restore_models.ps1`, testé sur des paquets d'essai, pas avec ceux de Hind |
| Manuels industriels | Vérifié | 4 PDF conformes, 592 passages. Questions françaises : 9 sur 12 trouvées du premier coup, 2 sans réponse |
| Modèle binaire H1 | Vérifié | Chargé et authentifié. Mise en service bloquée (G2) |
| Flotte SCANIA | Bloqué | `scania_c1` et `scania_survival` absents |
| Documents SCANIA | Vérifié | 15 questions justes sur 15, dont 4 refus attendus |
| Agent sans clé et avec modèle local | Vérifié | Mode toujours affiché |
| Groq | Non exécuté | Aucune clé, et l'envoi externe demande un accord |
| MLflow | Vérifié | 8 expériences, 43 exécutions, chacune reliée à sa preuve |
| Recette de bout en bout | Bloqué | [Recette complète](../acceptance/README.md#complete-acceptance) prête, mais **jamais exécutée avec les vrais modèles**. Preuve de Hind inchangée |
| CI sur GitHub | Vérifié | 13 contrôles sur 13 réussis sur `b74e0ce`. État à jour dans la [demande de fusion](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/99), en brouillon et non fusionnée |

## 4. Tests exécutés

Sur ce poste, le 2026-12-22, après le dernier changement de code.

| Suite | Résultat |
|---|---|
| Application, documents, livrables | 245 réussis, 4 sautés : `ai4i_modes` et `scania_c1` absents |
| Agent, dont le vrai modèle H1 et les vrais manuels | 73 réussis |
| MLflow | 10 réussis |
| AI4I publique | 79 réussis |
| SCANIA publique | 182 réussis |
| Suite complète des modèles, avec le garde du Test | 541 réussis, 0 ouverture |
| Validation Windows, vraies requêtes HTTP | 47 réussis, 0 échec, 8 bloqués |
| Docker, conteneur réel | Démarrage, H1 authentifié, agent, page numérisée lue par Tesseract, approbation par une autre personne, données en lecture seule : tout est correct |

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
| Quatre paquets de modèles, 11 fichiers | Transfert privé, voir [artifacts.md](artifacts.md) | Hind |
| Seuils d'orientation | Validation écrite | Exploitant ou encadrante |
| TWF fiable, RNF | Données réelles : ce jeu ne le permet pas | — |
| Vision qualifiée | Environ 100 images par classe, vérifiées, avec droits | Expert et ayants droit |
| Calibration SCANIA | Protocole nouveau et approuvé | Les deux, avec revue |
