# Résultats RAG Round 2 — final interne

## Gel et méthode

Code et configuration gelés au commit `0fae382bccbd0ad9d1ebb06d9624f329fc2c5fbc` avant ouverture du final. SHA-256 configuration : `3a93418626ba3e1d1f66a60f7f46fe74f1e0ecb43d44192eb7730b8d2b89366b`. SHA-256 questions : `50f829f008bb888e85d70e0f07ce946117d7535ea55a64400bfcde9ec5c086c8`. Une seule exécution finale, processus séparés par moteur, sans cache RPC. Aucun paramètre changé ensuite. Les questions sont désormais exposées : interdit de les réutiliser pour réglage. Voir [protocole](PROTOCOL.md), [sélection antérieure au final](SELECTION.md) et [mesures détaillées](final.json).

Annotations IA internes, incomplètes, sans validation humaine indépendante. Dix questions répondables et six hors corpus par langue ; les versions FR/EN sont appariées, pas 32 observations indépendantes. Ces petits effectifs ne prouvent pas une généralisation industrielle.

## Comparaison sur le même final

Hit et rappel portent sur les pages jugées pertinentes ; P@5 pénalise les cases vides. nDCG utilise les grades déclarés et les pages distinctes. Faux refus = abstention sur une question répondable ; une réponse sans page pertinente est un échec de recherche distinct.

| Moteur | Langue | Hit@5 | Recall@5 | MRR@5 | P@5 | nDCG@5 | Faux refus /10 | Fausses acceptations /6 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| lexical | FR | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 10 | 0 |
| lexical | EN | 0.500 | 0.350 | 0.500 | 0.140 | 0.386 | 5 | 0 |
| legacy | FR | 0.700 | 0.600 | 0.700 | 0.180 | 0.623 | 2 | 1 |
| legacy | EN | 0.500 | 0.350 | 0.500 | 0.140 | 0.386 | 5 | 0 |
| bm25 | FR | 0.600 | 0.550 | 0.470 | 0.200 | 0.482 | 0 | 3 |
| bm25 | EN | 1.000 | 0.917 | 1.000 | 0.440 | 0.932 | 0 | 3 |
| dense | FR | 0.800 | 0.667 | 0.670 | 0.220 | 0.638 | 0 | 3 |
| dense | EN | 1.000 | 0.892 | 0.950 | 0.540 | 0.884 | 0 | 3 |
| hybrid | FR | 1.000 | 0.858 | 0.733 | 0.340 | 0.738 | 0 | 3 |
| hybrid | EN | 1.000 | 0.942 | 1.000 | 0.500 | 0.952 | 0 | 3 |
| selected_context_prf_fitted_gate | FR | 0.900 | 0.742 | 0.833 | 0.420 | 0.732 | 1 | 1 |
| selected_context_prf_fitted_gate | EN | 1.000 | 0.817 | 1.000 | 0.480 | 0.863 | 0 | 0 |

## Citations et coût mesuré

La fidélité signifie un extrait textuellement exact du fragment cité, pas une preuve de soutien sémantique. Pages pertinentes et présence des citations justificatives préannotées sont des indicateurs IA incomplets. Aucun jugement sémantique expert des extraits n’a été réalisé. Le JSON conserve les fragments, grades disponibles et éléments non jugés pour cette revue.

