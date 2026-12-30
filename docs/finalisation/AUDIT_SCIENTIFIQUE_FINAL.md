# Audit scientifique final

Train et Validation seulement. Aucun fichier Test ouvert, aucun entraînement, aucun seuil changé. Les 38 contrôles ont été **recalculés par un
programme séparé** de l'application : [science.json](preuves/audit_final/science.json).

## Données

| Source | Constat |
|---|---|
| AI4I 2020 | 6 981 lignes en Train et 1 497 en Validation. Aucune valeur manquante, aucune ligne ni aucun identifiant en commun. Unités plausibles |
| Classes AI4I (Train, Validation) | TWF 32 et 6, HDF 75 et 23, PWF 75 et 11, OSF 68 et 15, RNF 1 et 0 |
| Étiquettes AI4I | HDF, PWF et OSF suivent la formule publiée sur les 8 478 lignes. Le modèle retrouve donc une formule |
| SCANIA | 108 564 relevés dans l'ordre du temps. Modifier les relevés suivants ne change pas un score : aucune fuite du futur |
| Photos | Étiquettes et droits non vérifiés. Une partie du signal vient de la collection, pas des pièces |

## Modèles

| Modèle | Contrôle | Résultat |
|---|---|---|
| Pannes AI4I | Matrices de confusion recalculées, identiques aux valeurs publiées | HDF 23 sur 23 avec 3 fausses alertes, PWF 11 sur 11, OSF 15 sur 15, **TWF 2 sur 6 avec 18 fausses alertes** |
| Scores servis | API comparée au calcul direct sur 30 relevés | Écart nul |
| Vote des cinq versions | État affiché comparé au vote et au seuil | Aucun écart |
| Risque de flotte | API comparée au calcul direct sur 26 relevés | Écart nul. AP de 0,157, ROC-AUC de 0,846 sur les véhicules gardés de côté |
| Survie Cox et Weibull | Quatre horizons recalculés | Écart inférieur à 1e-15. Courbes décroissantes, quantiles cohérents |
| Photos | Huit photos jamais vues | Mêmes résultats que le contrôle publié. Aucune mesure de justesse possible sur si peu d'images |

## Explications

- Les contributions égalent les valeurs de Shapley calculées par permutations, à 2e-15 près. Leur somme égale l'écart de score.
- Le premier facteur reste le même dans 10 essais sur 10 quand le couple varie de 0,2 %.
- Sur la flotte, le score de risque **n'a pas** d'explication par capteur. Seule l'estimation de Cox en a une. L'interface et l'agent le disent maintenant.
- La carte d'une photo a été contrôlée en masquant des cases : le score change de la valeur affichée, à moins de 0,02.

## Incertitude

| Cas | Comportement |
|---|---|
| Mesure absente | Aucun score. Rien n'est complété |
| Mesure hors plage ou combinaison inédite | Aucun score, raison affichée, décision bloquée |
| Versions du modèle en désaccord | « Incertain » |
| Survie extrapolée | Temps restant retiré du dossier |

## Verdict

Les chiffres sont justes et reproductibles. Leur portée est limitée : AI4I est simulé, TWF n'est pas fiable, RNF n'a pas de modèle, la
calibration de survie reste refusée (0 candidat sur 4) et le temps restant précède une réparation enregistrée, pas une panne physique.
Détails par modèle : [FINAL_MODEL_EVALUATION.md](FINAL_MODEL_EVALUATION.md).
