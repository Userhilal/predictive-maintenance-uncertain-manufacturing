> Mise à jour 2026-12-30 : Round2 terminé, voir `docs/rag/round2/RESULTS.md`. Nouveau final interne : FR9/10, EN10/10 contre7/10 et5/10 ancien candidat ; FA identiques1/6 et0/6. Lexical par défaut, validation humaine encore requise. 311 tests RAG/intégration et80 agent réussis ; dashboard/LangGraph réels sur8767. Résultats ci-dessous historiques.

# RAG multilingue : résultat de la mission ciblée

Branche `codex/finalisation-pfa`, PR104. Reprise depuis05aaf4a, sans nouvel audit général. **Gain français mesuré, candidat expérimental disponible ; validation humaine indépendante toujours requise.** Aucun moteur historique n'est supprimé ou remplacé par défaut.

## Causes identifiées

La baseline traduit une liste fermée de concepts français vers l'anglais. Les mots absents restent en français ; ils sont aussi ajoutés une seconde fois au calcul du nombre de concepts exigés. Une question naturelle peut donc demander une couverture impossible à atteindre dans un passage anglais. Le diagnostic des anciennes questions exposées est dans [baseline_failure_diagnosis.json](baseline_failure_diagnosis.json). Aucun synonyme n'a été ajouté pour ces questions.

L'expansion lexicale est insensible à une partie des paraphrases, flexions et relations entre mots. Le mécanisme de refus protège contre les demandes étrangères au corpus, mais refuse aussi des questions documentées. Le simple remplacement de cette porte par une similarité dense remonte davantage de pages et davantage de fausses acceptations. La fidélité textuelle seule ne corrige pas ce problème : un extrait exact peut être hors sujet.

## Solution et périmètre

Le candidat combine BM25, l'encodeur **multilingual-e5-small**, RRF60 et le reranker multilingue **mMARCO MiniLMv2** sur dix candidats. Ces deux modèles sont des encodeurs/classifieurs non génératifs, utilisés hors ligne dans l'environnement déjà installé `vision_env`. Aucune génération locale, Ollama, API payante, réinstallation, entraînement ou modification des modèles prédictifs n'a eu lieu.

Les révisions exactes et les empreintes sont dans [model_provenance.json](model_provenance.json). Les poids safetensors, tokenizer.json et SentencePiece en cache correspondent aux métadonnées LFS des révisions officielles. Le worker utilise `local_files_only=True`, `trust_remote_code=False`, safetensors et deux threads CPU ; il n'ouvre ni image ni checkpoint pickle. L'environnement historique comporte des avis de vulnérabilité déjà documentés : cette utilisation limitée à des poids/tokenizers épinglés ne vaut pas correction générale de cet environnement.

Les recommandations revues et leurs contrôles de citations restent dans le service existant. Les requêtes anglaises et les codes/noms absents gardent le chemin lexical. Les documents importés privés et la collection de flotte ne sont pas ajoutés à ce nouvel index. Une indisponibilité ou une empreinte incorrecte produit un retour lexical explicitement signalé dans le dashboard et les doutes de l'agent. Aucun score de pertinence n'est présenté comme une probabilité.

L'index nouveau `data/processed/rag/manufacturing/e5-small-v2` contient592 passages,593 fenêtres et des vecteurs de dimension384. Sa taille totale est958619 octets (environ0,91Mio). Les fenêtres longues se chevauchent de64 tokens et gardent leur identifiant de passage/page. Le manifeste et les vecteurs sont vérifiés avant chargement ; un changement de code d'encodage invalide l'index. Les anciens index et l'index de travail v1 sont conservés. Voir [manifeste publié sans vecteurs](index_manifest_v2.json).

## Comparaison et choix avant le final

Le protocole et le sceau du final ont été committés à747d27c. Le développement nouveau comporte six questions répondables et six hors corpus par langue. La configuration et le code ont été figés àb3d6419 avant l'ouverture du final interne. Les [résultats de développement et la décision](SELECTION.md) expliquent le choix : reranking10 et20 obtiennent5/6 en français et6/6 refus corrects, contre3/6 pour la baseline ; dix candidats réduisent la médiane mesurée de4,13s à2,44s.

Les embeddings seuls et l'hybride sans reranker acceptaient trop de questions absentes. Ils sont conservés comme comparateurs et non recommandés pour l'usage interactif. MiniLM paraphrases n'a pas été mesuré : aucun gain n'est supposé pour lui. La traduction distante n'est pas expérimentée faute de fournisseur gratuit configuré, autorisé et vérifié. Les fiches officielles [E5](https://huggingface.co/intfloat/multilingual-e5-small) et [mMARCO](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) documentent les méthodes d'encodage ; elles ne constituent pas une évaluation sur nos manuels.

