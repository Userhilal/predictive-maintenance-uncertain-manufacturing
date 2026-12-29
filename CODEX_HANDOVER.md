# Reprise différentielle Maintenance Lab

## Mission prioritaire RAG multilingue (reprise depuis05aaf4a)

| Travail | Statut | Preuve |
|---|---|---|
| Diagnostic FR | COMPLETED | docs/rag/multilingual/baseline_failure_diagnosis.json ; mots non traduits et couverture lexicale bloquante, aucun enrichissement sur anciennes questions |
| Encodeurs et index | COMPLETED | E5 et reranker non génératifs déjà en cache, empreintes LFS officielles vérifiées ; nouvel index e5-small-v2,592 passages/593 fenêtres, anciens index conservés |
| Développement comparatif | COMPLETED | development_comparison_v1/v2.json ; rerank10 choisi sur développement :FR5/6 contre3/6 baseline, refus6/6, anglais inchangé, médianeFR2,44s contre4,13s avec20 candidats |
| Configuration et source finales | IN PROGRESS | configs/manufacturing_rag_multilingual_frozen.json ; à committer avant ouverture du final interne |
| Final interne aveugle | IN PROGRESS | Sceau committé747d27c ; agent annotateur isolé, aucune indépendance humaine revendiquée ; principal ne l'a pas encore ouvert |
| Annotation humaine externe | BLOCKED | Kit docs/rag/independent_annotation_kit.md pour Hind/Asmaa/expert ; jeu humain non fourni |
| Dashboard et LangGraph | IN PROGRESS | Opt-in MANUFACTURING_RAG_CONFIG ; défaut lexical préservé, dégradation visible et propagée aux doutes de l'agent ; essai réel à terminer |

Ne pas régler sur le final après sa première ouverture. Les anciennes mesures923 tests et30/31 ci-dessous restent historiques, ne pas les annoncer comme réexécutées pour cette mission ciblée.

Référence : `67b363b5e4c27116c10c8e9a92e1e1c3872973d5`, branche `codex/finalisation-pfa`.

## Contraintes conservées

Aucun entraînement, recalibrage, changement de seuil, accès au Test protégé ou remplacement de modèle. AI4I 2020 est un benchmark simulé par ses auteurs. Les trois sources restent indépendantes. Aucun appel payant, aucune utilisation de LLM génératif local. Contributions de Hind HILAL et Asmaa conservées.

## Suivi