| Moteur | Langue | Extraits exacts | Pages jugées pertinentes | Citation justificative visible | Fragments non jugés | Médiane ms | p95 ms | Premier appel ms | RSS parent+worker Mio | Pic worker Mio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lexical | FR | 0/0 | 0 | 0 | 0 | 20 | 46 | 48 | 47.7 | 0.0 |
| lexical | EN | 7/7 | 7 | 1 | 0 | 21 | 47 | 38 | 49.2 | 0.0 |
| legacy | FR | 13/13 | 9 | 2 | 4 | 3071 | 6138 | 8803 | 1160.8 | 1126.6 |
| legacy | EN | 7/7 | 7 | 1 | 0 | 19 | 30 | 25 | 1137.0 | 1126.6 |
| bm25 | FR | 65/65 | 10 | 1 | 56 | 27 | 32 | 27 | 47.4 | 0.0 |
| bm25 | EN | 65/65 | 22 | 2 | 48 | 42 | 54 | 47 | 48.9 | 0.0 |
| dense | FR | 65/65 | 11 | 2 | 57 | 130 | 1171 | 4200 | 703.8 | 653.3 |
| dense | EN | 65/65 | 27 | 3 | 46 | 118 | 169 | 123 | 706.7 | 654.6 |
| hybrid | FR | 65/65 | 17 | 2 | 50 | 82 | 890 | 3247 | 703.4 | 653.2 |
| hybrid | EN | 65/65 | 25 | 2 | 46 | 92 | 117 | 100 | 706.6 | 654.8 |
| selected_context_prf_fitted_gate | FR | 36/36 | 21 | 2 | 22 | 3006 | 5985 | 7395 | 1143.4 | 1105.2 |
| selected_context_prf_fitted_gate | EN | 24/24 | 24 | 3 | 7 | 1992 | 2606 | 2398 | 1146.1 | 1112.7 |

Le français précède l’anglais dans chaque processus : le premier appel FR inclut le chargement, celui EN utilise les modèles déjà chargés. Une répétition par question ; services et tests concurrents sur le poste, sans benchmark randomisé ni estimation stable de débit. RSS échantillonnée, pas mémoire exclusivement attribuable ; pic worker distinct de la somme RSS. Les temps du développement avec rejeu RPC ne servent pas de latence de service.

## Décision et limites

Le candidat sélectionné avant final passe les critères internes préannoncés : Hit@5 FR 7/10→9/10, EN 5/10→10/10, fausses acceptations inchangées (FR 1/6, EN 0/6), extraits exacts conservés. Il devient le candidat expérimental recommandé pour validation humaine, sans promotion du moteur par défaut. Les résultats BM25/E5/hybride montrent le compromis rappel–abstention ; aucun autre moteur n’est sélectionné depuis le final.

La pertinence des pages ne garantit pas que l’extrait tronqué répond entièrement à la question. Le gain interne ne vaut ni annotation experte, ni intervalle de confiance robuste, ni démonstration de baisse universelle de RAM/latence. Le faux accepté FR subsiste. Un nouveau final annoté indépendamment par Hind, Asmaa ou un expert reste indispensable avant activation par défaut. Utiliser le kit `docs/rag/independent_annotation_kit.md` ; ne pas réannoter ce final pour ajuster la porte.

Le moteur lexical reste actif par défaut. Activation explicite : `MANUFACTURING_RAG_CONFIG=configs/manufacturing_rag_round2_frozen.json`. FP32 et index e5-small-v2 conservés ; INT8 rejeté pour mémoire excessive, aucun index identique reconstruit. Ni appels payants, ni LLM génératif local, ni entraînement, ni modification des modèles prédictifs gelés, ni accès aux Test protégés.

## Validation logicielle et métier ciblée

- COMPLETED : 311 tests RAG/intégration en 166,14 s ; 80 tests agent en 69,55 s, aucun échec ni saut. Logs joints. Suites historiques non concernées non relancées.
- COMPLETED : vrai navigateur Edge sur instance dédiée http://127.0.0.1:8767/ : deux passages, refus sans passages, deux sources LangGraph, avertissement expérimental visible, aucune erreur runtime. Question publique du nouveau développement, pas mesure indépendante de pertinence.
- COMPLETED : ancien lexical et instances existantes préservés ; historique des configurations/index conservé.
- BLOCKED : annotation humaine indépendante et revue sémantique experte des citations.
- NOT APPLICABLE : nouvel entraînement, Test protégés et reconstruction d’index FP32 identique.

Les captures complètes et la base de validation restent locales sous `data/processed/rag/round2/ui_smoke/` et `app_validation.sqlite3`. La preuve JSON est publiée, sans base privée.
