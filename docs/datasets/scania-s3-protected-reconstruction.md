# SCANIA S3 — Reconstruction interne à 48 unités

## Portée et décision

La cible interne approuvée mesure le risque de première réparation enregistrée de Component X dans les 48 unités de temps relatives suivant un relevé. Le statut local est `S3_INTERNAL_BINARY_48_VERIFIED`. La classe 0 officielle ne documente pas le traitement de tous les suivis courts censurés. L’équivalence entre cohortes reste `BLOCKED_TASK_TARGET_MISMATCH`. Aucune classe officielle n’est regroupée. Aucune hypothèse en heures ni en nombre de relevés n’est faite.

Les règles viennent du [protocole historique](scania-horizon48-protocol.md), du [manifeste groupé](scania-training-manifest-policy.md) et de la décision S2. Le challenge IDA 2024, p. 2–3, et la description Component X, §3.2.2, p. 6, distinguent le suivi Train de la coupure aléatoire terminale officielle. La suggestion héritée de réglage sur Validation dans `pending_modeling_work` est dépassée. Le rapport d’acceptation S3 limite Validation au contrôle structurel. Test reste verrouillé.

## Guide de reproduction

Prérequis dans la racine du dépôt avec Python 3.11.9, Git et, pour les tests, l’environnement verrouillé du projet. La reconstruction ne requiert que la bibliothèque standard et Git. Utiliser une copie locale stable, sans autre processus écrivant les sources ou les sorties.

- Conserver `data/processed/scania_audit.json` et `data/external/S1_2_20261215T134330439041Z/inventory.json` aux chemins attendus. Leurs SHA-256 sont épinglés dans le lanceur.
- Dans `data/raw/scania/`, seules les six entrées de la liste `NAMES` sont autorisées. Train utilise les relevés, les spécifications et le TTE. Validation utilise les relevés, les spécifications et la colonne identifiant du fichier des classes. Aucun CSV Test, fichier AI4I, ZIP Kaggle ou index Test n’est nécessaire.
- Le lanceur refuse les arguments de chemins. Il compare les empreintes des CSV aux deux preuves et les tailles à S1.2 avant et après traitement. Il refuse les chemins indirects, les liens physiques multiples et les jonctions. Le contrôle des ouvertures Python complète cette liste. Il suppose un système local de confiance et ne protège pas contre un administrateur modifiant les fichiers en cours d’exécution.
- Ne pas lancer les points d’entrée historiques qui parcourent toutes les cohortes. Les outils doivent être exécutés en processus séparés car leurs contrôles d’ouverture restent actifs jusqu’à la sortie.

