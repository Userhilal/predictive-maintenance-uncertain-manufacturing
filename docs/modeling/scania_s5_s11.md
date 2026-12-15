# SCANIA S5–S11 — Prototype interne

## Protocole fixé avant les ajustements

La médiane Train-fit atteint 34 points supervisés par véhicule et le premier décile 11. Quatre relevés incluant le courant permettent trois transitions à coût CPU borné. Cette profondeur exploratoire ne définit aucune durée fixe. Les UNKNOWN forment des suffixes vérifiés sans point supervisé ultérieur. Leurs mesures ne sont donc nécessaires à aucune fenêtre évaluée. Aucun véhicule ne change de groupe.

Comparer sur les mêmes points les références S4 et deux modèles sans rééquilibrage, par AP pondérée 1/m par véhicule. Garder le meilleur classement interne sous réserve de parité et signaler séparément les limites probabilistes. Aucun réglage du seuil descriptif de 0,5.

- Boost ajoute aux 105 niveaux les écarts au relevé précédent, les pentes entre premier et dernier relevés disponibles sur quatre, dernier intervalle, durée couverte, nombres de valeurs manquantes, de baisses et de paires comparables. Les baisses ne prouvent pas une remise à zéro. Absences natives. HGB à 50 itérations, 15 feuilles et minimum 50 points par feuille, sans arrêt anticipé.
- LSTM NumPy à 16 unités, niveaux centrés réduits sur les points d’apprentissage et masques binaires, absences à zéro après centrage, état inchangé pour le padding. Il apprend sur l’ordre seul sans connaître les durées. Une époque Adam à 0,003 par lots de 512. Gradients contrôlés sur un petit cas logiciel. Les deux modèles utilisent la graine 42.
- Pilote de coût sur 512 véhicules entiers permutés avec default_rng(42), mêmes tailles de modèles et une entrée tanh pour minuter le LSTM. Extrapolation linéaire par point. Au-delà de 540 secondes prévues, limiter les deux ajustements aux 4096 premiers véhicules de la permutation. Aucun score du pilote ne participe à la sélection.
- Sigmoïde exploratoire sur le score HGB S4 par cinq plis disjoints de véhicules du holdout, poids 1/m, C=1. Les résultats hors pli restent internes. Décrire les scores à distance au plus 0,1 de 0,5 comme en attente, sans crédit humain. Aucune calibration déployée.
- Diagnostics sur 256 véhicules du holdout tirés sans remise avec default_rng(42), tous points connus. Permutations conjointes par blocs, occlusion et scénarios hypothétiques. Aucun choix de modèle sur ces seuls véhicules. Test verrouillé.

## Résultats du 15 décembre 2026

Les entrées autorisées sont les fichiers S3 et S4 épinglés et le fichier original train_operational_readouts.csv. Le contrôle de rang, temps, véhicule, partition et cible utilise loader.aligned. Les clés du holdout concordent avec S4. Une lecture analytique et des passages de hachage ont produit un point de reprise local float64. Le pointeur précédent est strictement antérieur, du même véhicule et de la même partition. Le remplissage porte un indice réservé -1. Le masque gèle les états et transmet les gradients sans contribution des pas absents. La seule baisse observée sur 75 139 707 paires comparables Train-fit ne permet pas de qualifier un mécanisme de remise à zéro.

Le pilote de 20 238 points a coûté 8,00 s et 1,34 s, soit 340,57 s extrapolées. Les deux modèles ont donc reçu tous les 737 995 points connus de 18 869 véhicules, dont 20 721 positifs. Le holdout comporte 182 063 points connus de 4 680 véhicules, dont 5 037 points positifs. Un véhicule supplémentaire a uniquement des UNKNOWN. Les 162 292 et 40 102 UNKNOWN respectifs ne contribuent ni au fit ni à l’évaluation. La censure peut rendre cette sélection informative. Les observations répétées peuvent désigner la même réparation.

| Modèle | AP véhicule | AP brute | ROC véhicule | Brier véhicule | Log loss véhicule | Rappel véhicule à 0,5 |
|---|---:|---:|---:|---:|---:|---:|
| Prior S4 | 0,025676 | 0,027666 | 0,500000 | 0,025023 | 0,119483 | 0 |
| HGB instantané S4 | 0,112972 | 0,121947 | 0,840266 | 0,026462 | 0,155391 | 0,010403 |
| HGB temporel | 0,156864 | 0,175911 | 0,845452 | 0,023230 | 0,096886 | 0,012871 |
| LSTM | 0,118520 | 0,124437 | 0,817631 | 0,023763 | 0,101898 | 0 |
| HGB S4 sigmoïde hors pli | 0,099647 | 0,110345 | 0,780976 | 0,024955 | 0,116408 | 0 |

