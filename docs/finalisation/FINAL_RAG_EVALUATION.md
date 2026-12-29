# Évaluation de la recherche documentaire

Une nouvelle expérience compare la référence lexicale, un encodeur multilingue local et leur fusion sur 25 questions françaises inédites. Elle vérifie aussi les extraits dans les PDF originaux. [Rapport et reproduction](../rag/multilingual_evaluation.md)

Quatre manuels publics en anglais, 592 passages. Recherche locale par mots (BM25 et TF-IDF fusionnés), sans modèle de langage. Chaque réponse est un extrait avec sa page.

## Anglais

| Jeu | Bonne page en premier | MRR | Rappel à 5 | nDCG | Refus corrects |
|---|---:|---:|---:|---:|---:|
| Développement, 25 + 10 questions, avant | 88 % | 0,92 | 0,821 | 0,820 | 9 sur 10 |
| Développement, après | 88 % | 0,92 | 0,808 | 0,813 | 9 sur 10 |
| Nouveau jeu, 12 + 10 questions | 83 % | 0,917 | 0,907 | 0,865 | 10 sur 10 |

Le changement a coûté environ un point de rappel sur le jeu de développement. Tous les extraits contrôlés sont bien sur la page citée.

## Français

Chaque jeu a été enregistré dans Git avant sa mesure. Les quatre premiers ont ensuite servi à corriger le vocabulaire : leurs chiffres « après » sont donc flatteurs.

| Jeu | Bonne page en premier, avant | Après | Dans les cinq premières, avant | Après |
|---|---:|---:|---:|---:|
| Développement | 10 sur 10 | 8 sur 10 | 10 sur 10 | 10 sur 10 |
| Deuxième | 9 sur 12 | 10 sur 12 | 10 sur 12 | 12 sur 12 |
| Troisième | 1 sur 13 | 11 sur 13 | 1 sur 13 | 13 sur 13 |
| Quatrième | 2 sur 10 | 7 sur 10 | 2 sur 10 | 9 sur 10 |
| **Dernier, jamais vu** | **2 sur 10** | **2 sur 10** | **2 sur 10** | **2 sur 10** |

**Le chiffre honnête est 2 sur 10, sans progrès.** Un vocabulaire écrit à la main ne se généralise pas. L'équipe a arrêté les réglages sur ces jeux pour ne pas embellir la mesure.

Ce qui s'est amélioré : la page nomme les mots inconnus, propose l'anglais et ne devine pas. Les 6 questions hors sujet du dernier jeu sont refusées.

## Suite possible

| Solution | Coût | Accord nécessaire |
|---|---|---|
| Modèle d'embeddings multilingue local | Un téléchargement et un nouvel environnement | Asmaa et Hind |
| Traduction de la question avec une clé Groq gratuite | Aucun, dans la limite du quota | Hind, et envoi de la question à l'extérieur |

## Limites

Les questions ont été écrites par l'équipe, pas par des experts. Les jeux sont petits. Preuves : [anglais](../modeling/manufacturing_rag_evaluation.json), [français](../modeling/manufacturing_rag_evaluation_fr.json).
