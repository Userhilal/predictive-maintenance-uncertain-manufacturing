# Reprise différentielle Maintenance Lab

## XAI et incertitude — renforcement ciblé

| Travail | Statut | Preuve |
|---|---|---|
| Audit différentiel mécanismes existants | COMPLETED | docs/xai/RESULTS.md : Shapley médian multimode distinct du TreeSHAP binaire historique ; OOD/missing/fusion déjà présents |
| Vérification SHAP et archives | COMPLETED |31 tests scientifiques, zéro saut, trois avertissements de dépréciation ; global historique vérifié par empreintes sans refaire l’expérience |
| Lisibilité et rapports | COMPLETED | Vocabulaire causal retiré, barres accessibles ; rapport OOD quatre scores affichés→zéro, calculs inchangés |
| What-if | COMPLETED | Négatifs/zéros non admis signalés côté UI, aucun manquant imputé ; abstention conjointe existante vérifiée, pas de nouvelle contrainte physique apprise |
| Propagation agent/survie | COMPLETED | EXPLANATION_SCOPE, quantiles non CI dans UI/agent/rapports ; agent déterministe, aucun appel Groq |
| Tests et navigateur | COMPLETED |249 intégration,101 agent,31 science ;9 contrôles finaux recoupants ; Edge sur8771, zéro erreur runtime |
| Calibration/réentraînement/nouveau seuil | NOT APPLICABLE | Non autorisés ni nécessaires à cette mission ; aucune intervention |
| Validation industrielle/humaine indépendante | BLOCKED | Pas de causalité, couverture individuelle ou gain prédictif démontré ; limites TWF/RNF/vision/SCANIA conservées |

Référence b1bdcf2 ; rapport `docs/xai/RESULTS.md`, preuves et protocole dans ce dossier. QA8771 rechargé avec derniers libellés, base dédiée. Instances utilisateur/Groq8768 intactes. Configurations/index/preuves RAG et preuves Groq inchangés. Aucun modèle ni source de calcul prédictif, seuil ou verrou racine modifié ; aucun accès aux Test protégés.

Prochaines tâches exactes : revue humaine de PR104 sans fusion ; toute évolution scientifique de calcul/calibration nécessite accord et nouveau protocole. Ne pas refaire les missions RAG/Groq ni les expériences globales SHAP archivées. Conserver les données QA et toutes les modifications utilisateur.


## Validation réelle Groq achevée sur8768

| Travail | Statut | Preuve |
|---|---|---|
| Clé/projet/génération | COMPLETED | Clé saisie par titulaire, précontrôle ; trois appels réels openai/gpt-oss-20b sans accès Codex à la clé ; permissions de génération effectives |
| Comparatif déclaré | COMPLETED |16/16 comme déterministe, un seul appel de planification,15 cas locaux ; aucun gain de pertinence revendiqué |
| Navigateur distant réel | COMPLETED | Planification et sélection extractive exécutées ; abstention documentaire honnête ; diagnostic public et même diagnostic sans consentement/faits identiques/compteur inchangé |
| Sécurité et citations | COMPLETED |7/7 gardes HTTP sans RPC ;16/16 occurrences de citations concordantes avec index public ;104 tests agent/Groq réussis, aucun saut/échec |
| Quotas | COMPLETED |3 appels, dernier en-tête97/100 requêtes restantes,8000TPM ; aucun quota épuisé intentionnellement, aucun modèle alternatif |
| Gain LLM / validation experte | BLOCKED | Aucun gain établi sur ce jeu ; annotations internes, expertise humaine séparée |

Rapport actuel `docs/agent/finalisation/GROQ_REAL_RESULTS.md`. Source agent/config exécutées360bb19, protocoles3ebd622 etc454555. Aucun réglage après comparaison ; seulement correction de portée dans le script navigateur, trace déjà produite récupérée sans nouvel appel. Serveur titulaire8768 laissé actif, clé jamais lue ni publiée. RAG Round2 et modèles prédictifs inchangés ; aucun Test protégé. Les sections suivantes conservent les étapes historiques antérieures et leurs blocages datés.

Prochaines tâches exactes : revue humaine des preuves/PR104 sans fusion ; si une évolution de prompt/routage est souhaitée, préparer un nouveau développement/jeu, pas de réglage sur ces16 cas ni sondes exposées. Ne pas réexécuter la comparaison réussie. Ne jamais demander au titulaire de partager la clé ; repli déterministe et consentement par requête préservés.


