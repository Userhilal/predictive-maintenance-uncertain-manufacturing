# Gel Round 2 avant ouverture du nouveau final

Reprise interrompue àc95b79a, modifications conservées. Git présente quatre fichiers modifiés et deux nouveaux à ce point ; les autres travaux de Round2 sont déjà dans les commitsa4c61bc etc95b79a. Aucun audit, ancien diagnostic ou développement n'a été relancé.

Le développement nouveau, [development.json](development.json), a exécuté84 RPC et réutilisé180 réponses strictement identiques. Ces temps de rejeu ne sont pas des temps de service. Les seules variantes contextuelles comparées sont sans/avec expansion ; leur porte a ensuite été ajustée une seule fois depuis les négatifs de ce même développement. Le terme interne `_calibrated` désigne cet ajustement de porte et ne constitue aucune calibration de probabilité.

| Variante | Bonnes pages FR/8 | Bonnes pages EN/8 | Fausses acceptations FR/6 | EN/6 |
|---|---:|---:|---:|---:|
| Lexical par défaut |0|2|0|0|
| Ancien candidat |2|2|1|0|
| BM25 |6|7|4|4|
| E5 |4|7|4|4|
| Hybride |8|8|4|4|
| Contexte, porte0 |2|7|0|0|
| Contexte+expansion, porte0 |2|7|0|0|
| Contexte, porte ajustée sur développement |3|7|0|0|
| Contexte+expansion, porte ajustée — retenu |4|7|0|0|

La porte retenue est calculée, non inventée : maximum des scores des négatifs de développement+0,1, soit-1,356876277923584 pour la variante avec expansion. Aucun score d'ancien final n'intervient dans ce calcul. Les paramètres restants demeurent ceux prévus :20 candidats de fusion,6 pages, au plus2 passages par page, RRF60, marge de soutien2, cosinus minimum0,75 et cinq passages retournés au maximum. Traitement réel des deux langues, sans forcer l'anglais vers le lexical dans le challenger.

Le runtime retenu est FP32 et réutilise l'indexe5-small-v2. INT8 est rejeté avant les expériences de qualité en raison de son coût mémoire mesuré sur le seul backend disponible. Aucun nouvel index identique n'est reconstruit et les index/configurations précédents sont préservés.

La configuration est figée dans `configs/manufacturing_rag_round2_frozen.json`, avec les références lexical, ancien candidat, BM25, E5, hybride et le seul challenger choisi. Le final comporte dix répondables et six négatifs par langue ; son sceau est committé depuisa4c61bc. Les annotations IA ne sont ni expertes ni humaines indépendantes.

Décision après final, sans ajustement : le challenger ne sera considéré préférable en interne que si ses fausses acceptations n'augmentent dans aucune langue par rapport à l'ancien candidat, ses citations restent exactes et ses résultats de recherche ne régressent pas par langue. Sinon conserver l'ancien candidat recommandé, tout en documentant les progrès et régressions. Le lexical reste le défaut dans tous les cas, jusqu'à validation humaine indépendante. L'exécution finale est isolée par moteur, sans cache RPC, avec latence et RSS réels. Aucune variante de rattrapage ne sera réglée sur ce final.