Pour contrôler un dossier existant, utiliser la date UTC de l’exécution et l’empreinte de confiance reçue séparément. Le vérificateur contrôle les noms, les octets du code et des sorties, les sources, le diagnostic et le contrat. Il ne reconstruit pas les CSV.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -E -s src/preprocessing/verify_scania_s3.py 20261215T141631775847Z f9d2f5e4a311d75fa68a1bfb2af020d294825be7a6a123bad2e98cfbb8fbd11d
```

Pour une nouvelle reconstruction autorisée, exécuter uniquement la commande suivante. Le chemin local et le SHA-256 du nouveau manifeste sont affichés. Conserver cette empreinte séparément.

```powershell
& $py -B -E -s src/preprocessing/scania_s3.py
```

Chaque exécution crée un dossier exclusif `data/processed/scania_s3_v1/<UTC>/` ignoré par Git. Le répertoire `training/` contient le manifeste des relevés et son rapport. La racine contient les deux index, le rapport de préparation, les deux audits, le profil, sa revue, le contrat, le rapport d’acceptation et le manifeste de récupération. Sans manifeste authentifié et vérification réussie, considérer la sortie comme incomplète et conserver le dossier pour diagnostic. Ne jamais écraser ni compléter manuellement un résultat. Les durées et l’horodatage rendent le manifeste propre à chaque exécution. Les attributs Git fixent les fins de ligne des huit modules dont les octets sont référencés.

## Règles temporelles et preuves reconstruites

Pour chaque relevé existant de temps t, D est la différence décimale entre le terme du suivi et t. D doit être strictement positif. Avec réparation, D ≤ 48 donne 1 et D > 48 donne 0. Avec censure, D ≥ 48 donne 0 et D < 48 donne UNKNOWN avec champ cible vide. Le manifeste garde tous les relevés. La supervision exclut les UNKNOWN.

Le sel historique `scania-v2-vehicle-internal-split-v1` et la fonction `vehicle_partition` sont réutilisés. Le SHA-256 du sel, du séparateur vertical et de l’identifiant en UTF-8 détermine le groupe. Les huit premiers octets interprétés en entier non signé, ordre big-endian, donnent le holdout si leur reste modulo 5 vaut zéro. La vérification indépendante des lignes recalcule le délai, la cible et l’affectation, puis contrôle la disjonction des véhicules.

| Groupe | Véhicules | Relevés | Positifs | Négatifs observables | UNKNOWN | Connus |
|---|---:|---:|---:|---:|---:|---:|
| Train-fit | 18 869 | 900 287 | 20 721 | 717 274 | 162 292 | 737 995 |
| Holdout | 4 681 | 222 165 | 5 037 | 177 026 | 40 102 | 182 063 |
| Total | 23 550 | 1 122 452 | 25 758 | 894 300 | 202 394 | 920 058 |

Les deux index conservent l’ordre source et le temps textuel original. Les écarts utilisent uniquement le relevé précédent du même véhicule. Validation compte 196 227 relevés de 5 046 véhicules, sans intersection avec Train. Aucun intervalle non positif ni relevé Train au terme ou après. Les 2 272 véhicules avec réparation représentent 105 852 relevés et les 21 278 censurés 1 016 600 relevés.

| D exact | 0 | 6 | 12 | 24 | 48 |
|---|---:|---:|---:|---:|---:|
| Réparation | 0 | 91 | 87 | 99 | 108 |
| Censure | 0 | 752 | 758 | 823 | 821 |

Ces dénombrements ne définissent aucune borne multiclasse. La restriction aux issues observables peut induire un biais de sélection si les durées de suivi sont informatives.

## Caractéristiques

Les 105 colonnes numériques du relevé courant doivent correspondre exactement à la liste ordonnée `source_sensor_column_names_in_original_order`. Une cellule vide reste manquante, une valeur observée doit être numérique finie. Aucun remplacement, mise à l’échelle, écrêtage ou retrait de colonne. Les spécifications statiques, le temps, les identifiants, le groupe, le numéro de ligne, le statut, la cible, le terme, le délai et toute connaissance future sont exclus. Le temps sert à l’indexation. Aucun contrat LSTM n’est créé.

Le profil utilise uniquement les 737 995 points Train-fit à cible connue. Les moments sont accumulés séquentiellement, avec écart-type population des valeurs observées. Les 77 263 458 cellules observées et 226 017 manquantes donnent 0,291674 % de valeurs manquantes. Aucune colonne constante, entièrement manquante ou à au moins 1 % de valeurs manquantes. Les 95 alertes d’amplitude sont descriptives.

Les [effectifs historiques](scania-training-manifest-results-2026-11-21.md), les quinze dénombrements des valeurs manquantes les plus fréquentes et les huit extrêmes du [compte rendu de qualité](scania-sensor-quality-results-2026-11-21.md) concordent à la précision publiée. Les distances comparées sont celles déjà arrondies à trois décimales par la fonction historique. Les anciens fichiers dérivés absents ne permettent pas d’attester leur identité binaire ou tous leurs moments en pleine précision.

## Évaluation future, sans expérience en S3

Pour chaque véhicule avec m > 0 instants admissibles, pondérer chaque point par 1/m pour l’Average Precision principale calculée sur les scores regroupés. Rapporter aussi le résultat non pondéré et les véhicules sans point admissible. La pondération d’apprentissage reste à décider. Pour une coupure unique, prédéfinir une sélection reproductible parmi les relevés observés avant consultation de la cible. Conserver les mêmes instants pour tous les modèles. Compter les coupures UNKNOWN séparément sans les remplacer. Pour les futures incertitudes statistiques, rééchantillonner les véhicules entiers avec indices appariés. Aucune coupure, prédiction ou mesure de performance créée ici.

## Vérifications logicielles

Les tests S3 sont indépendants des données privées. Le profil public historique AI4I est distinct. Le profil propriétaire complet requiert les preuves locales.

```powershell
& $py -B -m pytest tests/preprocessing/test_scania_s3.py -q -p no:cacheprovider
& $py -B -m scripts.run_ai4i_profiles public
& $py -B scripts/check_ai4i_v1_checkout.py
& $py -B -m scripts.run_ai4i_profiles owner
```

Sur le Core i5-6300U, le processus de reconstruction a pris 1 317,02 s au chronomètre externe, avec d’autres tests exécutés en parallèle. Les douze sorties occupent 121 969 736 octets. Les temps cumulés du manifeste sont en secondes depuis le départ. Aucun pic mémoire complet n’a été instrumenté. Ces observations locales ne garantissent pas une latence de production.