## Agent distant — finalisation ciblée depuis21793dc

| Travail | Statut | Preuve |
|---|---|---|
| Graphe et outils existants | COMPLETED | Graphe inchangé ;95 tests agent +250 intégration/Groq ;20 contrats finaux recoupants |
| Consentement et anti-hallucination | COMPLETED | cloud_consent par requête, remise à zéro UI, faits distants sélectionnés par identifiants uniquement ; aucun outil d’écriture offert au fournisseur |
| Groq connecté à l’architecture | COMPLETED | Schéma strict, erreurs et repli, pause60s, statut des en-têtes de quotas ; tests simulés clairement distincts |
| Compte gratuit organisation | COMPLETED | Titulaire confirme Free0$, modèles20b/120b/Qwen,10RPM/100RPD/8000TPM/200000TPD chacun ; déclaration utilisateur, pas audit API |
| Projet, clé et génération réels | COMPLETED | Voir validation réelle ci-dessus ; clé jamais lue par Codex |
| Jeu déclaré et comparaison locale | COMPLETED | Protocole3ebd622 ;16/16 avant et après, mêmes14 sources ; pas un gain scientifique de LLM |
| Comparaison règles / Groq réel | COMPLETED |16/16, un seul appel distant dans les16 cas ; aucun réglage après lecture |
| Dashboard réel et outils authentiques | COMPLETED | Edge8769, consentement false/reset, deux sources, refus approbation ; diagnostic/risques réels ; ressources vides explicites |
| Proposition industrielle observée | BLOCKED | Premier véhicule sans condition de proposition ; aucune donnée/coût inventé pour la provoquer ; création PENDING couverte par fixtures logicielles |

Rapport `docs/agent/finalisation/RESULTS.md`, guide `SETUP_GROQ.md`. Lancement sécurisé depuis le dépôt : `./scripts/start_groq_agent.ps1 -Model "openai/gpt-oss-20b" -VerifiedFree`, saisie masquée, aucune écriture de clé. Le modèle cité est candidat selon documentation officielle, pas vérifié sur un compte. Instance déterministe QA active8769 ;8768 réservé au lancement distant par le titulaire. Préserver8765/8766/8767/MLflow.

Prochaines tâches exactes : Free et quotas organisation confirmés par le titulaire ; vérifier les permissions/quotas DU PROJET, lancer le script local avec saisie masquée et précontrôle GET/models, puis une seule comparaison distante vers un nouveau fichier `data/processed/agent_finalisation/groq_actual.json` et validation UI consentie. Pas de génération sans ces prérequis, pas de clé dans le chat. Examiner la CI et PR104 sans fusion. RAG Round2, index, modèles prédictifs et Test protégés intacts. Aucun audit ni expérience RAG repris.


## Reprise Round 2 achevée — 2026-12-30

Référence gelée : `0fae382bccbd0ad9d1ebb06d9624f329fc2c5fbc`. Branche `codex/finalisation-pfa`, PR #104 sans fusion.

| Travail | Statut | Preuve |
|---|---|---|
| Préservation et gel | COMPLETED | Modifications interrompues conservées ; configurations antérieures intactes ; SELECTION.md et configuration committées avant final |
| Nouveau final scellé | COMPLETED | docs/rag/round2/final.json ; FR 7/10→9/10, EN 5/10→10/10 vs ancien candidat ; FA FR1/6 et EN0/6 inchangées ; aucun réglage après exposition |
| Tests ciblés | COMPLETED | 311 RAG/intégration +80 agent, aucun échec ni saut ; logs docs/rag/round2 |
| Dashboard et LangGraph | COMPLETED | Instance dédiée8767, vrai Edge ;2 sources, refus sans passages, avertissement expérimental, zéro erreur runtime ; ui_validation.json |
| Validation humaine/citations sémantiques | BLOCKED | Annotations IA internes seulement ; nouveau final humain et revue experte indispensables |
| Promotion du défaut | BLOCKED | Lexical maintenu par défaut jusqu’à validation humaine ; nouveau candidat opt-in uniquement |
| Nouvel index FP32 / entraînement | NOT APPLICABLE | Encodage inchangé, ancien index conservé ; INT8 rejeté avant qualité pour mémoire |

