# Sélection sur développement avant ouverture du final

Le développement nouveau est committé à747d27c ; le final interne demeure scellé au SHA3f66ad92701fd4653e3cac5af675118fd1beb325bc7c14e68f38a3b4889ad580. Les anciennes questions exposées n'ont servi ni à ajouter des synonymes ni à choisir les paramètres.

## Mesures de développement

| Variante | Bonnes pages FR@5 /6 | Refus FR corrects /6 | Bonnes pages EN@5 /6 | Refus EN /6 | Médiane FR |
|---|---:|---:|---:|---:|---:|
| Baseline, expérience v1 |3|6|5|6|8,23ms|
| E5 dense, v1 |1|2|5|6|47,47ms|
| Fusion sans reranking, v1 |4|2|5|6|54,63ms|
| Fusion+rerank20, v1 |4|6|5|6|5001,90ms|
| Baseline, expérience v2 |3|6|5|6|6,23ms|
| Fusion corrigée+rerank20, v2 |5|6|5|6|4127,64ms|
| Fusion corrigée+rerank10, v2 |5|6|5|6|2441,95ms|

Sources : development_comparison_v1.json etv2.json. L'expérience v1 a révélé une erreur d'implémentation : la porte dense traitait un passage absent de la shortlist dense comme un score négatif, même s'il figurait dans BM25. v2 utilise le vrai cosinus de chaque candidat BM25, calculé dans le même produit matriciel complet. Un test de régression couvre ce cas. Les résultats v1 restent conservés, ne décrivent pas le code final corrigé et ne doivent pas servir à revendiquer une supériorité de cette dernière version sur le final.

La mesure RSS parent de v1 était indisponible mais sérialisée à0 ; elle est invalide. L'appel Windows64 bits et la représentation de valeur manquante sont corrigés dans v2. Les latences ne sont pas un benchmark de charge : premiers chargements, caches partagés, ordre fixe et petits effectifs sont publiés. v1 comportait deux répétitions, v2 une pour limiter le calcul après correction. Les mesures de développement portent sur une copie de travail de l'implémentation, le commit enregistré étant alors le commit de protocole ; le code et les configurations seront committés avant la mesure finale.

## Décision figée

Retenir pour essai **hybride BM25+E5, RRF60, reranker mMARCO sur10 candidats**, minimum cosinus0,75 et logit de reranking0. Ces valeurs sont des paramètres expérimentaux de retrieval, jamais des seuils des modèles prédictifs ni des probabilités calibrées. Le gain de rappel FR du développement reste associé à une latence bien supérieure au lexical. Dix candidats préservent ici les résultats de vingt avec une durée moindre ; aucune optimalité globale n'est revendiquée.

L'anglais conserve exactement les décisions du moteur actuel. Les noms/codes absents conservent le refus. Les modes dense et hybride sans reranker restent comparateurs ; leur régression de refus empêche de les choisir pour l'usage interactif. Aucun changement n'est fait au vocabulaire lexical. Traduction distante non testée, faute de fournisseur gratuit configuré et autorisé. MiniLM paraphrases est une autre option présente en cache, non mesurée : aucun résultat n'est supposé pour elle.

Le candidat reste une **option explicite**, la baseline est le défaut. Un final interne, même favorable, ne remplace pas l'annotation externe du kit indépendant. Aucun réglage après ouverture du final. Les configurations figées compareront baseline, E5, hybride et hybride+rerank10 sur les mêmes jugements et le même index versionné. Les citations restent des extraits des592 passages approuvés ; l'index comporte593 fenêtres, sans troncature silencieuse de la fenêtre longue.
