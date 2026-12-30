# Évaluation des modèles

> Chiffres recalculés le 30 décembre, sans écart : [AUDIT_SCIENTIFIQUE_FINAL.md](AUDIT_SCIENTIFIQUE_FINAL.md).

Aucun modèle n'a été réentraîné, recalibré ni modifié pendant cette finalisation. Aucun seuil n'a changé et aucun fichier Test protégé n'a été ouvert. **Les scores avant et après sont donc identiques.** Le rapport complet est dans [evaluation_report.md](../modeling/evaluation_report.md).

## Résultats

| Modèle | Données d'évaluation | Résultat | Verdict |
|---|---|---|---|
| AI4I, HDF | Validation, 1 497 lignes | F1 de 0,94 | Bon sur données simulées |
| AI4I, PWF et OSF | Validation | F1 de 1,00 | Formule du jeu retrouvée |
| AI4I, TWF | Validation, 6 pannes | F1 de 0,15 : précision 0,10, rappel 0,33 | Faible |
| AI4I, RNF | — | Aucun modèle | Non pris en charge |
| Photos, anomalie | Validation répétée, 219 images | 87 % des anomalies signalées, 81 % des pièces normales reconnues | Aide visuelle |
| Photos, type de défaut | 66 images gardées de côté | 44 % d'exactitude | Insuffisant, souvent masqué par l'application |
| SCANIA C1 | 4 681 véhicules gardés de côté | AP de 0,157 contre 0,058 avec l'âge seul, ROC-AUC de 0,846 | Classe mieux que l'âge |
| SCANIA survie | Les mêmes | C-index de 0,747 (Cox) et 0,748 (Weibull) | Classement correct, calibration refusée 0 sur 4 |

La matrice de confusion, les intervalles et les faux positifs par type sont dans le rapport complet et dans **Administration**, onglet **Évaluation**.

## Pourquoi TWF échoue

Étude en lecture seule sur Train et Validation : [ai4i_twf_audit.json](../modeling/ai4i_twf_audit.json).

1. En Train, les 32 pannes TWF ont toutes une usure d'au moins 198 minutes.
2. Dans cette zone, 5,1 % seulement des 623 lignes sont en panne.
3. Aucune autre mesure ne les distingue : ROC-AUC de 0,45 à 0,53.
4. L'usure seule donne une précision moyenne de 0,112 en Validation, contre 0,105 pour le modèle servi.
5. Le jeu tire ce moment au hasard. Les 16 réglages déjà essayés restent tous faibles.

**Décision : ne pas réentraîner et ne pas déplacer le seuil.** Un autre seuil échangerait seulement du rappel contre de la précision. L'application avertit l'utilisateur.

## Explications

| Ajout | Contrôle |
|---|---|
| Valeurs de Shapley exactes des cinq mesures, pour chaque panne | Leur somme égale l'écart de score, à 2e-16 près. Prédictions identiques à l'ancien code sur 50 lignes réelles |
| Importance globale par permutation, en Validation | Chaque panne utilise les mesures de sa formule publiée |
| Simulation « et si » | Même modèle appelé deux fois, abstention hors du domaine |

Ces valeurs décrivent le modèle, pas la cause d'une panne.

## Quatre mots à ne pas confondre

| Mot | Sens dans l'application |
|---|---|
| Score | Sortie du modèle, comparée à un seuil. Pas une probabilité |
| Risque | Score de classement d'un véhicule |
| Accord entre modèles | Cinq forêts votent. Leur désaccord donne « Incertain » |
| Probabilité | Affichée seulement pour la survie, avec la mention « non calibrée » |

## Points non vérifiés sur ce poste

Les anciens paquets H1, S5 et OpenCLIP sont absents. Leurs mesures viennent de leurs preuves enregistrées et n'ont pas été recalculées ici.
