# H1 — Vérification du composant d'inférence AI4I

FROZEN_ACADEMIC_INFERENCE_COMPONENT_TEST_PENDING

Composant au commit f89cadce872491a6fc076fd252e4421e26939b5b, à partir de
50b8c59. [Guide d'installation et contrat JSON](ai4i_h1_inference.md).
Le statut complémentaire de H1 ne modifie ni le statut du binaire B ni le gel F.
G2 reste bloquée en attente des approbations. Aucun accès aux observations,
étiquettes ou fichiers de Test. Aucun entraînement, nouvelle calibration ou réglage.

## Construction et portabilité

L'outil package_inference exécute le contrôle de provenance de G1 sur les preuves
autorisées, puis embarque le binaire et le manifeste F inchangés. Il extrait les
fonctions de probabilité, diagnostics, décision et validation TreeSHAP par lecture
de leur source. Les petits espaces de noms générés ne fournissent que les constantes
et fonctions nécessaires. Les lecteurs expérimentaux ne font pas partie du ZIP.
Le runtime agrège les probabilités des arbres en ordre historique en un passage.
La disposition mémoire de la matrice de scores est choisie pour que le calcul
de dispersion ait le même ordre de réduction en lot et à l'unité.

Le ZIP comprend dix fichiers. Le modèle, le manifeste officiel, le guide, les deux
listes de dépendances et quatre fichiers Python sont liés par integrity.json.
Les empreintes de transfert doivent provenir d'une source de confiance indépendante.
Le modèle joblib reste un objet sensible à ne désérialiser qu'après authentification.
Les références aux archives dans le manifeste historique n'exigent aucun accès aux archives.

| Élément | SHA-256 |
|---|---|
| Binaire, 1 100 656 octets | d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a |
| Manifeste F | 8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46 |
| ZIP, 1 105 426 octets | 80538907dc02fdfd0d4d4c32947ccff12f09b74ce8a3355a656fc1f1b4a31e8e |
| integrity.json | 994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585 |
| build.json local | 5a530e020ac1329f82d29d8f5ccd740cbd15118d9393713185899b23ed7d6b84 |

Seule la construction h1_20261215T043621530647Z est retenue. La première copie
de travail reste locale. Le test isolé a montré que joblib 1.6.0 importe
cloudpickle 3.1.3 même sans SHAP. Cette distribution déjà verrouillée a été
rattachée au profil de base. Un test vérifie la fermeture des dépendances
transitives des deux listes contre uv.lock.

Le cache uv local incomplet n'a pas permis une installation neuve hors ligne.
Une extraction temporaire et deux exécutions CPython -I -S avec uniquement les
fichiers des distributions installées correspondant aux listes épinglées ont
validé la CLI de base (10 distributions), puis la CLI avec explication (18).
Les deux ont produit les mêmes scores pour la démonstration du guide. Aucun
téléchargement, aucune installation sur une seconde machine. Prévoir les roues
compatibles ou l'accès à un index sur la machine de destination.

## Reproduction locale par le responsable des archives

Depuis la racine du dépôt, dans l'environnement verrouillé

```powershell
uv run --locked --group plots --group explain python -m src.prediction.ai4i.package_inference
uv run --locked --group plots --group explain python -m src.prediction.ai4i.verify_inference 80538907dc02fdfd0d4d4c32947ccff12f09b74ce8a3355a656fc1f1b4a31e8e h1_20261215T043621530647Z
uv run --locked --group plots --group explain python -m pytest -q
```

La première commande crée un nouveau dossier local. La seconde contrôle la copie
identifiée dans ce rapport. Pour une nouvelle construction, vérifier les empreintes
et sélectionner le dossier correspondant. Les données individuelles de la preuve
de parité restent locales. Ne transférer que le ZIP vérifié.

La suite complète a réussi en 72,78 s, avec 339 succès (302 historiques et 37 H1)
et trois avertissements SHAP de dépréciation future dans les couleurs Matplotlib.

## Parité sur Validation

Le vérificateur authentifie les sources et aligne les archives B et C/D par UDI
et classe. Le processus isolé reçoit uniquement les six champs autorisés par
l'entrée standard. Il extrait le ZIP authentifié dans un dossier temporaire et
interdit l'ouverture des CSV et des dossiers de données et rapports pendant
l'inférence. L'ordre des lignes est conservé. L'égalité des objets Python a été
contrôlée pour les 1 497 réponses individuelles expliquées et le lot complet,
ainsi que pour les champs prédictifs avec et sans explication.

| Mesure | Écart absolu maximal ou concordance |
|---|---:|
| RF brut, Sigmoid, entropie, distance | 0 |
| Dispersion population | 8,881784197001252 × 10⁻¹⁶ |
| Classes binaires | 1 497 / 1 497 |
| Décisions sélectives | 1 497 / 1 497 |
| Contributions TreeSHAP, 11 976 valeurs | 0 |
| Référence TreeSHAP | 0 |
| Résidu d'additivité RF | 3,2751579226442118 × 10⁻¹⁵ |

Tolérances absolues 1e-12 pour les scores et 1e-8 pour SHAP, relatives nulles.
L'écart de dispersion est compatible avec un changement de l'ordre des opérations
flottantes. Aucun dépassement de support signalé sur ce lot. Vérification de
fidélité uniquement, sans mesure indépendante de généralisation.
SHA-256 de parity_20261215T043641254136Z.json
`51b72c5586c1567d8321cc73d71f701127d2a3fde56838ad5f348ff7cfe86c47`.

## Performances descriptives

Windows, Intel Core i5-6300U 2,40 GHz, 2 cœurs, 4 processeurs logiques, 25 644 593 152
octets de RAM visibles. CPython 3.11.9, CPU seul. La mesure initiale du contrôle
de parité a coïncidé avec d'autres tests. Son temps individuel sans SHAP a atteint
173,71 ms. Nous avons donc rejoué séparément la partie chronométrée du même
worker sur les six mesures Validation authentifiées, sans suite concurrente.
Le code chronométré et les résultats sont conservés dans timing_20261215T044044251367Z.json
(SHA-256 `e3018021f5cd3aa30ea32b4cea6b53dad91dbc4bc322e75e7bdcbc95cfd42cea`).

| Opération | Mesure | Temps |
|---|---|---:|
| Constructeur, intégrité et désérialisation après imports | 1 appel | 154,29 ms |
| Unitaire après échauffement | médiane de 20 | 43,56 ms |
| Première demande SHAP avec import et initialisation | 1 appel | 3 322,24 ms |
| Unitaire avec explication après initialisation | médiane de 20 | 50,80 ms |
| Lot de 1 497 sans explication | médiane de 5 | 99,55 ms |
| Lot de 1 497 avec explications | médiane de 3 | 8 834,65 ms |

Chronomètre perf_counter, première ligne pour les appels unitaires. Les durées
incluent la construction des objets de sortie, hors lancement de Python, extraction
et encodage JSON final. Une application devrait conserver une instance chargée,
privilégier les lots et demander SHAP au besoin. Pas de garantie de latence,
d'exactitude industrielle ni d'efficacité humaine. Les limites et le projet de
présentation indépendante des sources sont détaillés dans le guide.
