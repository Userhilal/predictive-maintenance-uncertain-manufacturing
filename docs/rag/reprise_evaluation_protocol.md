# Protocole de reprise de l'évaluation documentaire

## État préalable

Les questions historiques ont déjà été exposées pendant le développement. Elles restent des preuves historiques et des contrôles de non-régression ; elles ne servent pas à choisir de nouveaux synonymes, seuils ou paramètres. Aucune amélioration de performance n'est démontrée par ce protocole seul. Aucun modèle n'est entraîné ni remplacé.

## Constitution indépendante avant expérience

1. Un évaluateur francophone connaissant la maintenance rédige de nouvelles questions à partir des seuls quatre manuels autorisés, sans consulter les anciens jeux ni les réponses du moteur. Prévoir les deux langues, des formulations naturelles, les questions nécessitant plusieurs passages et les sujets absents.
2. Il note avant toute recherche les pages physiques pertinentes, le document, les passages justificatifs et le motif des questions hors corpus. Un second lecteur valide les jugements ; les désaccords restent tracés.
3. Séparer le développement et l'évaluation finale par thème ou document lorsque possible. Déclarer tailles, critères d'inclusion et critères d'acceptation avant exécution. Un jeu écrit par le développeur seul est exploratoire et ne justifie aucune revendication d'indépendance externe.
4. Enregistrer le JSON et son SHA-256 avant le premier essai, avec les versions du code, du manifeste, de l'index et du protocole. Le fichier comporte `sets`, puis pour chaque ensemble `use`, `answerable` et `unsupported`. Chaque question a `id`, `question` et, si répondable, `pages` associant les noms de PDF à leurs pages physiques.

## Mesure et comparaisons

Exécuter la référence et les candidats sur les mêmes jugements préétablis. L'ordre des candidats, les paramètres et les limites de ressources sont déclarés avant mesure. Aucun ajustement après lecture du jeu final ; toute modification ultérieure exige un nouvel ensemble non exposé.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_manufacturing_rag --questions CHEMIN_JUGEMENTS.json --index data/processed/rag/manufacturing/index --output data/processed/reprise_codex/rag-reference-v2.json
```

Le rapport v2 refuse d'écraser une preuve. Sans `--output`, il crée un nouveau fichier v2 horodaté à côté du rapport historique et conserve donc les anciennes commandes. Il enregistre l'empreinte des questions et du fichier de passages. `--french` sélectionne uniquement l'ancien jeu français ; il ne le rend pas indépendant.

Le moteur retourne au plus cinq passages. Hit@K et MRR utilisent leur rang. Recall@5 est le nombre de pages pertinentes distinctes retrouvées dans ces passages divisé par **toutes** les pages jugées pertinentes. Le dénominateur historique `min(5, nombre de pages pertinentes)` était un rappel plafonné ; ne pas comparer silencieusement ce chiffre aux rapports v2. nDCG conserve l'idéal tronqué à cinq. Les doublons de page ne comptent qu'une fois pour recall et nDCG.

Les citations sont vérifiées séparément : extrait non vide, identifiant de passage connu, titre et page exacts, texte présent sur la page citée. La fidélité d'une citation ne prouve pas sa pertinence. Rapportez également les refus corrects et les faux refus. La pertinence sémantique et l'utilité de la réponse nécessitent une annotation humaine indépendante ; les jugements binaires de pages ne les remplacent pas.

## Règle de décision

Une amélioration ne peut être revendiquée qu'avec résultats observés, conservation de la fidélité des citations et du refus hors corpus, et limites d'échantillonnage explicites. Une régression ou l'absence de données est publiée telle quelle. Aucun statut scientifique des modèles de maintenance n'est changé par cette évaluation documentaire.

## Expérience multilingue réalisée

Le [protocole ciblé](multilingual/EXPERIMENT_PROTOCOL.md), la [sélection sur développement](multilingual/SELECTION.md) et les [résultats](multilingual/RESULTS.md) tracent la mission suivante. Sceau final interne committé avant gel, auteur agent isolé sans accès au développement ; ce procédé ne remplace pas un évaluateur humain indépendant. Source et configuration committées avant la mesure finale, puis inchangées. Les anciens jeux exposés servent uniquement au diagnostic initial et à la non-régression après gel.

Le nouveau comparateur mesure K=1,3,5, MRR, précision des passages par jugement binaire de page, refus, fidélité textuelle, latence et RSS Windows. Les cases de Precision@K non remplies comptent0. Les citations peuvent être exactes sans être pertinentes ; pertinence des fragments et annotations graduées restent à faire avec le [kit humain indépendant](independent_annotation_kit.md). Une seule exécution finale complète ; son jeu est désormais exposé et retiré de toute future optimisation. Aucun seuil n'a été ajusté sur ce final.
