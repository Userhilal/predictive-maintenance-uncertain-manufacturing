> Renforcement XAI : voir `docs/xai/RESULTS.md`.31 tests science,249 intégration,101 agent réussis ; contributions non causales et quantiles non CI clarifiés, scores OOD masqués dans rapports, What-if vérifié dans Edge. Aucun calcul prédictif ni RAG gelé modifié.

> Validation Groq réelle achevée : voir `docs/agent/finalisation/GROQ_REAL_RESULTS.md`. Trois appels openai/gpt-oss-20b, comparatif16/16 sans gain sur les règles, navigateur et gardes HTTP vérifiés ;104 tests réussis. Clé/projet ne sont plus bloquants. Texte historique ci-dessous conservé.

> Finalisation agent : voir `docs/agent/finalisation/RESULTS.md`. Consentement distant par requête, sélection extractive des faits, zéro outil d’approbation ;95 tests agent et250 intégration/Groq réussis,20 contrats finaux recoupants. Comparaison locale16/16 avant/après ; Groq réel BLOCKED faute de clé et compte gratuit confirmé. RAG Round2 intégralement conservé.

> Mise à jour 2026-12-30 : Round2 terminé, voir `docs/rag/round2/RESULTS.md`. Nouveau final interne : FR9/10, EN10/10 contre7/10 et5/10 ancien candidat ; FA identiques1/6 et0/6. Lexical par défaut, validation humaine encore requise. 311 tests RAG/intégration et80 agent réussis ; dashboard/LangGraph réels sur8767. Résultats ci-dessous historiques.

# Audit différentiel et préparation à la soutenance

Reprise du 29 décembre 2026, depuis `67b363b5e4c27116c10c8e9a92e1e1c3872973d5`. Branche `codex/finalisation-pfa`, [PR 104 en brouillon](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/104). Ce document complète les preuves de Hind HILAL et Asmaa El Rherari ; il ne les remplace pas.

## Verdict

**Actualisation — mission ciblée multilingue :** le [rapport RAG détaillé](../../rag/multilingual/RESULTS.md) documente un candidat réellement implémenté et testé, sans remplacer le lexical par défaut. Après gel préalable, final interne : bonnes pages FR1/12→5/12, anglais2/12 inchangé, refus12/12 et citations exactes15/15 pour le candidat. Ancien exploratoire, contrôle après gel seulement :FR1/6→4/6 etEN6/6 inchangé,8/8 refus. Ces ensembles sont distincts ; aucun score n'est comparé entre jeux comme gain scientifique. Validation humaine indépendante et pertinence des fragments encore requises.304 tests RAG/intégration et80 tests agent réussissent ; API et navigateur réels sur8766. Aucune nouvelle validation prédictive globale n'a été exécutée pour cette mission ciblée. Les sections datées ci-dessous décrivent la première reprise et restent historiques.

**Le prototype local fonctionne et ses parcours vérifiés sont présentables. La mission scientifique complète reste partielle.** Les corrections de cette reprise concernent la mesure documentaire, la robustesse des validations et le lancement. Aucune amélioration prédictive ni amélioration de la recherche française n'est démontrée. Le fournisseur distant et Docker ne sont pas validés localement. Aucune release n'est publiée.

## Audit initial

Le dépôt principal a été trouvé dans `C:/PFA/predictive-maintenance-uncertain-manufacturing`. Son arbre de travail était propre. Les branches locales, les références distantes et les cinq derniers commits ont été examinés ; `git fetch origin --prune` a confirmé `main` à la référence ci-dessus. La copie `C:/PFA/MaintenanceLab_USB/projet` a été laissée intacte. Aucun fichier utilisateur, stash, ancien index ou dataset n'a été supprimé.

Les consignes de `CLAUDE.md`, les README, les documents de finalisation, les commandes de tests et les architectures ont servi de mémoire. Le serveur HTTP Python, le frontend JavaScript sans construction, SQLite, les quatre modèles enregistrés, les deux collections documentaires, le graphe LangGraph, les stocks et le planning existaient déjà. Ils n'ont pas été réimplémentés.

La seule PR ouverte avant cette reprise était la [PR 103](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/103), d'Asmaa, consacrée au guide d'installation. Sa base correspond à `67b363b`, aucun code n'y change. La vérification locale `git merge-tree --write-tree --name-only HEAD asmaa/guide-nouvelle-machine` a réussi sans conflit sur la branche de reprise. Cette commande n'a effectué aucune fusion. La PR 103 reste à examiner et fusionner selon le processus des auteures.

