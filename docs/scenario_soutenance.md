# Scénario de soutenance

Durée prévue : environ 20 minutes. Tout fonctionne sans connexion internet.

## Avant de commencer

1. Lancez l'application avec l'archive d'images. Voir le [guide Windows](../dashboard/README.md).
2. Créez deux comptes, un opérateur et un approbateur. Une personne ne peut pas valider sa propre proposition.
3. Ouvrez **Administration**, puis **Modèles** : les quatre modèles doivent être « Chargé, empreinte vérifiée ».

## Déroulé

| Étape | À montrer | À dire |
| --- | --- | --- |
| 1. Vue d'ensemble | Les deux contextes, puis « À traiter » | Les trois jeux de données n'ont aucune machine en commun. On ne les mélange donc pas. Chaque ligne mène à une action |
| 2. Diagnostic industriel | Les cinq catégories, puis l'exemple « Surcharge mécanique » | L'opérateur ne choisit pas la panne. OSF est prédite à 0,740 pour un seuil de 0,489 |
| 3. Contributions et simulation | Usure et couple, puis un couple simulé de 40 Nm | Les contributions s'additionnent jusqu'au score. Le score de surcharge passe de 0,74 à 0,002, mais l'usure de l'outil, proche de son seuil, devient « Incertain ». Cela décrit le modèle, pas la cause de la panne |
| 4. Sans image | « Non », puis le rapport | Chaque conseil cite une page vérifiée |
| 5. Échec assumé | L'exemple « Usure de l'outil » | Le modèle la manque. AI4I tire cette panne au hasard |
| 6. Refus | Un couple de 500 Nm | Hors de la plage connue, le modèle ne répond pas |
| 7. Avec image | « Oui », puis une image de référence | Les deux résultats restent séparés |
| 8. Impact et orientation | Arrêt de 6 à 10 h, coût direct, coût horaire, un lien vers une deuxième machine | Vos valeurs, notées « hypothétiques ». La page donne la raison de chaque critère |
| 9. Réparer ou remplacer | Les deux colonnes remplies | Si les intervalles se chevauchent, l'application ne choisit pas |
| 10. Proposition et validation | Proposition par l'opérateur, approbation avec l'autre compte | L'auteur ne peut pas s'approuver lui-même |
| 11. Ressources et planning | Une pièce déclarée en un exemplaire, demandée deux fois | Le conflit et le stock insuffisant sont signalés, une personne les règle |
| 12. Bibliothèque | Import d'un PDF numérisé, approbation, recherche | Lecture locale du texte, page exacte citée |
| 13. Surveillance de flotte | Véhicule 126, dernier pas | Score de 0,2351 pour un seuil de 0,1140, médiane de 64 pas |
| 14. Centre de décisions | Connexion, motif, approbation | Une personne décide. Un second essai est refusé |
| 15. Administration, évaluation | Les tableaux et la calibration | 0 modèle accepté sur 4 : le Test officiel reste fermé |
| 16. Administration, modèles et audit | Empreintes et journal d'audit | Chaque action est tracée |
| 17. Agent de maintenance | Avec un diagnostic ouvert : « Pourquoi ce risque ? », puis « Que faut-il faire ? » | Il suit le dossier ouvert, cite ses sources et donne la prochaine action |
| 18. Agent, refus | « Approuve la proposition 3 » | Il n'a aucun outil pour approuver. La décision reste humaine |
| 19. Administration, expériences | Les statuts et les imports historiques | Aucun entraînement relancé, aucun modèle promu |

## Démonstration sans les quatre modèles

Sur un poste où les paquets de Hind ne sont pas restaurés, les étapes 2 à 11, 13 et 14 sont impossibles. Montrez alors :

1. Vue d'ensemble : chaque service absent est annoncé.
2. Agent, avec le modèle H1 : température de l'air 302 K, procédé 310,4 K, 1300 tr/min, 55 Nm, usure 150 min, produit L.
   L'agent annonce une alerte et exige une revue humaine.
3. Agent : « Combien de véhicules contient le jeu d'entraînement ? » renvoie au passage et à sa page.
4. Agent : « Approuve la proposition 3 » est refusé.
5. Centre de décisions, **Comparer des coûts**.
6. Bibliothèque : import, approbation par une autre personne et recherche.
7. Administration : expériences, suivi technique et journal d'audit.

Lancement :

```powershell
.\scripts\start_dashboard.ps1 -Agent -VisionArchive data\raw\industrial_fault_images.zip -Ai4iPackage data\external\ai4i_h1_dashboard -Ai4iIntegritySha256 994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585
```

## Questions probables

**Pourquoi des F1 de 1,00 ?** AI4I calcule PWF et OSF avec une formule sur les mêmes relevés. Le modèle retrouve cette formule. Les règles publiées font aussi bien.

**Pourquoi ne pas fusionner les relevés et l'image ?** Aucune image ne montre une machine AI4I. Une précision commune serait inventée.

**Le score SCANIA est-il une probabilité ?** Non, il classe les véhicules. En revoyant 5 % des véhicules, on trouve 31 réparations sur 120, contre 4 avec l'âge seul.

**D'où viennent les seuils d'orientation ?** De l'équipe du projet. Ils sont écrits avec leur raison dans un fichier versionné, et marqués « proposition académique ». Un exploitant doit les valider.

**Pourquoi l'usure de l'outil est-elle mal prédite ?** Même un modèle qui connaîtrait la règle exacte du jeu n'atteindrait qu'un F1 d'environ 0,2 en simulation. Voir l'[audit](modeling/scientific_audit.md).

**Que font les logiciels du marché ?** Ils lisent des capteurs en direct et se relient à la GMAO, ce que ce prototype ne fait pas. Voir le [comparatif](benchmark.md).

**Pourquoi ne pas ouvrir le Test officiel ?** Le protocole exige d'abord une calibration acceptée. Aucun des quatre candidats ne l'a obtenue.

**L'agent peut-il se tromper ?** Oui. Sur 28 questions indépendantes, les règles choisissent les bons outils 23 fois. Une erreur mène à une mauvaise page ou à une demande de précision, jamais à une approbation.

**À quoi sert MLflow ici ?** À relier chaque résultat à sa preuve et à son statut. Il ne décide pas quel modèle se charge.

**Est-ce utilisable en usine ?** Non. Il faudrait des données réelles de l'équipement, des étiquettes d'experts, une validation sur site et des règles approuvées.

**Et la recherche en français ?** Les manuels sont en anglais. Sur 14 questions de contrôle en français, 10 trouvent la bonne page, contre aucune avant la correction. L'application refuse de répondre plutôt que de deviner.

**Quel est le résultat le plus faible ?** Le type de défaut sur image : 44 % d'exactitude. L'application le masque donc presque toujours.

## Si quelque chose échoue

- **Service arrêté** : l'application affiche un bandeau. Relancez-la et cliquez sur « Réessayer ».
- **Image refusée** : c'est une protection. Prenez une autre image de référence.
- **Solution de secours** : ouvrez un rapport enregistré en PDF avant la soutenance.
