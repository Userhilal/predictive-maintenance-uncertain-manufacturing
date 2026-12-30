# Reclassement multilingue des manuels industriels

Le premier essai a amélioré la couverture française en encodant séparément la question et les passages. Ce second essai fait évaluer chaque paire question–passage par un modèle de classement multilingue. Il utilise les mêmes quatre manuels et le même index de 592 passages. [Premier essai et provenance du corpus](multilingual_evaluation.md)

## Protocole

La recherche propose jusqu’à 12 pages du classement cosinus et jusqu’à 4 pages lexicales supplémentaires. Une page physique fournit un seul passage. Les identifiants absents du corpus gardent le filtre de la référence. Le cross-encoder MiniLM reclasse les extraits locaux et un seuil contrôle l’abstention. Les extraits présentés sont vérifiés dans la page du PDF original. [Modèle publié par Sentence Transformers](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1)

Le seuil est le premier dixième de logit strictement au-dessus du meilleur passage obtenu pour une question hors corpus du lot de développement. Cette règle vise à privilégier le refus lorsque les passages sont insuffisants. Le logit sert au classement et à l’abstention. Les mesures reposent sur des pages annotées avant leur recherche et comprennent Recall@5, MRR@5, nDCG@5, le taux de refus correct et l’exactitude des citations. [Lot de développement](../../configs/manufacturing_rag_rerank_development.json), [lot indépendant](../../configs/manufacturing_rag_rerank_holdout.json)

Le lot indépendant compare la référence lexicale, l’hybride précédemment testé avec son seuil cosinus de 0,75 et le reclassement avec le seuil fixé en développement. Les anciens jeux et leurs rapports restent les références de leurs campagnes respectives.
