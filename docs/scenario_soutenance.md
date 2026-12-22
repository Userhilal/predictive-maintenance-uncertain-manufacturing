# Scénario de soutenance

Durée prévue : environ 12 minutes. Tout fonctionne sans connexion internet.

## Avant de commencer

1. Lancez l'application avec l'archive d'images. Voir le [guide Windows](../dashboard/README.md).
2. Créez un compte approbateur et vérifiez que vous pouvez vous connecter.
3. Ouvrez **Administration**, puis **Gestion des modèles** : les quatre modèles doivent être « Chargé, empreinte vérifiée ».

## Déroulé

| Étape | À montrer | À dire |
| --- | --- | --- |
| 1. Vue d'ensemble | Les deux contextes | Les trois jeux de données n'ont aucune machine en commun. On ne les mélange donc pas |
| 2. Diagnostic industriel | Les cinq catégories, puis l'exemple « Surcharge mécanique » | L'opérateur ne choisit pas la panne. OSF est prédite à 0,740 pour un seuil de 0,489 |
| 3. Facteurs | Usure de l'outil et couple | Cela explique le score du modèle, pas la cause de la panne |
| 4. Sans image | « Non », puis le rapport | Chaque conseil cite une page vérifiée |
| 5. Échec assumé | L'exemple « Usure de l'outil » | Le modèle la manque. AI4I tire cette panne au hasard |
| 6. Refus | Un couple de 500 Nm | Hors de la plage connue, le modèle ne répond pas |
| 7. Avec image | « Oui », puis une image de référence | Les deux résultats restent séparés |
| 8. Surveillance de flotte | Véhicule 126, dernier pas | Score de 0,2351 pour un seuil de 0,1140, médiane de 64 pas |
| 9. Centre de décisions | Connexion, motif, approbation | Une personne décide. Un second essai est refusé |
| 10. Administration, évaluation | Les tableaux et la calibration | 0 modèle accepté sur 4 : le Test officiel reste fermé |
| 11. Administration, modèles et audit | Empreintes et journal d'audit | Chaque action est tracée |

## Questions probables

**Pourquoi des F1 de 1,00 ?** AI4I calcule PWF et OSF avec une formule sur les mêmes relevés. Le modèle retrouve cette formule. Les règles publiées font aussi bien.

**Pourquoi ne pas fusionner les relevés et l'image ?** Aucune image ne montre une machine AI4I. Une précision commune serait inventée.

**Le score SCANIA est-il une probabilité ?** Non, il classe les véhicules. En revoyant 5 % des véhicules, on trouve 31 réparations sur 120, contre 4 avec l'âge seul.

**Pourquoi ne pas ouvrir le Test officiel ?** Le protocole exige d'abord une calibration acceptée. Aucun des quatre candidats ne l'a obtenue.

**Est-ce utilisable en usine ?** Non. Il faudrait des données réelles de l'équipement, des étiquettes d'experts, une validation sur site et des règles approuvées.

**Quel est le résultat le plus faible ?** Le type de défaut sur image : 44 % d'exactitude. L'application le masque donc presque toujours.

## Si quelque chose échoue

- **Service arrêté** : l'application affiche un bandeau. Relancez-la et cliquez sur « Réessayer ».
- **Image refusée** : c'est une protection. Prenez une autre image de référence.
- **Solution de secours** : ouvrez un rapport enregistré en PDF avant la soutenance.
