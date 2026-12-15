# AI4I — Préparation G1 du 15 décembre 2026

**BLOCKED_PENDING_REQUIRED_APPROVAL**. [Audit des conditions et autorités](ai4i_step513_task_g1_release.md).
G1 terminée sur la branche feat/ai4i-step513-explainability, issue de 4cba65d.
Aucun changement de protocole, de modèle, de partition, de dépendance ou de politique.
Test est verrouillé. G2 et H n'ont pas démarré.

## Preuves vérifiées

Le contrôle préalable recalcule le manifeste F à partir des preuves historiques,
compare ses octets, les sources de développement, les configurations, les sorties
et les versions verrouillées. Il ne désérialise aucun modèle. Les quatre références
indépendantes fournies sont conformes.

| Objet | SHA-256 |
|---|---|
| ai4i-rf-sigmoid-v1.0.0.json | 8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46 |
| candidate.joblib | d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a |
| ai4i_step513_task_g_protocol.md | 03402a94708fa4919476d0697ceb76ca32525dede2d9267d6bf1c496c21fc6ac |
| ai4i_test_access_policy.json | 9b4b30dd40abf084bd7ded167e4284a9c24f8f779c32066e3293b201b09836ab |
| evaluate_frozen_model.py | 2ebaf1fbb2395e72530b36fd3d481d23131e82d9bb6214af99fd80c6d1a42d60 |
| final_metrics.py | c41226c578e2302250988ce05d24e93c3ce55033f6afa642a164bbe3b99d307e |
| final_reports.py | 2d85a6910f009e746b60f1a8e3d67e98d84b6e747fdbf256941511aa64bc97e0 |
| Archive de scores Validation B | 0f5f7657486ac3abde4d98cb6d4468cfdd0d416f6c4ca39e33be4e9d682504ee |
| Contrôle G1 metrics.json | c173600405c2d01d3a7f22575007b3c1cf0a1db1b5cb6ccb9a2d3883224a07a3 |
| Contrôle G1 provenance.json | 7b824f5e27f986c605db03998987a242cb6d6376f9fff4a25958dba427fcfee9 |

Révision logicielle f2c8d823628054eaa6236af99f8c5681e153a785. Le fichier
.gitattributes local à src/prediction/ai4i impose LF aux trois nouveaux modules
pour préserver ces empreintes sous Windows. Aucun fichier historique concerné.

## Contrôle logiciel sur scores Validation archivés

Exécution locale g1_control_20261215T041804502510Z, étiquette
G1_VALIDATION_SOFTWARE_CONTROL_NOT_FINAL. Aucun réentraînement ou nouveau choix.
Pour reproduire uniquement le contrôle et les suites sur la machine du responsable

```powershell
uv run --locked --group plots --group explain python -m src.prediction.ai4i.evaluate_frozen_model --validation-control
uv run --locked --group plots --group explain python -m pytest tests/prediction/ -q
uv run --locked --group plots --group explain python -m pytest -q
```

Le contrôle a produit un rapport agrégé, les métriques et courbes numériques,
un CSV privé, quatre images PNG vérifiées (PR, ROC, calibration avec effectifs,
matrices) et un manifeste des sept sorties. Le dossier local est ignoré par Git.
Les 1 497 observations, dont 50 pannes, donnent les matrices historiques suivantes.

| Politique | TN | FP | FN | TP | En attente |
|---|---:|---:|---:|---:|---:|
| Binaire, p ≥ 0,16 | 1406 | 41 | 9 | 41 | 0 |
| Automatique hors revue | 1291 | 23 | 0 | 34 | 149 |

Revue prioritaire si abs(p − 0,16) ≤ 0,15076093003084715. Charge observée
de 149 dossiers, dont 16 pannes et 133 cas normaux, sans quota. Le rappel
conditionnel de 1 porte sur 34 pannes conservées. Seules 34/50 sont détectées
automatiquement. Les décisions humaines restent inconnues.

| Contrôle Validation | Valeur | Percentiles 95 % |
|---|---:|---:|
| AP | 0,733577 | 0,631508 – 0,830748 |
| ROC-AUC | 0,983151 | 0,974651 – 0,990298 |
| Brier | 0,016280 | 0,012485 – 0,020361 |
| Log loss | 0,057446 | 0,045164 – 0,070847 |
| Couverture | 0,900468 | 0,885104 – 0,915164 |
| Risque sélectif | 0,017062 | 0,010424 – 0,024464 |
| Détection automatique | 0,68 | 0,54 – 0,80 |
| Rappel conditionnel | 1 | 1 – 1 |
| FN automatiques / pannes | 0 | 0 – 0 |