## Final interne, configuration inchangée

Un agent séparé a rédigé douze questions répondables et six hors corpus par langue depuis les seuls passages approuvés, sans lire les questions de développement, anciennes questions, moteurs ou scores. Le principal n'a pas lu ces jugements avant gel. Le SHA scellé est `3f66ad92701fd4653e3cac5af675118fd1beb325bc7c14e68f38a3b4889ad580`. **Cet agent n'est pas un annotateur humain indépendant.** Les paires FR/EN sont dépendantes et les pages pertinentes ne sont pas exhaustives. Le final est maintenant exposé et ne doit plus servir au réglage.

Le premier lancement a été refusé par le garde de gel : les fins de ligne CRLF du fichier de travail différaient du blob LF. Seules les fins de ligne de la configuration et du sceau ont été remises exactement aux octets committés, avant lecture des questions. Aucun paramètre n'a changé. Une seule comparaison finale complète a ensuite été exécutée. Le rapport conserve son commit et les empreintes exactes : [preuve finale](sealed_internal_final_comparison.json), [synthèse calculée](summary.json).

Toutes les variantes ci-dessous conservent le chemin anglais lexical. Leur colonne EN mesure cette politique de conservation, pas la capacité propre d'E5 à classer de l'anglais.

| Moteur FR | Hit@5 FR /12 | Recall@5 FR | MRR@5 FR | Precision@5 FR | Refus corrects FR /6 | Médiane FR | p95 FR | RSS parent+worker |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lexical |1|0,0833|0,0833|0,0167|6|7,20ms|9,91ms|50,05Mio|
| E5 dense |9|0,6667|0,4708|0,1833|2|47,62ms|441,02ms|704,11Mio|
| BM25+E5+RRF |10|0,7500|0,6875|0,2667|2|48,99ms|62,20ms|704,70Mio|
| BM25+E5+RRF+rerank10, retenu |5|0,3333|0,3750|0,0833|6|2669,39ms|4579,00ms|1145,32Mio|

Hit@5 compte les questions ayant au moins une page pertinente ; Recall@5 compte toutes les pages jugées et peut donc être inférieur. Precision@K divise les passages pertinents par K, même si moins de K sont retournés. Les duplications de page comptent une seule fois dans Recall et autant de passages pertinents dans Precision. K=1,3,5 sont tous conservés dans le JSON. La pertinence présentée ici est un jugement binaire de **page**, pas une annotation humaine de l'utilité du fragment.

| Contrôle baseline → candidat retenu | Mesure sur ce même final |
|---|---|
| Français : bonnes pages |1/12 →5/12 ; gain observé, rappel encore insuffisant |
| Faux refus français |10/12 →5/12 ; deux autres réponses ne retrouvent pas de page jugée pertinente |
| Anglais : bonnes pages |2/12 →2/12 ; statuts et identifiants de passages exactement conservés |
| Refus hors corpus FR+EN |12/12 →12/12 |
| Fidélité exacte FR |2/2 →10/10 extraits retrouvés au bon titre et à la bonne page |
| Fidélité exacte EN |5/5 →5/5 ; total candidat15/15 |
| Pages jugées pertinentes parmi les extraits FR retournés |1/2 →5/10 ; annotation de pages non exhaustive |
| Pages jugées pertinentes parmi les extraits EN retournés |3/5 →3/5 |
| Pertinence sémantique des fragments et des citations |NOT_HUMAN_ANNOTATED, jugement externe encore requis |

Le rappel plus élevé des variantes sans reranker ne compense pas leur régression de refus. Le candidat retenu fait un compromis conservateur, avec une latence nettement plus élevée. Il ne répond pas correctement à toutes les questions et n'est pas promu par défaut. Le résultat anglais2/12 révèle une limite supplémentaire de la baseline sur ce jeu naturel plus difficile ; il n'est pas comparable au6/6 de l'ancien petit exploratoire.

Les18 requêtes par langue incluent les six questions hors corpus. Les mesures de latence comprennent les premiers chargements, suivent un ordre fixe et une seule répétition finale ; elles ne décrivent pas un débit concurrent ni un intervalle de confiance. Le RSS parent est mesuré avec l'API Windows64bits, le RSS/maximum worker avec psutil. La baseline ne nécessite pas de worker. Les candidats partagent le même worker pendant l'expérience, qui garde les modèles déjà chargés ; le RSS n'est pas une mesure isolée ou un delta d'allocation. La variante retenue utilise environ1,12Gio parent+worker et un maximum worker observé d'environ1,10Gio. Le startup du worker est enregistré séparément. La mesure parent nulle de l'expérience de développement v1 était indisponible et invalide ; ne pas la réutiliser comme consommation réelle.