Les empreintes des quatre modèles enregistrés, trois paquets historiques, poids CLIP, deux index, CSV AI4I, archive d'images et deux sources SCANIA Train sont conformes. Les quatre fichiers Test inventoriés ont le statut `PRESENT_NOT_OPENED`. Voir [inventaire complet](artifact_inventory.json). Aucun entraînement, recalibrage, changement de seuil, modification du registre ou des verrous racine n'a été effectué.

Le poste vérifié utilise Windows 10 et Python 3.11.9, quatre processeurs logiques, environ 23,9 Gio de RAM et 322 Gio libres sur C au moment de la mesure. Environ 13,6 Gio de RAM étaient disponibles. Le GPU n'a pas été identifié ; l'inférence actuelle fonctionne sur CPU. Les interrogations CIM initiales étaient refusées dans le bac à sable ; la mémoire a été mesurée par l'API Windows. Voir [mesure brute](environment.json). Aucun environnement n'a été réinstallé.

## Avant / après

| Sujet | Référence initiale | Résultat de cette reprise |
|---|---|---|
| Modèles et empreintes | Modèles gelés disponibles | Identité vérifiée, fichiers inchangés |
| Tests Python | 911 annoncés sur le poste d'Asmaa ; anciennes erreurs H1 sur le poste de Hind | 917 réussis dans les suites principales, puis 6 nouveaux tests du lanceur réussis : 923 tests distincts ; aucun échec ni saut dans ces suites |
| Recall documentaire | Dénominateur plafonné à cinq pages | Dénominateur égal à toutes les pages pertinentes ; rapport v2, six tests de régression |
| Preuves RAG | Chemins de sortie historiques fixes | Index et questions explicites, empreintes, nouvelles sorties exclusives ; anciens rapports préservés |
| Français | 2/10 dans l'ancienne évaluation exposée | Nouveau jeu exploratoire : 1/6 ; jeux différents, aucune comparaison d'amélioration recevable |
| Anglais | Résultats historiques documentés | Nouveau jeu exploratoire apparié : 6/6 |
| Navigateur | 26/26 historiques ; premier essai local interrompu silencieusement | Transport CDP borné, diagnostics conservés, dix tests Node ; 26/26 rejoués dans Edge avec agent_env |
| Commande navigateur | Environnement racine conseillé | Guide corrigé vers agent_env ; les deux échecs d'agent absent du mauvais environnement sont conservés |
| Lancement | Application et MLflow séparés | Nouveau lanceur unique sans installation ; santé des deux services et nettoyage des enfants vérifiés |
| Guide agent | Recommandait encore Ollama | Connecteur Groq existant documenté, consentement et vérification de gratuité requis ; aucun LLM local lancé |
| Parcours métier | 17/17 et 30/31 historiques | 17/17 et 30/31 reproduits, M5 non observé |

Le total Python additionne les tests distincts de `final_root_tests.txt` (829), `agent_tests.txt` (78), `mlops_tests.txt` (10) et `launcher_tests_final.txt` (6). Les répétitions de tests ciblés ou des suites initiales ne sont pas ajoutées. Les dix tests Node restent séparés.

## Preuves de validation

| Périmètre | Résultat observé | Preuve |
|---|---|---|
| Intégration, RAG, prédiction, prétraitement | 829 réussis, trois avertissements de dépréciation SHAP | [Suite principale](final_root_tests.txt) |
| Agent LangGraph | 78 réussis | [Suite agent](agent_tests.txt) |
| MLOps | 10 réussis | [Suite MLflow](mlops_tests.txt) |
| Nouveau lanceur | 6 réussis | [Tests ciblés](launcher_tests_final.txt) |
| Transport CDP | 10 réussis, aucun saut | [Tests Node](browser_protocol_tests.txt) |
| CI publique | Dix workflows réussis sur le premier commit publié ; intégration du lanceur à revérifier sur le dernier SHA | [Instantané CI](ci_validation.json), [jobs agent/MLflow/conteneur](ci_agent_mlops_jobs.json) |
| Modèles et sources | Tous les éléments vérifiables conformes | [Inventaire](artifact_inventory.json) |
| Décision complète | 17 réussis | [Recette décisionnelle](decision_acceptance.json) |
| Acceptation avec modèles réels | 30 réussis, 0 échec, 1 non observé | [Recette plateforme](platform_acceptance.json) |
| Windows via lanceur PowerShell | 50 réussis, 0 échec, 5 contrôles délégués | [Rapport Windows](windows_validation.json) |
| Interface réelle | 26 réussis, 0 échec | [Rapport navigateur](interface_check_final.json), captures locales hors Git |
| Lancement et arrêt simultanés | HTTP 200 des deux services ; ports d'essai libérés ; services initiaux préservés | [Nettoyage](launcher_cleanup.json), [santé des deux services](launcher_readiness.json) |
| RAG exploratoire | Français 1/6 ; anglais 6/6 ; 8/8 refus hors corpus ; 12/12 extraits exacts | [Évaluation v2](rag_exploratory_v2.json) |

