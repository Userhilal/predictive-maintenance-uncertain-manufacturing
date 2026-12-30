# Recherche multilingue dans les manuels de maintenance

La recherche utilise les quatre PDF industriels autorisés et leurs 592 passages. Chaque passage est rattaché au PDF par son empreinte, sa page physique et ses métadonnées du manifeste. Les 233 pages physiques incluent deux pages sans couche texte dans le rapport de perçage. Les PDF et les index locaux restent hors de Git. [Provenance des manuels](manufacturing_sources.md)

L’expérience compare trois méthodes sur les mêmes questions françaises. La référence applique BM25 et TF-IDF à partir du vocabulaire existant. Le candidat dense encode la question et les passages en vecteurs normalisés de 384 dimensions. Le candidat hybride combine, par fusion des rangs, les pages qui passent le filtre dense avec les pages de la référence. Les candidats refusent un nom ou un code absent du corpus, puis un score cosinus sous le seuil. Le score sert à classer les extraits et à déclencher l’abstention. Les trois méthodes renvoient des citations extractives.

Le candidat utilise l’encodeur IBM Granite 107M, révision `d6cffd338414d6a1c1f5decfad5fec62eebc90d5`. Il fonctionne sur CPU avec les fichiers locaux vérifiés, sans entraînement ni transfert de questions ou de documents. La révision et les SHA-256 des fichiers sont épinglés dans le code. [Fiche du modèle IBM](https://huggingface.co/ibm-granite/granite-embedding-107m-multilingual)

## Protocole

1. Figer les pages physiques attendues du lot de développement et calculer le premier seuil de la grille 0,30 à 0,90 par pas de 0,05 qui laisse passer au plus une des neuf questions sans réponse dans le corpus. Les anciens jeux français restent hors de ce réglage.
2. Figer les annotations d’un autre ensemble de questions en lisant les PDF. Utiliser le seuil de développement pour mesurer la première page pertinente, le rang réciproque moyen à cinq et Recall@5. Recall@5 divise le nombre de pages pertinentes uniques retrouvées par le nombre total de pages pertinentes annotées.
3. Compter les refus hors corpus et vérifier chaque extrait dans le texte de la page physique du PDF original. Évaluer l’hybride comme candidat à une intégration si le rang progresse, si les refus sont au moins aussi fréquents que pour la référence et si les citations restent exactes.

La pertinence est annotée au niveau de la page par un membre de l’équipe à partir des sources. Le faible nombre de questions limite la précision de la comparaison. La validation de la page et de l’extrait établit la provenance. L’opérateur doit encore apprécier si l’extrait répond entièrement à la question.

## Résultats sur des questions nouvelles

Le développement a fixé le seuil cosinus à 0,75 avec 9 questions répondables et 9 hors corpus. La recherche lexicale a refusé les 18 questions. Les deux candidats ont retrouvé une bonne première page pour 1 question sur 9 et refusé 8 des 9 demandes hors corpus. Ils ont renvoyé une page générale à une demande de réglage propre à un équipement sans référence. [Détail du développement](../modeling/manufacturing_rag_multilingual_development.json)

Le jeu indépendant comporte 13 questions répondables et 12 hors corpus. Les trois méthodes ont été mesurées sur les mêmes questions.

| Méthode | Bonne première page | Au moins une bonne page parmi les cinq | Recall@5 | MRR@5 | Refus corrects | Extraits vérifiés dans le PDF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lexicale | 0/13 | 0/13 | 0,0000 | 0,0000 | 12/12 | Aucun extrait |
| Dense | 2/13 | 3/13 | 0,1923 | 0,1923 | 12/12 | 5/5 |
| Hybride | 2/13 | 3/13 | 0,1923 | 0,1923 | 12/12 | 5/5 |

Les candidats retrouvent les pages attendues sur la volute et le dosage d’eau dans l’huile. Pour la question sur le ballast, la bonne page arrive deuxième. La question sur la tour de refroidissement mène à un passage sur un autre équipement. Les 25 citations des recommandations métier sont présentes sur leurs pages physiques. [Détail du jeu indépendant](../modeling/manufacturing_rag_multilingual_evaluation.json)

L’encodeur reste une expérience locale. Sa couverture est de 3 questions répondables sur 13 et il accepte une demande hors corpus en développement. L’application conserve donc la recherche lexicale et ses demandes de reformulation. Sur les jeux historiques rejoués, elle retrouve 2 bonnes premières pages sur 10 en français et 10 sur 12 en anglais. Les 48 extraits du jeu anglais sont repérés dans les PDF et les 10 questions hors corpus sont refusées.

Une instance HTTP temporaire, avec les quatre PDF locaux, a renvoyé des sources pour une recherche française et une anglaise, puis aucun extrait pour une question de cuisine. Les huit références retournées correspondent aux empreintes de leurs PDF. La suite ciblée a réussi 66 tests, dont le contrôle d’un PDF scanné avec la reconnaissance de texte Windows.

## Reproduction

Le calcul a été exécuté sous Python 3.11 sur CPU, avec PyTorch 2.15.0, Transformers 5.23.0, NumPy 2.4.6 et PyMuPDF 1.28.2. Le fichier de poids de 214 Mo provient d’un cache existant. Le script vérifie la révision et les fichiers de ce cache. `RAG_MULTILINGUAL_MODEL_DIR` permet d’indiquer le dossier de la même révision si son emplacement diffère.

Depuis la racine, utilisez le Python de l’environnement isolé qui dispose de ces dépendances et indiquez deux chemins de rapport libres.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $pythonRag -m scripts.evaluate_manufacturing_multilingual_rag --set development --output development.json
& $pythonRag -m scripts.evaluate_manufacturing_multilingual_rag --set holdout --threshold 0.75 --output holdout.json
```

Le premier calcul a pris 87 secondes. Le second, avec le cache d’environ 0,9 Mo, en a pris 38. Les deux utilisent deux threads PyTorch. Les résultats stockent les empreintes du jeu, de l’index et des poids. L’application courante fonctionne avec son environnement habituel.