Rapport exhaustif et comparaisons : `docs/rag/round2/RESULTS.md`. Config opt-in : `configs/manufacturing_rag_round2_frozen.json`. Décision : meilleur candidat interne selon critères préannoncés, pas validation experte ni passage en production. Aucun changement prédictif ou accès aux Test protégés.

Prochaines tâches exactes : faire annoter un nouveau final humain via le kit indépendant ; examiner pertinence des extraits et le faux accepté français ; toute évolution nécessite nouveau développement/final, jamais réglage sur Round2 désormais exposé. Conserver le lexical et les configurations gelées ; lire la CI du dernier SHA de PR104, ne pas fusionner. Les sections suivantes sont l’historique Round1 et plateforme.


## Mission prioritaire RAG multilingue (reprise depuis05aaf4a)

| Travail | Statut | Preuve |
|---|---|---|
| Diagnostic FR | COMPLETED | docs/rag/multilingual/baseline_failure_diagnosis.json ; mots non traduits et couverture lexicale bloquante, aucun enrichissement sur anciennes questions |
| Encodeurs et index | COMPLETED | E5 et reranker non génératifs déjà en cache, empreintes LFS officielles vérifiées ; nouvel index e5-small-v2,592 passages/593 fenêtres, anciens index conservés |
| Développement comparatif | COMPLETED | development_comparison_v1/v2.json ; rerank10 choisi sur développement :FR5/6 contre3/6 baseline, refus6/6, anglais inchangé, médianeFR2,44s contre4,13s avec20 candidats |
| Configuration et source finales | COMPLETED | Code b1aa616 et config b3d6419 committés avant ouverture ; configs/manufacturing_rag_multilingual_frozen.json, paramètres inchangés depuis |
| Final interne aveugle | COMPLETED | FR1/12→5/12, EN2/12→2/12 avec mêmes passages/statuts, refus12/12, citations candidat15/15 ; agent annotateur isolé, aucune indépendance humaine revendiquée ; final désormais exposé, interdit pour réglage |
| Annotation humaine externe | BLOCKED | Kit docs/rag/independent_annotation_kit.md pour Hind/Asmaa/expert ; jeu humain non fourni |
| Dashboard et LangGraph | COMPLETED | Instance réelle8766, API et Edge ;3 passages, refus sans passages,3 sources agent avec avertissement expérimental visible ; défaut8765 préservé |
| Non-régression ciblée | COMPLETED |304 tests RAG/intégration,80 agent, aucun échec ni saut. Ancien exploratoire après gel :FR1/6→4/6, EN6/6 inchangé,8/8 refus ; aucun réglage après lecture |
| CI du code multilingue | COMPLETED | Cinq workflows publics réussis sur644be8b, instantané docs/rag/multilingual/ci_source_validation.json ; lire les derniers contrôles documentaires dans la PR104 |

Rapport de cette mission : `docs/rag/multilingual/RESULTS.md`. Choix : hybride+rerank10, environ2,67s médiane FR et1,12Gio RSS parent+worker lors du final ; opt-in expérimental, aucune promotion de la baseline. Index/versionné `data/processed/rag/manufacturing/e5-small-v2` ; poids déjà en cache, aucun environnement réinstallé. API8766 sur base dédiée ; instances8765 et5000 intactes. Activer par `MANUFACTURING_RAG_CONFIG=configs/manufacturing_rag_multilingual_frozen.json` avant un nouveau processus.

### Prochaines tâches exactes RAG

1. Faire annoter un **nouveau** final humain via docs/rag/independent_annotation_kit.md : pages, fragments et pertinence des citations ; ne pas réutiliser le final interne désormais exposé pour choisir paramètres.
2. Conserver configs/manufacturing_rag_multilingual_frozen.json et le moteur lexical. Toute évolution de classement ou seuil réclame un nouveau protocole/développement/final et un nouvel index si l'encodage change.
3. Le dense/hybride sans reranker accepte4/6 questions FR hors corpus du final : ne pas l'activer en production malgré son rappel supérieur.
4. Le score anglais2/12 sur le nouveau final est un problème préexistant, pas une régression : la politique préserve exactement la baseline ; une amélioration anglaise nécessite une expérience séparée, pas un réglage sur ce final.
5. Lire la CI de la PR104 au dernier SHA ; ne pas fusionner. Les modèles prédictifs, leurs seuils, verrous racine et Test protégés sont inchangés.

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