Les cinq lignes Windows `BLOCKED` délèguent explicitement les modèles et décisions aux recettes d'acceptation ; elles ne sont pas devenues artificiellement `PASSED`. Les recettes séparées couvrent image, flotte, approbation/ordre, rapport et impact. M5 reste non observé dans la recherche authentique de la recette ; aucun exemple ne lui a été substitué.

Le workflow `scania-source-audit.yml` est volontairement exclu : il télécharge et audite aussi les Test officiels. Le déclencher sans protocole approuvé contredirait la contrainte scientifique. Le contrôle syntaxique sans déclenchement manuel est couvert par les vérifications publiques des sources. Le job conteneur a réussi dans GitHub Actions ; cela ne rétablit pas le moteur Docker du poste Windows.

Les captures originales, les rapports de navigateur initiaux échoués et les traces détaillées restent sous `data/processed/reprise_codex/`, hors Git. Certaines captures contiennent des photographies Kaggle : elles ne sont pas publiées. Le premier échec du lanceur unique provenait du refus de `taskkill` dans le bac à sable ; le nouvel essai Windows normal a vérifié son arrêt. Les essais échoués restent documentés, sans assimilation à une régression applicative.

## Résultat documentaire et protocole

Les nouvelles formulations françaises et anglaises ont été écrites à partir des pages physiques des seuls manuels approuvés, sans consulter les anciennes questions pour leur rédaction. Le fichier a été committé avant son premier passage dans le moteur. Son SHA-256 enregistré est `c5bb9d076a9e489a91a42d10e31a68b1aea77a42fecd151575d3b974016f6b87`.

Ce petit jeu de six questions répondables et quatre questions hors corpus par langue est **exploratoire** : un seul développeur a choisi les pages, l'annotation n'est pas exhaustive et les traductions sont appariées. Ce n'est pas une validation indépendante par des experts. MRR@5 vaut 0,1667 en français et 0,9167 en anglais ; Recall@5 des pages jugées vaut respectivement 0,1667 et 1. La fidélité textuelle des citations ne garantit pas leur pertinence ni l'utilité de la réponse.

Les échecs confirment la limite du vocabulaire bilingue local. Aucun synonyme ni seuil n'a été réglé sur ce jeu exposé. Le [protocole suivant](../../rag/reprise_evaluation_protocol.md) prévoit une annotation indépendante, un développement séparé et un nouveau jeu final non exposé avant comparaison. Une traduction distante des questions ou un modèle d'embeddings multilingue serait une nouvelle expérience à qualifier ; aucun gain n'est présumé.

## Services et reproduction

Sur ce poste équipé :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.start_platform
```

Cette commande démarre application, API, frontend, SQLite, modèles opérationnels, index, agent par règles et monitoring, puis MLflow. Elle utilise les environnements et artefacts existants ; elle ne télécharge et n'entraîne rien. Elle refuse un port occupé et toute configuration de modèle génératif local. Si les deux services ci-dessous sont déjà actifs, utiliser ces services ou des ports distincts ; le lanceur ne les arrête pas.

| Service | URL |
|---|---|
| Application et API | http://127.0.0.1:8765/ |
| Santé application | http://127.0.0.1:8765/api/health |
| État de l'agent | http://127.0.0.1:8765/api/agent/status |
| MLflow | http://127.0.0.1:5000/ |
| Santé MLflow | http://127.0.0.1:5000/health |

Le paquet binaire académique H1 reste distinct des quatre modèles opérationnels et son jalon G2 demeure bloqué. L'inventaire le vérifie ; le lancement par défaut n'active pas cette vue optionnelle.

Exemple de contrôle indépendant sur des ports libres, avec une base dédiée :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.start_platform --check --port 8792 --mlflow-port 5002 --database data/processed/reprise_codex/nouvelle_verification.sqlite3
```

Les logs et le résultat de santé sont sous `data/processed/app/runtime/`. La santé ne prouve pas la qualité des modèles. Le connecteur Groq signale `CREDENTIALS_MISSING` sur ce poste. Aucun appel de génération distant, gratuit ou payant, n'a été effectué et aucun LLM génératif local n'a été utilisé.