| Travail | Statut | Preuve / prochaine action |
|---|---|---|
| Localisation et état Git initial | COMPLETED | Dépôt C:/PFA/predictive-maintenance-uncertain-manufacturing ; arbre initial propre ; main et origin/main à la référence ci-dessus. Copie USB préservée. |
| Lecture des consignes et preuves existantes | COMPLETED | CLAUDE.md, README, tests/README, guides et suivi finalisation lus. Aucun AGENTS.md trouvé dans le dépôt. |
| Examen PR 103 | COMPLETED | PR ouverte, fusionnable selon GitHub ; documentation uniquement, base identique au commit de référence ; aucune fusion effectuée. |
| Inventaire SHA-256 | COMPLETED | scripts.local_packages inventory : quatre modèles enregistrés, trois modèles historiques, CLIP, deux index, AI4I, images et deux fichiers SCANIA train VERIFIED ; quatre fichiers Test PRESENT_NOT_OPENED. |
| Ressources | COMPLETED | Windows 10, Python 3.11.9, 4 processeurs logiques, RAM 23,9 Gio, C libre environ 322 Gio. Mesure dans docs/finalisation/reprise_codex/environment.json. GPU non vérifié, inférence CPU fonctionnelle. |
| Validation application, RAG, ML | COMPLETED | 829 tests racine +78 agent +10 MLOps =917, puis 6 nouveaux tests lanceur :923 distincts. Dix tests Node séparés. Aucun échec ni saut dans ces suites. Preuves sous docs/finalisation/reprise_codex. |
| Fournisseur distant gratuit | BLOCKED | Ne pas effectuer de génération tant que gratuité du compte et modèle n'est pas établie ; vérifier uniquement présence de configuration sans afficher les secrets. |
| Docker | BLOCKED | Aucun daemon accessible via docker_engine ; lecture config utilisateur refusée. Lancement Windows reste possible. |
| Agent, MLOps, parcours, navigateur | COMPLETED | Application 8765 et MLflow 5000 réellement lancés ;17/17 décisions,30/31 acceptation M5 non observé,26/26 Edge,50 contrôles Windows et5 délégués couverts par recettes. Agent LangGraph déterministe, génération distante non validée. |
| Évaluation RAG | COMPLETED | Recall corrigé, index/questions configurables, sorties exclusives v2. Jeu exploratoire committé avant mesure :FR1/6,EN6/6,8/8 refus,12/12 citations fidèles. Ne constitue pas validation externe indépendante. |
| Amélioration RAG français | BLOCKED | Aucun réglage du moteur sur questions exposées. Protocole docs/rag/reprise_evaluation_protocol.md ; annotateur expert et nouveau jeu non exposé nécessaires pour validation indépendante. |
| Lancement unique | COMPLETED | scripts/start_platform.py démarre les deux services sans installation. --check validé en Windows normal sur8792/5002 ; arrêt des enfants et préservation8765/5000 vérifiés. |
| Sauvegarde | COMPLETED | data/backups/maintenance-20261229-221011-478774.zip créée et restaurée à blanc, reste privée hors Git. |
| Audit dépendances connecté | COMPLETED | Cinq environnements interrogés via OSV, aucune erreur de pagination. Avis Pillow13.0.0 confirmé sans version corrigée publiée ; legacy vision comporte d'autres avis. Aucun upgrade ni déclaration d'absence de vulnérabilité. |
| PR finale | COMPLETED | PR104 en brouillon, commits et preuves publiés. Dix workflows publics réussis sur7d569dc ; snapshots dans ci_validation.json. Le contrôle d'intégration du dernier commit est à lire dans GitHub (les changements du lanceur sont postérieurs à cet instantané). PR103 non fusionnée, merge-tree sans conflit. Aucun merge/release. |
| Supports de soutenance | COMPLETED | Complément académique et scénario vidéo dans docs/finalisation/reprise_codex/SOUTENANCE.md. Vraie présentation12 slides data/processed/reprise_codex/defense/output/Maintenance_Lab_Soutenance_v2.pptx ; SHA et contrôles dans PRESENTATION.md. Mémoire institutionnel intégral et vidéo enregistrée restent à produire. |
| Réentraînement / calibration | BLOCKED | Accord écrit des deux auteures requis par CLAUDE.md ; aucun entraînement lancé. |
| Release | BLOCKED | Choix de licence requis ; ne pas publier. |

## Décisions et prochaines tâches exactes

1. Consulter docs/finalisation/reprise_codex/BILAN_REPRISE.md et les preuves avant toute nouvelle exploration.
2. Relire les supports académiques, ouvrir le PPTX dans PowerPoint et répéter sur le poste exact de soutenance. Le support est généré et inspecté, pas encore ouvert nativement.
3. Lire le statut de la PR104 et de sa CI sur le dernier SHA avant revue ; ne pas fusionner sans accords. Les preuves livrées correspondent à leurs commits indiqués, pas à une future modification.
4. Pour une nouvelle expérience RAG, obtenir un ensemble expert non exposé ; ne régler ni vocabulaire ni seuil sur le jeu exploratoire désormais lu.
5. Configurer Groq uniquement en environnement privé après vérification du compte gratuit/quotas et consentement ; aucune clé dans le chat ni Git.
6. Pour Docker, rétablir le moteur Linux ; ne pas déclencher scania-source-audit.yml : il télécharge et audite les Test officiels. Garder cette action exclue sans protocole approuvé.
7. Ne relancer aucune suite déjà réussie sans modification pertinente. Les captures contenant des photos Kaggle restent hors Git, sous data/processed/reprise_codex.

## Commits de travail

- `70dd7f2` : rappel documentaire et évaluation reproductible.
- `57df296` : transport navigateur borné, diagnostics et tests CI.
- `1218f3a` : guide agent distant et configuration d'exemple.
- `7d569dc` : environnement correct pour validation navigateur.
- `1c78b06` : lanceur unique, tests et documentation.
- `933753f` : bilan, preuves de validation et supports académiques.

L'identité Git locale était celle d'Asmaa ; les commits de cette reprise utilisent explicitement Codex sans changer sa configuration. Les contributions antérieures sont intactes. Le rapport initial cite parfois un commit de mesure antérieur aux changements purement documentaires ; les preuves gardent leur contexte d'origine.

Les statuts historiques (911 sur poste Asmaa, 882 sur poste Hind, 26/26 interface, 17/17 décisions, 30/31 acceptation) ne constituent pas une nouvelle validation de cette branche.
