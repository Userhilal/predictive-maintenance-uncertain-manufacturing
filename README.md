# Maintenance Lab

**Maintenance prédictive dans un processus de fabrication incertain.** Projet de fin d'année, EMSI, par Asmaa El Rherari et Hind Hilal.

Application académique qui aide à décider d'une intervention quand les preuves sont incomplètes. Elle fonctionne sur un seul ordinateur,
en français, et n'agit jamais seule. **C'est un prototype de recherche, sans validation industrielle.**

## Lancer l'application

Sur un ordinateur déjà installé, une seule commande démarre l'application, son agent et MLflow :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.start_platform
```

| Adresse | Contenu |
|---|---|
| [127.0.0.1:8765](http://127.0.0.1:8765/) | Application |
| [127.0.0.1:5000](http://127.0.0.1:5000/) | Historique des expériences (MLflow) |

`Ctrl+C` arrête ce que la commande a démarré, et rien d'autre. Port occupé : ajoutez `--port 8790 --mlflow-port 5001`.

**Première installation :** lancez `.\scripts\start_platform.ps1`, qui prépare les environnements. Les modèles et les données ne sont pas dans
Git : suivez le [guide de déploiement](docs/finalisation/FINAL_DEPLOYMENT_GUIDE.md).

## Ce que fait l'application

| Activité | Fonctions |
|---|---|
| **Équipement industriel** | Prédit quatre défaillances à partir de six mesures, avec une photo facultative. Explique chaque score, simule un changement de mesure, cite les manuels avec la page, estime l'impact avec vos valeurs et oriente vers maintenance, réparation ou achat, ou revue humaine |
| **Flotte de véhicules** | Rejoue des historiques réels, classe les véhicules par risque, montre les courbes de survie et propose des inspections |
| **Décisions** | Proposition, approbation par une autre personne, planning, conflits de ressources, stock, compte rendu, rapport imprimable et journal vérifiable |
| **Agent** | Suit le dossier ouvert, répond en appelant ces outils et indique la prochaine action. Il ne peut ni approuver, ni modifier une prédiction, ni fermer un ordre de travail |

Chaque dossier suit cinq étapes : **surveiller, diagnostiquer, comprendre, décider, agir et suivre**. Une barre en haut des pages montre l'étape en cours
et la prochaine action. Les deux activités sont indépendantes. Leurs données ne sont jamais mélangées.

## Résultats mesurés

| Partie | Ce qui fonctionne | Ce qui ne fonctionne pas |
|---|---|---|
| Défaillances | F1 de 0,94 à 1,00 sur trois défaillances | Ces défaillances sont des formules d'un jeu simulé. F1 de 0,15 pour l'usure de l'outil. Aucun modèle pour les défaillances aléatoires |
| Photos | 49 pièces abîmées signalées sur 53 | Type de défaut juste à 44 %. Étiquettes et droits non vérifiés |
| Risque de la flotte | Contrôler 5 % des véhicules trouve 31 réparations sur 120, contre 4 avec l'âge seul | Deux alertes sur trois sont fausses au seuil de revue |
| Survie de la flotte | Indice de concordance de 0,75 | Non calibré : 0 candidat accepté sur 4. Le Test officiel reste fermé |
| Documents | 25 citations sur 25 à la bonne page. 12 questions hors sujet sur 12 refusées sur le dernier jeu | 5 questions de contrôle sur 18 ne trouvent pas la bonne page, dont 4 sur 14 en français |

Un score n'est pas une probabilité. Détails : [rapport d'évaluation](docs/modeling/evaluation_report.md), [audit scientifique](docs/modeling/scientific_audit.md),
[limites](docs/finalisation/FINAL_LIMITATIONS.md).

## Documentation

| Besoin | Document |
|---|---|
| Utiliser l'application | [Guide utilisateur](docs/guide_utilisateur.md) |
| Installer, sauvegarder, dépanner | [Guide de déploiement](docs/finalisation/FINAL_DEPLOYMENT_GUIDE.md), [guide Windows](dashboard/README.md), [Docker](docs/architecture/docker.md) |
| Comprendre la conception | [Architecture](docs/architecture/platform.md), [diagrammes](docs/architecture/uml.md), [agent](docs/architecture/agent.md), [MLflow](docs/architecture/mlops.md) |
| Vérifier les modèles | [Fiches des modèles](docs/modeling/model_cards.md), [recherche documentaire](docs/finalisation/FINAL_RAG_EVALUATION.md), [données](docs/datasets/usage_matrix.md) |
| Voir l'état du projet | [Audit de la version finale](docs/finalisation/FINAL_RELEASE_AUDIT.md), [parcours exécutés](docs/finalisation/FINAL_END_TO_END_REPORT.md), [limites](docs/finalisation/LIMITES_RESIDUELLES.md), [journal des changements](CHANGELOG.md) |
| Relancer les tests | [Commandes de test](tests/README.md), [recette](docs/acceptance/README.md) |
| Présenter le projet | [Checklist](docs/finalisation/FINAL_DEMO_CHECKLIST.md), [Démonstration](docs/finalisation/FINAL_DEMO_GUIDE.md), [scénario de soutenance](docs/scenario_soutenance.md), [comparatif](docs/benchmark.md) |
| Restaurer les modèles | [Artefacts locaux](docs/progress/artifacts.md), [fichiers manquants](docs/progress/artefacts_manquants_hind.md) |

## Données

| Jeu | Utilisation | Limite |
|---|---|---|
| [AI4I 2020](https://data.mendeley.com/datasets/5ww3zv87y7/1) | Défaillances d'une machine | Données simulées par leurs auteurs |
| [SCANIA Component X](https://researchdata.se/en/catalogue/dataset/2024-34/2) | Historiques réels de camions | La cible est une réparation enregistrée, pas une panne vérifiée |
| [Industrial Machinery Fault Images](https://www.kaggle.com/datasets/zara2099/industrial-machinery-fault-image-dataset/data) | Photo facultative d'une pièce | Petit jeu. Étiquettes et droits individuels non vérifiés |

**Ces trois jeux n'ont aucune machine en commun.** Leurs résultats ne sont jamais combinés. Seuls ces jeux servent à l'entraînement et à l'évaluation.
Les documents cités viennent de sources publiques listées dans [industrie](configs/manufacturing_rag_sources.json) et [flotte](configs/scania_rag_sources.json).

Ne mettez jamais dans Git les données brutes, les photos, les modèles, les documents privés ou une clé d'accès.

## Organisation du dépôt

```text
dashboard/   Interface et serveur local          src/      Prédiction, recherche, décision, agent
scripts/     Lancement, évaluation, recette      tests/    Tests automatiques
configs/     Registre des modèles et règles      docs/     Conception, mesures, guides et preuves
*_env/       Environnements séparés verrouillés  data/     Données locales, hors de Git
```

`AI4I_Kaggle_corrected/` et `Three_Source_Integration/` gardent la traçabilité de la préparation des données.
Pour contribuer : [CONTRIBUTING.md](CONTRIBUTING.md).

## Points ouverts

- **Licence :** aucune n'est choisie. La version `v1.0.0` attend cette décision.
- **Photos :** elles restent sur l'ordinateur. Droits à vérifier ([issue 43](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/issues/43)).
- **Flotte :** une nouvelle calibration demande un protocole approuvé avant tout calcul.
- **Coûts et règles d'exploitation :** ils doivent venir d'un exploitant. L'application n'en invente aucun.
- `vision_env` est un environnement de recherche ancien, avec des vulnérabilités connues. L'application ne l'utilise pas par défaut.