La sauvegarde réelle `data/backups/maintenance-20261229-221011-478774.zip` a été créée et restaurée à blanc par `src.backup`. Elle reste privée et hors Git. Aucun compte existant n'a été remplacé. Les bases utilisées pour les recettes sont temporaires ou dédiées.

## Limites et tâches restantes

| Travail | Statut | Condition précise |
|---|---|---|
| Application, modèles opérationnels, parcours, monitoring | COMPLETED | Résultats logiciels dans les preuves ci-dessus ; qualification industrielle exclue |
| Évaluation RAG reproductible | COMPLETED | Correctif métrique et nouveau résultat publiés, qualité française insuffisante |
| RAG français amélioré et validation indépendante | IN PROGRESS | Candidat hybride+reranker implémenté, gain interne mesuré ; voir actualisation et rapport multilingue. Annotation humaine indépendante encore BLOCKED, lexical par défaut conservé |
| LLM distant réellement validé | BLOCKED | Clé privée dans l'environnement, modèle accessible, consentement, compte gratuit et quotas vérifiés ; ne jamais envoyer la clé dans Git ou le chat |
| Docker local | BLOCKED | Docker Desktop a été lancé, mais aucun moteur Linux accessible, y compris hors bac à sable ; pas de reconstruction locale sans moteur |
| Calibration, TWF, RNF et vision | BLOCKED | Protocole et accords des auteures avant entraînement ; vérité terrain/permissions nécessaires |
| Audit connecté des dépendances | COMPLETED | Cinq environnements installés interrogés via OSV sans erreur, aucune dépendance modifiée ; voir dependency_audit_osv.json |
| Correction de toutes les vulnérabilités | BLOCKED | Avis Pillow sans version corrigée publiée dans la source consultée ; environnement vision historique avec autres avis, hors application ; ne pas changer les verrous gelés sans protocole |
| Décisions et coûts industriels | BLOCKED | Règles et montants authentiques du propriétaire, validation experte ; les entrées de recette sont explicitement des fixtures logicielles |
| Licence et publication v1.0.0 | BLOCKED | Choix de licence et accords requis ; aucune fusion ni publication |
| Réécriture du frontend, entraînement non approuvé | NOT APPLICABLE | Préserver les composants déjà opérationnels et les modèles gelés |

AI4I 2020 est un **benchmark simulé par ses auteurs**. Ses fortes performances sur certains modes ne démontrent pas une généralisation industrielle. RNF n'est pas pris en charge et TWF demeure faible. Les scores de flotte ne sont pas des probabilités calibrées ; la survie représente un temps avant réparation enregistrée, pas une durée de vie physique. Les quatre candidats de calibration documentés ont été refusés, le Test officiel reste fermé. Les images, AI4I et SCANIA ne partagent aucun identifiant machine ; aucune liaison réelle n'a été inventée.

L'audit connecté [OSV](dependency_audit_osv.json) porte sur 29 distributions de l'application, 65 de l'agent, 93 de MLflow, 4 des documents et 39 de l'ancien environnement vision. Chaque environnement actif remonte le même avis Pillow 13.0.0 ; l'ancien environnement remonte des avis pour Pillow, torch et transformers. Les alias GHSA/PYSEC ne doivent pas être comptés comme vulnérabilités distinctes sans déduplication. L'[avis officiel Pillow](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) concerne ImageMath et ne répertorie pas de version corrigée au moment de la consultation. La recherche dans src/ et dashboard/ n'a trouvé aucun appel ImageMath ; cela ne constitue pas une preuve générale d'inexploitabilité. Aucun correctif des versions gelées n'a été improvisé. L'absence d'autre avis dans OSV ne prouve pas l'absence de vulnérabilité.

## Soutenance et livrables

Le README, le guide utilisateur, les architectures et UML, les model cards et le rapport scientifique existants restent les documents de référence. Les modifications de cette reprise sont identifiées par `git diff --name-only 67b363b..HEAD` et le fichier `modified_files.txt` de ce dossier. Les commits sont attribués à Codex ; aucun commit des auteures n'a été réécrit.

Présenter l'explicabilité et la gestion des preuves comme contribution centrale : les contributions du modèle expliquent son score, elles n'établissent pas une causalité physique ; une abstention ou une escalade humaine est une sortie utile. Le [complément académique et scénario vidéo](SOUTENANCE.md) fournit la narration fondée sur ces observations. La [présentation PowerPoint locale de douze diapositives](PRESENTATION.md) a été générée, réimportée et vérifiée visuellement ; son ouverture native dans PowerPoint reste à faire. Le mémoire institutionnel complet et l'enregistrement vidéo ne sont pas achevés par ces supports. La répétition sur le poste exact de soutenance et l'approbation scientifique restent nécessaires.
