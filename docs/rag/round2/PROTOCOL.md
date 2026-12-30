# Optimisation bilingue, deuxième expérience

Base3037a7c, même branche/PR104. Aucun audit général, entraînement, modèle prédictif ou Test protégé. Anciens index/configurations conservés, lexical par défaut.

## Avant toute nouvelle mesure

Les anciens jeux sont exposés et exclus du réglage. Leur utilisation se limite au diagnostic explicite des pertes10/12→5/12, à paramètres inchangés. Hypothèses : seuil par passage trop conservateur, fragments privés de contexte, classement et décision d'abstention confondus. Le diagnostic ne choisit aucun nouveau seuil.

Un agent isolé prépare un nouveau développement8 répondables+6 négatifs par langue et, séparément, un final10 répondables+6 négatifs par langue, scellé avant mesure. Pages/sujets distincts entre partitions autant que possible. Jugements de pages et de passages gradués1–3, citations justificatives. Annotations IA internes, non exhaustives, sans validation experte. Le final est inaccessible au développeur jusqu'au gel du code et des configurations. Une nouvelle annotation humaine reste nécessaire avant promotion.

## Comparaisons limitées

1. Références : lexical actuel, ancienne configuration rerank10 (français et anglais routé lexical), BM25, E5 et hybride sans reranking.
2. Candidat bilingue : sélection par pages/contextes, reranking de quelques blocs, porte au niveau de la requête puis récupération de passages complémentaires des pages admises ; aucune citation de texte non présent dans son propre passage.
3. Ablation : expansion lexicale corpus-locale par pseudo-relevance feedback, sans enrichir le dictionnaire sur des questions exposées. Pas de LLM génératif.
4. Runtime : quantification d'inférence8bits des couches Linear/Embedding, sans apprentissage et sans modifier les poids sur disque. Nouveau worker/index/config, ancien worker conservé. La compatibilité et la qualité doivent être mesurées ; ne pas supposer un gain. L'anglais est évalué réellement dans le nouveau candidat, et non seulement routé vers la baseline.

Limiter à deux variantes de sélection (sans/avec expansion), une seule exploration bornée des portes sur le nouveau développement. Toute configuration rejetée est conservée. Choisir avant final : d'abord pas de hausse des fausses acceptations par rapport à l'ancien candidat sur développement, citations exactes, puis rappel/pertinence bilingue et faux refus, puis latence/RAM. Pas de baisse de critères pour fabriquer un succès. Si aucun compromis fiable n'émerge, conserver l'ancien candidat. Aucune adaptation après final.

## Mesures et citations

Hit@1/3/5, Recall@1/3/5 sur toutes pages jugées, MRR passage, Precision@1/3/5 (cases vides pénalisées), nDCG@1/3/5 sur pages distinctes et grades déclarés, faux refus et fausses acceptations en effectifs et taux. Fidélité : extrait exact, titre/page/chunk conformes. Pertinence : jugement du passage et couverture de la citation justificative préannotée, distingués d'une évaluation sémantique humaine. Une citation exacte ou un score de modèle ne prouve pas un soutien sémantique complet. Jugements manquants signalés, non transformés en validation experte.

Mesurer médiane/p95 et premier appel, modèle froid versus appels suivants et cache éventuel explicitement séparés. RSS parent/worker et pic, pas uniquement un delta d'allocation ; préciser ordre et chargements. Réutiliser les calculs déterministes communs pour la qualité et publier séparément les temps réellement exécutés. Une exécution finale complète après gel, sans optimisation ultérieure. Vérifier API, formulaire navigateur et LangGraph sur base dédiée, sans changer les instances existantes ni les modèles prédictifs.

## Décision runtime avant mesure de qualité

Le contrôle fonctionnel INT8 sur ce Windows ne propose que le backend onednn. Le worker mesuré après deux modèles utilise environ1,99Go RSS et2,51Go au pic, davantage que le candidat FP32 historique. Cette piste est rejetée avant tout réglage de qualité ; aucun index quantifié n'est construit ni activé. Le prototype isolé est conservé pour traçabilité. La suite réutilise l'index FP32 précédent, sans reconstruire des vecteurs identiques ni modifier l'ancien worker.

La porte sera explorée de façon bornée sur le nouveau développement : valeur0, puis une seule valeur dérivée du maximum des scores des négatifs de développement+0,1 pour chaque variante contextuelle. Les calculs RPC identiques seront mémorisés uniquement pendant cette sélection de qualité ; ces temps de rejeu ne seront jamais annoncés comme latence de service. Le final compare les configurations figées en processus séparés, sans cache RPC, avec mémoire et latence réellement mesurées. Pas de nouvelle variante après lecture du final.
