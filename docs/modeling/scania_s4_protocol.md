# SCANIA S4 v1 — Protocole avant apprentissage

## Périmètre fixe

Risque de première réparation enregistrée dans les 48 unités relatives suivant le relevé. Appliquer le [contrat S3](scania-s3-protected-reconstruction.md) de l’exécution 20261215T141631775847Z. Avant usage, exécuter le vérificateur S3 séparément avec son empreinte de confiance. Ce précontrôle inclut des empreintes de Validation. Le processus S4 ne lit que le manifeste de récupération, le contrat, l’index Train, le manifeste d’apprentissage et train_operational_readouts.csv. Aucun accès à Validation officielle, Test, aux images ou aux données AI4I dans le chargeur. L’équivalence des classes officielles reste BLOCKED_TASK_TARGET_MISMATCH.

Contrôler toutes les lignes par rang, identifiant, instant décimal, ordre intra-véhicule, partition déterministe et couple statut/cible S3 authentifié. Réparation dans ]0,48] positive, suivi suffisant sans réparation négatif, censure courte UNKNOWN à cible vide. Aucun recalcul de cible depuis les événements. Les UNKNOWN restent tracés et sont exclus avant le fit et les métriques.

Entrées instantanées, exactement les 105 colonnes numériques dans l’ordre du contrat, CSV vide représenté par NaN natif. Float64 pour éviter une conversion réductrice. Rejeter les autres non-finis. Aucune spécification statique, métadonnée, cible, information future, imputation, standardisation, sélection ou troncature.

## Expérience unique

Scikit-learn 1.9.1, classe positive 1, deux threads OpenMP au maximum, BLAS limité à un. Ajuster chaque modèle une fois sur les 737 995 points connus de train_fit sans poids, rééquilibrage ni calibration. Chaque relevé compte une fois pour établir la référence la plus simple. Les véhicules longs peuvent donc peser davantage pendant le fit. Enregistrer get_params avant le premier fit.

- DummyClassifier(strategy="prior", constant=None, random_state=42).
- HistGradientBoostingClassifier(loss="log_loss", learning_rate=0.1, max_iter=100, max_leaf_nodes=31, max_depth=None, min_samples_leaf=20, l2_regularization=0.0, max_features=1.0, max_bins=255, categorical_features="from_dtype", monotonic_cst=None, interaction_cst=None, warm_start=False, early_stopping=False, scoring="loss", validation_fraction=0.1, n_iter_no_change=10, tol=1e-7, verbose=0, class_weight=None, random_state=42). Les trois paramètres de validation et d’arrêt n’activent aucune coupure avec early_stopping=False. Aucune recherche.

## Comparaison descriptive

Sur les mêmes 182 063 points connus du holdout interne de développement, privilégier l’Average Precision pondérée croissante. Pour chaque véhicule avec m points connus dans sa cohorte, poids 1/m par point. Vérifier la masse unitaire à 1e-12 absolu pour les additions en double précision. Calculer aussi les résultats par relevé sans poids. Prévalences dans les deux cohortes et sous les deux conventions. La référence constante est la prévalence Train-fit brute.

Comparer AP non interpolée, ROC-AUC, Brier et log loss naturelle (convention scikit-learn), puis précision, rappel, F1, F2, MCC, balanced accuracy et matrices de confusion au seul seuil descriptif p >= 0,5. Distinguer les effectifs des masses pondérées. Si une fraction est indéfinie, écrire null. F1 et F2 sont définis directement par les comptes, même si la précision est indéfinie. Aucun coût multiclasse ni seuil optimisé. Ne pas convertir le classement en choix définitif. Aucune évaluation indépendante, coupure supplémentaire, calibration, explication ou séquence. Les corrélations intra-véhicule et le biais de censure restent à étudier.