Les 16 métriques du [protocole G](ai4i_step513_task_g_protocol.md) ont chacune
10 000 réplications valides, zéro invalide. Un seul default_rng(42), tirage
avec remise des indices de classe 0 puis 1 à effectifs constants, commun aux
deux politiques. AP groupée par score ex æquo et ROC avec demi-crédit en cas
d'égalité, comparées aux métriques directes sur 25 tirages logiciels. Quantiles
linéaires 0,025 et 0,975. Point indéfini ou moins de 9 500 valeurs finies
entraîne un intervalle nul au sens JSON null avec motif. Aucun remplacement.
Une seule classe suspend la stratification et les courbes binaires.

Les deux intervalles dégénérés reflètent l'absence de FN automatiques dans les
lignes rééchantillonnées. Le bootstrap ne peut pas créer une erreur absente.
L'échangeabilité dans chaque classe est supposée. Prévalence, apprentissage,
sélection répétée sur Validation et dérive restent hors de ces intervalles.
AI4I est synthétique. La vitesse est sensible aux perturbations étudiées en E,
avec jusqu'à 15 pannes manquées automatiquement selon le scénario et une charge
de 105 à 218 cas. Des fausses alertes élevées échappent à la revue. Aucune
garantie industrielle ou efficacité humaine ne découle de ces contrôles.

Les deux suites ont réussi avec 302 tests chacune (270 historiques et 32 G1),
45,52 s et 44,68 s. Trois avertissements SHAP sur des fonctions de palette
Matplotlib en voie de dépréciation dans chaque suite. Les tests G1 utilisent des
fixtures logicielles, dont un faux lecteur en répertoire temporaire. Ils couvrent
refus avant accès, empreintes, alignement, contrat, modèle sans méthode fit,
conservation des effectifs, métriques indéfinies, répétabilité, intégrité et
exclusion Git, interruptions et seconde tentative. Aucun test du lecteur réel.

## Procédure avant G2

1. Faire examiner le présent audit. Consigner la décision sur les visas historiques,
   l'identité et le mandat de l'autorité de libération. Obtenir l'approbation
   explicite distincte du responsable pour G2 et l'acte de libération formelle.
   Les lier à la version, aux empreintes, à la phase unique, aux références
   originales authentifiées et au registre des tentatives.
2. La présente révision refuse toute référence. RELEASES est vide, la politique
   rejette final_evaluation, le lecteur est absent et la garde CLI reste active.
   Après accord distinct, faire examiner et figer un mécanisme d'accès autorisé
   compatible avec les contrôles historiques. Prévoir une attestation externe
   authentifiée liant la révision finale propre et ses empreintes à l'autorisation.
   Ne jamais utiliser une auto-déclaration CLI ou le mode integrity_audit.
   Vérifier sur doublures, figer les empreintes du lecteur et du code avant accès.
3. Vérifier l'absence de tentative antérieure sur tous les postes et utiliser
   un poste et registre uniques sous garde du responsable. Le verrou local ne
   protège pas d'une copie du dépôt ou d'une suppression administrative.
   La commande proposée ci-dessous est **inopérante en G1 et non exécutée**.
   L'identifiant est réservé à titre illustratif, sans valeur d'approbation.

```powershell
uv run --locked --group plots --group explain python -m src.prediction.ai4i.evaluate_frozen_model --final --release-ref AI4I-G2-v1.0.0-001
```

4. Le processus vérifie la référence et les preuves, réserve exclusivement le
   dossier par candidat, enregistre la décision, puis recharge le binaire vérifié.
   Le futur lecteur doit rester sans accès jusqu'au marqueur 02_open_intent,
   marquer l'ouverture immédiatement, authentifier les octets en une seule lecture,
   contrôler contrat, effectifs, identités et ordre avant notation. Utiliser le
   score RF classe 1 puis Sigmoid. Conserver localement les sorties horodatées
   et leurs empreintes. Seuls les agrégats revus pourront être diffusés.

## Incident ou interruption

Un refus préalable sans réservation laisse une trace de refus si le disque
est disponible. Après réservation, aucune relance automatique, même si le calcul
n'a pas commencé. BEFORE_ACCESS précède toute ouverture, ACCESS_POSSIBLE indique
la fenêtre incertaine après intention, AFTER_OPEN une ouverture confirmée.
Une coupure sans marqueur final impose de conserver tout le dossier et de traiter
une intention sans confirmation comme accès possible. Préserver journaux, octets,
empreintes et erreur, prévenir le responsable et l'autorité de libération.
Ne jamais effacer le verrou ou changer de référence pour relancer. Toute reprise
exige une décision explicite documentée. Après ouverture, envisager seulement
la finalisation à partir des sorties privées déjà authentifiées, sans second
passage. Si les preuves sont insuffisantes, déclarer l'évaluation interrompue.
