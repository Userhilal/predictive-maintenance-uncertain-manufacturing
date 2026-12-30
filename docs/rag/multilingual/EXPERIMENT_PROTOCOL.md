# Expérience multilingue — configuration avant mesure

Référence logicielle : `05aaf4a`, branche et PR104 conservées. Corpus : quatre manuels publics approuvés du manifeste manufacturing uniquement. Aucun document privé, aucune partition Test prédictive, aucun modèle prédictif modifié.

## Hypothèse et comparaison

Le vocabulaire FR incomplet et la couverture lexicale exigée provoquent des faux refus avant classement. On compare : baseline BM25+TF-IDF existante ; E5 dense ; fusion RRF lexical+E5 ; même fusion suivie du reranker mMARCO. Aucun ajout de synonymes à partir d'anciennes évaluations. La traduction distante est exclue en l'absence de fournisseur gratuit configuré et autorisé. Le modèle MiniLM de paraphrases reste une alternative documentaire ; E5, spécialisé retrieval, et le reranker déjà présents sont les premiers candidats mesurés.

Encodeurs non génératifs uniquement, inférence CPU hors ligne dans l'environnement existant vision_env, safetensors et trust_remote_code=False. Aucun entraînement. Index nouveau, immuable, distinct des anciens, avec révisions exactes, empreintes, paramètres, ordre des passages et versions logicielles. Préfixes E5 query:/passage:, moyenne masquée et normalisation L2. Les segments de plus de512 tokens seront fenêtrés sans perdre le lien à la page et au passage original ; le score d'un passage est le maximum de ses fenêtres. Aucun texte de réponse n'est généré.

## Séparation des ensembles

1. Nouveaux exemples de développement explicitement déclarés, avec questions FR/EN, pages et hors corpus. Les réglages éventuels de la porte de refus utilisent ce développement uniquement.
2. Anciennes questions exposées : diagnostic des causes et non-régression après gel seulement ; aucun ajustement de vocabulaire, classement ou seuil sur leurs résultats.
3. Un agent séparé, sans accès aux questions de développement, anciennes questions ou moteurs, prépare et scelle un final INTERNE. Le développeur principal n'en lit ni questions ni pages avant gel. L'agent n'est pas un évaluateur humain indépendant. Le sceau et la configuration choisie sont committés avant son exécution unique.
4. Le véritable final externe nécessite Hind, Asmaa ou un expert, puis seconde annotation. Kit fourni ; statut BLOCKED tant qu'il n'est pas livré. Aucun score interne ne sera présenté comme validation externe.

## Choix et mesure

La fidélité textuelle et les refus restent des contraintes : aucun gain de rappel ne justifie une citation inventée. L'anglais peut conserver exactement le moteur actuel dans la variante de déploiement. Les noms/codes absents conservent le refus. Les scores d'embeddings et de reranking ne sont pas des probabilités.

Les candidats sont jugés à configuration fixe sur développement ; choisir d'abord absence de régression de refus/citation/anglais, puis gain français, puis latence et mémoire. Tout compromis non résolu empêche une promotion par défaut. Le mode courant reste lexical ; le candidat se sélectionne explicitement par configuration. Échec de chargement, empreinte ou timeout : retour à la baseline avec statut de dégradation, jamais résultat fabriqué.

Rapporter Hit@1/3/5, Recall@1/3/5 (pages pertinentes distinctes / toutes pages jugées), MRR passage, Precision@K (passages pertinents / K, cases non remplies comptent0), précision des passages retournés, fidélité exacte et pertinence des citations, faux refus, refus corrects hors corpus, latence médiane/p95 et mémoire RSS du parent+worker. Pertinence binaire des pages selon jugements non exhaustifs, pas utilité clinique/industrielle ni vérité sémantique garantie. Relevance graduée et pertinence des extraits exigent annotation humaine ; ne pas substituer la similarité à cette annotation.