## Ancien exploratoire : non-régression après gel uniquement

Le [contrôle exposé](regression_exposed_after_freeze.json), effectué après gel sans adaptation ultérieure, reproduit baselineFR1/6 etEN6/6. Le candidat obtientFR4/6 etEN6/6, conserve8/8 refus hors corpus et les citations exactes. Ce contrôle ne devient pas un final indépendant : les questions étaient déjà exposées. Aucun vocabulaire, seuil ou classement n'a été modifié après ce contrôle ou le final interne.

## Vérification applicative réelle

- [304 tests RAG et intégration réussis](tests_rag_integration.txt), sans échec ni saut.
- [80 tests agent réussis](tests_agent.txt), dont deux nouveaux contrôles de propagation de la dégradation et du caractère non calibré des scores de retrieval.
- [API réelle](dashboard_agent_live.json) sur8766 : moteur `hybrid_rerank`, recherche documentaire EVIDENCE_ONLY, agent LangGraph ANSWERED avec appel réel `retrieve_manufacturing_documents` ; aucune simulation de service.
- [Navigateur Edge réel](browser_live.json) : trois passages visibles dans le formulaire documentaire, refus sans passages, trois sources dans l'agent et avertissement expérimental visible, aucune erreur JavaScript. Captures publiques locales dans `data/processed/rag/multilingual-evaluation/ui_smoke/`.

La base est dédiée, aucun compte ou diagnostic utilisateur n'est modifié. Les instances8765 et MLflow5000 restent intactes ;8766 est une instance d'essai explicite du candidat. Les suites prédictives, Docker et MLflow sans lien avec cette modification n'ont pas été rejouées localement. La CI de la PR constitue un contrôle logiciel public séparé et ne valide pas la qualité du retrieval sans les artefacts.

Les cinq workflows publics déclenchés sur le commit de code644be8b ont réussi : intégration, RAG, agent/MLOps/conteneur, AI4I public et SCANIA public. [Instantané vérifiable](ci_source_validation.json). Les exécutions associées au commit documentaire suivant restent visibles dans la PR ; aucun workflow qui audite les Test officiels n'a été déclenché.

## Activation et reproduction

Sur ce poste, les environnements et poids nécessaires existent déjà. Aucun paquet n'a été réinstallé. Pour activer l'option dans un nouveau lancement :

```powershell
$env:MANUFACTURING_RAG_CONFIG = 'configs/manufacturing_rag_multilingual_frozen.json'
.\scripts\start_dashboard.ps1 -Agent -Port 8766
```

Le chemin peut aussi figurer dans un fichier local `.env` lu par `-EnvFile`. Une valeur vide conserve la baseline. Un processus déjà démarré ne change pas de moteur : redémarrer son instance après configuration. Le nouveau lanceur unique `scripts.start_platform` hérite aussi de cette variable. Ne pas arrêter l'instance existante pour reproduire une recette : choisir un port libre et une base dédiée.

Pour reconstruire les vecteurs depuis le corpus approuvé, choisir obligatoirement un dossier nouveau :

```powershell
.\.venv\Scripts\python.exe -m scripts.build_multilingual_index --output data/processed/rag/manufacturing/e5-small-nouvelle-version
```

Le constructeur refuse l'écrasement. Le délai batch600s est distinct du délai interactif120s. Une nouvelle construction peut produire une autre empreinte de manifeste (date), même si les vecteurs sont identiques ; enregistrer le nouveau manifeste dans une nouvelle configuration expérimentale, jamais réécrire la configuration finale ou remplacer silencieusement son empreinte. Sur un autre poste, restaurer les mêmes poids/tokenizers des révisions publiées et vérifier leurs empreintes ; conserver le verrou `vision_env/uv.lock`. Les sources autorisées et les permissions doivent être disponibles avant l'indexation. Aucun transfert de document privé à un fournisseur n'est requis.

Pour relire les résultats, utiliser les rapports existants. Ne pas refaire le final exposé pour choisir de nouveaux réglages. Toute nouvelle expérience réclame un développement séparé et un nouveau final non exposé. Le [kit d'annotation indépendant](../independent_annotation_kit.md) est prêt pour Hind, Asmaa ou un expert : annotation des pages, des fragments et des citations par deux lecteurs, désaccords tracés et arbitrage avant révélation des systèmes.

## Verdict

Implémentation, index versionné, comparaisons internes et intégration réelle : **COMPLETED**. Amélioration observée du français avec conservation des refus mesurés, des réponses anglaises de la baseline et des citations exactes. Généralisation, pertinence experte et adoption par défaut : **BLOCKED** par l'absence de validation humaine indépendante et par le niveau de rappel encore limité. Aucun résultat industriel, calibrage de probabilité ou indépendance externe n'est revendiqué.