Le HGB temporel classe le mieux ces points. Le gain de 0,043892 d’AP sur S4 ne peut être attribué aux seules fenêtres car la complexité des arbres change aussi. Une seule époque ne permet pas de conclure à une infériorité générale des réseaux récurrents. À 0,5, le HGB temporel donne 176 935 TN, 91 FP, 4 927 FN et 110 TP. Le LSTM donne 177 011 TN, 15 FP, 5 037 FN et zéro TP. Le rappel est insuffisant pour transformer ce prototype de classement en règle d’intervention.

### S7

Le HGB S4 produit 6 174 zéros exacts dont trois positifs et 143 uns exacts, tous faux positifs. La sigmoïde sur le score brut S4 améliore Brier et log loss par rapport à ce modèle. Les cinq calibrateurs ont chacun 936 véhicules hors pli et des coefficients positifs distincts. Leur mise en commun peut réordonner les scores entre plis. Le holdout sert au développement et ces résultats restent exploratoires. Aucun calibrateur n’est appliqué au candidat S6.

Pour le HGB temporel, l’entropie binaire moyenne en bits vaut 0,125325 et la distance moyenne à 0,5 vaut 0,478005, avec pondération par véhicule. Ces indicateurs de proximité ne garantissent aucune probabilité d’erreur. La règle illustrative de revue retient 194 points dont 71 positifs. Hors revue, 80 points positifs sont détectés et 4 886 manqués. Le poids des points en attente est de 0,0677 % de la masse totale. Toute décision humaine reste inconnue.

### S8 et S9

Sur 9 971 points dont 261 positifs, la permutation conjointe des niveaux courants du HGB temporel réduit l’AP pondérée de 0,10366 en moyenne sur trois répétitions, les pentes de 0,03534 et le contexte de 0,00051. La variation pour les différences est légèrement inversée (perte de −0,00043). Les blocs sont corrélés et les combinaisons permutées peuvent être atypiques. Pour les 32 premiers points terminaux du sous-ensemble ayant quatre relevés, sauter un pas LSTM change le score de 0,00955, 0,00796, 0,00866 et 0,01007 en moyenne absolue, du plus récent au plus ancien. Les effets individuels restent locaux. Ces variations ne sont pas causales.

| Perturbation | Δ AP HGB S4 | Δ AP HGB temporel | Δ AP LSTM | Changements à 0,5 du HGB temporel |
|---|---:|---:|---:|---:|
| Masquage indépendant à 5 %, 51 959 absences ajoutées | −0,02514 | −0,02532 | +0,03654 | 26 |
| Facteurs uniformes entre 0,99 et 1,01 | +0,00174 | −0,00720 | +0,00011 | 16 |
| Retrait de l’avant-dernier relevé si présent, sans remplacement | sans objet | +0,00015 | −0,00819 | 0 |

Les AP de départ du sous-ensemble valent 0,11545, 0,13399 et 0,11501. Le retrait conserve le point courant et ne récupère aucun cinquième relevé. Les étiquettes restent fixes sous l’hypothèse d’une altération de mesure. Aucun scénario ne constitue une tolérance de capteur documentée. Le gain ponctuel du LSTM sous masquage ne justifie aucune suppression de données. Le tirage et les perturbations sont uniques.

### S10 et S11

L’instantané interne scania-x-h48-boost-v0.1.0 vise la première réparation enregistrée de Component X dans les 48 unités suivant le point courant. Il conserve un HGB non calibré et ses 320 variables dérivées, sans ajustement sur le holdout. Les versions, paramètres et mesures sont dans candidate.json. La distinction avec les classes officielles demeure BLOCKED_TASK_TARGET_MISMATCH. Aucune évaluation officielle ni validation industrielle. Avant toute utilisation décisionnelle, prévoir une évaluation à coupure unique sans substitution des UNKNOWN, la calibration du candidat par véhicules séparés et une analyse des coûts et seuils indépendante de la sélection.

La reproduction des scores S4 HGB, S6 HGB et LSTM après rechargement donne une erreur maximale nulle sur chaque point. Le ZIP extrait et importé en processus isolé a reproduit exactement 160 scores couvrant les longueurs 1 à 4. Ce test sur la même machine ne démontre pas une portabilité universelle.

### Ressources et reproduction

