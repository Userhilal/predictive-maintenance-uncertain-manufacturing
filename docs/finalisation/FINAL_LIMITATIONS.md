# Limites

Résumé à jour et blocages : [LIMITES_RESIDUELLES.md](LIMITES_RESIDUELLES.md).

À dire devant le jury, sans les minimiser.

## Limites scientifiques

| Sujet | Limite | Conséquence |
|---|---|---|
| AI4I | Données simulées. HDF, PWF et OSF sont des formules des mêmes mesures | Un F1 proche de 1 montre que le modèle retrouve la formule, pas qu'il prédit une panne réelle |
| TWF | F1 de 0,15 sur 6 pannes. Neuf alertes sur dix sont fausses | Aucun réentraînement sur ce jeu ne peut la rendre fiable |
| RNF | Une seule ligne en Train | Aucun modèle. L'application l'affiche |
| Taille | 6 à 23 pannes par type en Validation | Intervalles larges |
| Photos | 153 images d'apprentissage. Type juste à 44 %. Étiquettes jamais relues par un expert | Aide visuelle seulement. Aucune localisation du défaut |
| Photos | 0,326 d'exactitude avec les seules propriétés des fichiers | Une partie du signal vient de la collection, pas des pièces |
| SCANIA C1 | 18 réparations trouvées sur 61 au seuil, et une alerte sur trois est juste | Classement, pas une probabilité |
| SCANIA survie | Calibration refusée, 0 candidat sur 4 | Le Test officiel reste fermé |
| Temps restant | Temps avant une réparation enregistrée, en pas anonymisés | Ce n'est pas une durée de vie physique |
| Jeux de données | Aucune machine commune entre AI4I, les photos et SCANIA | Résultats jamais combinés en un score |
| Recherche dans les manuels | 9 bonnes pages sur 16 au dernier jeu, écrit à l'aveugle, dont 8 sur 14 en français | Vérifier la page citée. Reformuler, ou poser la question en anglais |

## Limites du logiciel

- Un seul ordinateur, sans capteur en direct ni lien avec une GMAO ou un magasin. Les stocks et les plannings sont déclarés à la main.
- La dérive demande au moins 100 relevés complets différents. La justesse réelle ne se mesure pas, car aucune panne constatée n'est enregistrée.
- Les seuils d'orientation et de revue sont des propositions académiques.
- Un diagnostic prend environ 0,05 seconde et une simulation 0,08 seconde. Avec huit personnes à la fois, le poste traite environ dix diagnostics par seconde.
- Le stock baisse d'une unité par pièce utilisée. Les quantités supérieures à un ne se déclarent pas dans un planning.
- Les coûts viennent de l'utilisateur. L'application n'en propose aucun.
- Sans clé ni modèle de langage, l'agent suit des règles. Il se trompe parfois d'outil : 23 bons choix sur 28 questions nouvelles. Groq n'a apporté aucun gain mesuré à l'agent.
- Avec Groq, une question en français sur la flotte est traduite avant la recherche. Sur le dernier petit jeu jamais vu, 2 questions sur 4 ont reçu une bonne réponse et les 2 questions hors sujet sont restées sans réponse. Aucune réponse fausse n'a été affichée dans ces essais, mais l'assistant s'abstient souvent.
- La même question peut recevoir une réponse ou une abstention : 3 réponses et 1 abstention sur 4 essais. Mesures : [essais réels de Groq](preuves/2026-12-30/groq_real_check.json).
- Le modèle d'images de Groq est en préversion. Il n'a été essayé que sur une figure publique, pas sur une photo de machine.

## Ce qui dépend d'une décision ou d'une personne

| Blocage | Qui | Ce qui manque |
|---|---|---|
| Droits des photos ([43](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/issues/43)) | Auteurs de la collection | Preuve des droits. Usage local confirmé par Hind, photos hors de GitHub |
| Étiquettes des photos | Expert de maintenance | Relecture des images |
| Mise en service du modèle AI4I (G2) | Asmaa et Hind | Accord écrit |
| Nouvelle calibration SCANIA | Asmaa et Hind | Protocole approuvé avant tout calcul |
| Recherche multilingue | Asmaa et Hind | Annotation indépendante des questions ([kit](../rag/independent_annotation_kit.md)). Les essais existants restent expérimentaux |
| Seuils d'orientation | Encadrante ou exploitant | Validation |
| Licence du dépôt | Asmaa et Hind | Choix |
| Scénario M5 | Données | Aucune photo de fissure n'est reconnue avec assez de confiance |
