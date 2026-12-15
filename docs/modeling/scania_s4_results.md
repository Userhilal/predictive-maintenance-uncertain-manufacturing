# SCANIA S4 — Premières références tabulaires internes

## Reproduction et provenance

Le [protocole préalable](scania_s4_protocol.md) fixe les deux modèles, les métriques et le seuil. Le commit ec4e14a précède tout ajustement. Le premier chargement a refusé une assertion incorrecte sur la cohorte du véhicule sans cible connue. Un recomptage indépendant depuis le manifeste S3 authentifié a retrouvé 14 observations toutes UNKNOWN pour un seul véhicule du holdout. Le correctif 8619b5c a rétabli les effectifs vérifiés avant tout fit, sans modification des données, paramètres ou critères. Le répertoire incomplet du premier essai ne contient que le protocole et la configuration.

Travailler depuis la racine avec Python 3.11.9 et l’environnement verrouillé du projet, groupes plots et explain pour la suite complète. Les chemins sont relatifs à la racine. Pour toute nouvelle expérience autorisée, exécuter d’abord le vérificateur S3 en processus séparé. Il vérifie notamment les empreintes des fichiers de développement officiels. Le processus S4 ne lit aucun fichier de Validation officielle.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -E -s src/preprocessing/verify_scania_s3.py 20261215T141631775847Z f9d2f5e4a311d75fa68a1bfb2af020d294825be7a6a123bad2e98cfbb8fbd11d
if ($LASTEXITCODE) { throw 'Échec de provenance S3' }
& $py -B -m pytest -q -p no:cacheprovider tests/preprocessing/test_scania_s3.py tests/prediction/test_scania_s4.py
if ($LASTEXITCODE) { throw 'Échec des tests SCANIA' }
& $py -B -m src.prediction.scania.run
```

Le lanceur crée un dossier UTC unique sous `data/processed/scania_s4_v1/` exclu de Git. Il affiche l’empreinte de training_manifest.json après succès. Conserver séparément cette empreinte. Le rapport peut être régénéré sans relancer les fits, en remplaçant la date et l’empreinte par celles du run concerné. Chaque rapport utilise son propre sous-dossier.

Le chargeur ouvre des chemins fixes, refuse les liens indirects et vérifie les empreintes sur les descripteurs utilisés avant et après lecture. Il parcourt en parallèle les relevés Train, leur index et le manifeste S3. Il contrôle rang CSV, véhicule, temps décimal strictement croissant, ordinal, groupe historique et cohérence statut/cible. Le délai n’est pas recalculé depuis le fichier des événements, exclu de S4. La validité de la cible dépend des preuves S3. Le programme suppose un poste de confiance et des sources stables.

Les colonnes numériques suivent exactement le contrat authentifié. Le chargeur préalloue les matrices en float64 et les cibles en uint8, conserve les absences natives et sépare les clés d’alignement. Les poids 1/m servent uniquement à l’évaluation et aux prévalences descriptives. Une masse pondérée n’est pas un nombre de véhicules classés. Aucun véhicule du holdout ne contribue au fit. Les modèles joblib et les prédictions individuelles restent locaux. Avant tout chargement futur, contrôler le manifeste avec son empreinte de confiance externe, puis authentifier les octets du modèle effectivement destinés à la désérialisation. Le rapport n’effectue aucune désérialisation.

## Limites et suite

Les points à suivi insuffisant sont exclus, ce qui peut induire une sélection informative. Plusieurs relevés d’un véhicule sont corrélés et peuvent concerner une même réparation. Le rappel décrit les relevés admissibles, sans donner directement la fraction des réparations anticipées. Le poids par véhicule limite l’influence des longues séries dans la mesure principale, sans corriger la sélection par censure. Le fit reste sensible au nombre de points par véhicule. Le holdout est une cohorte de développement.

Les compteurs courants résument une partie du passé, mais le modèle n’observe ni les écarts temporels ni les variations récentes explicites. Avant un LSTM, comparer une référence temporelle utilisant uniquement les préfixes disponibles, sur les mêmes véhicules et instants. Prévoir aussi la coupure unique reproductible sans remplacement des UNKNOWN et des comparaisons appariées par véhicule. Aucun de ces traitements n’est réalisé dans S4. L’équivalence officielle reste BLOCKED_TASK_TARGET_MISMATCH et Test est verrouillé.

## Résultats du 15 décembre 2026

Exécution locale `20261215T162140988405Z`. Rapport vérifié `report_20261215T162742927332Z`. SHA-256 de provenance du rapport `6808cb2392e0c8ec253875154abe06e46b3d5d0eca7c9b7a26f4345564fcdee4`. Les deux empreintes de manifeste doivent être conservées séparément des artefacts.

```powershell
& $py -B -m src.prediction.scania.report 20261215T162140988405Z 94f5dbfe9b31625868c541ff50cc8f2c3dc74db71dd880ffec4632d43ff8235e
```

Les 1 122 452 relevés sont tous alignés et les groupes disjoints. Aucune matrice persistante. L’erreur absolue maximale sur les masses unitaires par véhicule est de 5,33 × 10⁻¹⁵.

| Cohorte | Véhicules admissibles / total | Positifs | Négatifs | UNKNOWN exclus | Prévalence brute | Prévalence pondérée | Cellules manquantes supervisées |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train-fit | 18 869 / 18 869 | 20 721 | 717 274 | 162 292 | 2,8077 % | 2,8090 % | 226 017 |
| Holdout interne | 4 680 / 4 681 | 5 037 | 177 026 | 40 102 | 2,7666 % | 2,5676 % | 58 217 |

### Mesures sur 182 063 points du holdout

| Mesure | Dummy par relevé | HGB par relevé | Dummy pondéré | HGB pondéré |
|---|---:|---:|---:|---:|
| AP | 0,027666 | 0,121947 | 0,025676 | 0,112972 |
| ROC-AUC | 0,500000 | 0,844948 | 0,500000 | 0,840266 |
| Brier | 0,026901 | 0,027704 | 0,025023 | 0,026462 |
| Log loss | 0,126537 | 0,140526 | 0,119483 | 0,155391 |
| Précision | indéfinie | 0,112660 | indéfinie | 0,062331 |
| Rappel | 0 | 0,019257 | 0 | 0,010403 |
| F1 | 0 | 0,032893 | 0 | 0,017830 |
| F2 | 0 | 0,023085 | 0 | 0,012483 |
| MCC | indéfini | 0,035721 | indéfini | 0,015203 |
| Balanced accuracy | 0,5 | 0,507471 | 0,5 | 0,503139 |

| Modèle et unité | TN | FP | FN | TP |
|---|---:|---:|---:|---:|
| Dummy, relevés | 177 026 | 0 | 5 037 | 0 |
| HGB, relevés | 176 262 | 764 | 4 940 | 97 |
| Dummy, masses | 4 559,835654 | 0 | 120,164346 | 0 |
| HGB, masses | 4 541,030288 | 18,805366 | 118,914267 | 1,250080 |

Le Dummy produit constamment 0,02807742599882113. Le classement du HGB améliore l’AP pondérée de 0,087296 point absolu, mais ses deux pertes probabilistes sont supérieures. Son score médian vaut 0,011467, le percentile 95 vaut 0,100538 et le percentile 99 vaut 0,290718. Parmi les scores exactement égaux à 1, les 143 relevés sont négatifs. Parmi les 6 174 scores égaux à 0, trois sont positifs. Ces erreurs extrêmes pèsent lourd en log loss (bornage numérique de scikit-learn). La cause de cette saturation reste à vérifier. Le seuil descriptif 0,5 laisse 4 940 points positifs sans alerte. Aucune décision de déploiement ou de gel.

### Ressources observées

CPU i5-6300U, deux threads OpenMP et un par moteur OpenBLAS, Python 3.11.9 et scikit-learn 1.9.1. Le chargement a duré 264,72 s avec des tests publics en parallèle sur une partie de la lecture. Chaque matrice a 105 colonnes. Train-fit occupe 619 915 800 octets et le holdout 152 932 920 octets pour X seul. Le maximum du jeu de travail Windows du processus a atteint 1 247 637 504 octets. Les temps de fit et de prédiction par lot sont respectivement 0,0597 et 0,0091 s pour Dummy, 57,98 et 2,46 s pour HGB. Le manifeste de l’exécution réussie indique 328,49 s hors création des figures et hors premier arrêt. Ces valeurs décrivent cette machine.