Windows CPU, deux threads OpenMP et un thread BLAS, Python 3.11.9, environnement verrouillé du projet. Chargement 246,63 s, S6 avec pilote 143,67 s dont ajustements et sauvegardes de 75,55 s et 33,81 s, inférences de 2,59 s et 5,78 s respectivement. Pic de travail S6 de 3 352 944 640 octets. Diagnostics 20,42 s et packaging 11,53 s hors démarrage des processus.

Pour vérifier les preuves existantes sans ajustement, depuis la racine du projet, exécuter `python -B -m src.prediction.scania.verify_sprint` dans l’environnement verrouillé. Ce vérificateur fixe les empreintes de la session et recalcule aussi la suppression précédente sur les 9 971 points en reconstruisant explicitement les fenêtres tronquées. Le dossier local est `data/processed/scania_s5_v1/20261215T163803566426Z`. Les figures retenues sont dans `figures_20261215T164916035049Z`. Une première édition des figures est conservée pour traçabilité. La seconde clarifie l’intitulé des tranches de calibration et déplace une légende.

Pour une nouvelle expérience autorisée uniquement, employer les modules suivants en processus distincts. Conserver les empreintes imprimées séparément. Les variables représentent les valeurs émises par cette nouvelle exécution. Ne pas réutiliser le répertoire d’une expérience antérieure.

```powershell
python -B -m src.prediction.scania.sprint
python -B -m src.prediction.scania.train_temporal $stamp $ready
python -B -m src.prediction.scania.diagnostics $stamp $ready $trained
python -B -m src.prediction.scania.figures $stamp $ready $trained $analysis
python -B -m src.prediction.scania.bundle $stamp $ready $trained $analysis
```

### Interface locale

Vérifier le SHA-256 du ZIP avant extraction et import. Utiliser uniquement les dépendances de requirements.txt dans les versions indiquées. Les poids joblib nécessitent une source de confiance. L’archive de cette session est `package_20261215T164710756804Z/scania_internal.zip`, SHA-256 `a7f9b91da70083d250abbc26b57daf236b21e0d6ff36bd7efc7f9fc63fbf3741`. Depuis le dossier parent du paquet extrait, fournir les derniers relevés consécutifs d’un même véhicule, au maximum quatre, dans l’ordre croissant. L’appelant garantit leur continuité et leur appartenance au même véhicule. Chaque dictionnaire contient uniquement time_step et sensors, avec les 105 noms exacts du manifeste et des valeurs numériques finies ou None. L’interface renvoie un score brut et des avertissements. L’explication optionnelle indique la variation du score sans le relevé précédent, lorsqu’il existe.

```python
from scania_internal.inference import Predictor
model = Predictor("scania_internal", "c0bf7cfaeed8df938d5d2877d79c53a03581b53c627e399e399d3f4f133c5e5b")
result = model.predict(history, explain=True)
```

## Contrôles de clôture

Les commits 8317bfa et 29ec736 contiennent les modules et les tests. La suite SCANIA ciblée compte 84 succès dont 17 nouveaux. Le profil propriétaire complet a réussi ses 429 tests en 77,80 s, avec trois avertissements SHAP relatifs à Matplotlib. Le profil public AI4I compte 79 succès. Les effectifs des profils se recouvrent. Les 50 fichiers de provenance AI4I, le manifeste officiel, le candidat et H1 ont été contrôlés. Aucun ajustement S4 ni accès analytique à Test.

Les points de reprise locaux sont authentifiés par les empreintes suivantes, également fixées dans verify_sprint.py.

| Preuve | SHA-256 |
|---|---|
| ready.json | `8fb0766dcef9600d3083977e3cd672693f51087c1da043db2cfba8d6688df62b` |
| training/trained.json | `be149ca9569e56a0433b13b6da6f4b19379e1a67efdd9fd5f50753af6dce52b4` |
| analysis/analysis.json | `65f321e03b59efcacf45cb8c1b1a8248b33358c24a852823a3b80d5f92b3dbef` |
| figures.json retenu | `0285386a1e7770259da7193e91ea6b177060c0d0a460f9b1193f0e5d7829dca6` |
| package.json | `c62a047b0f42dfc489d4a20c6c58253c663d97ec91ea3c14ff69be9f21462323` |
| Boost.joblib | `1f120e9745b39eb37551fa8bf518e9fe687c747168f0e411c6277c5d8c4bcd36` |
| LSTM.npz | `0fdaebef49e85381e6ca584de7750db073eb571a13068f22840e2b88891e19d4` |
