# AI4I H1 • ai4i-rf-sigmoid-v1.0.0

FROZEN_ACADEMIC_INFERENCE_COMPONENT_TEST_PENDING

## Transfert privé sous Windows

Transférer uniquement le ZIP par un canal de confiance. Obtenir séparément les deux
SHA-256 (ZIP et integrity.json) du rapport de construction authentifié. Ne jamais
exécuter du code ni charger un joblib provenant d'une archive non authentifiée.
Le manifeste d'intégrité seul ne garantit pas l'identité de son auteur.

Depuis le dossier du ZIP avec uv disponible, utiliser PowerShell. Choisir des
répertoires neufs. L'environnement doit rester en dehors du dossier décompressé.

```powershell
$zip = 'ai4i-rf-sigmoid-v1.0.0-h1.zip'
$expected = Read-Host 'SHA-256 ZIP de confiance'
$pin = Read-Host 'SHA-256 integrity.json de confiance'
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw 'ZIP modifié' }
if ((Test-Path ai4i-h1) -or (Test-Path h1-env)) { throw 'Répertoire déjà présent' }
Expand-Archive -LiteralPath $zip -DestinationPath ai4i-h1
if ((Get-FileHash ai4i-h1/integrity.json).Hash -ne $pin) { throw 'Manifeste modifié' }
$pin = $pin.ToLowerInvariant()
uv venv --python 3.11.9 h1-env
$python = (Resolve-Path h1-env/Scripts/python.exe).Path
Set-Location ai4i-h1
uv pip install --python $python -r requirements.txt
& $python -B -m ai4i_inference --sha256 $pin L 300 310 1540 40 108
```

L'exemple est un contrôle de démonstration aux moyennes Train arrondies et de type L,
sans étiquette ni statut d'observation réelle. L'ordre est type, air, processus,
vitesse, couple, usure. Pour activer les explications dans le même environnement

```powershell
uv pip install --python $python -r requirements-explain.txt
& $python -B -m ai4i_inference --sha256 $pin --explain L 300 310 1540 40 108
```

Les distributions Python ne sont pas incluses. Prévoir leur disponibilité en cache,
sur un index autorisé ou dans un dépôt de roues compatible. Versions épinglées pour
CPython 3.11.9 et l'environnement Windows x64 de référence. Ne pas substituer une
version différente en cas d'incompatibilité. Le module ne contacte aucun service.

## Interface Python

Ajouter le dossier extrait au chemin de modules de l'application ou lancer Python
depuis celui-ci. Conserver le dossier intact. Exemple dans une session Python

```python
from ai4i_inference import Predictor
from pathlib import Path
import json
pin = input("SHA-256 integrity.json de confiance ").strip().lower()
model = Predictor(Path.cwd(), pin)
row = dict(product_type="L", air_temperature_K=300, process_temperature_K=310,
           rotational_speed_rpm=1540, torque_Nm=40, tool_wear_min=108)
print(json.dumps(model.predict(row), allow_nan=False))
results = model.predict_batch([row, row], explain=True)
```

Conserver une instance par processus. Le constructeur contrôle l'inventaire, les
empreintes, les versions et le contrat avant utilisation. Seuls les octets authentifiés
sont désérialisés. Le manifeste officiel contient déjà les paramètres et les bornes
Train. Les références historiques y sont informatives. Aucun dataset, CSV, dépôt Git
ou dossier d'expérience n'est requis. L'explicateur est initialisé au premier appel
avec explain=True puis réutilisé. Prévoir davantage de mémoire pour les lots
(matrice de 200 scores par ligne). Aucun accès à des partitions par cette interface.

## Entrée et validation

Un dictionnaire ou un lot non vide de dictionnaires ordonnés. product_type est une
chaîne H, L ou M. Les cinq autres champs de l'exemple sont des nombres JSON finis
en K, K, tr/min, Nm et minutes. Températures, vitesse et couple strictement positifs,
usure positive ou nulle. udi est un entier positif facultatif réservé à la traçabilité.
Aucun champ supplémentaire. Aucune conversion de chaîne numérique dans l'API,
aucun booléen, aucune imputation, saturation ou correction. Les valeurs physiques
ne sont pas arrondies à la résolution du benchmark. Une ligne invalide rejette
le lot entier avant prédiction (ValueError, index à partir de zéro).

Encodage int64 H, L, M puis cinq z-scores float64 dans l'ordre indiqué, par
soustraction de la moyenne et division par l'écart-type population Train.
Les dépassements des bornes marginales Train et de l'écart processus − air
[7,6 ; 12,1] K génèrent des avertissements sans changer la règle. Ils ne détectent
pas toutes les combinaisons atypiques.

## Sortie JSON par ligne, ordre du lot conservé

| Champ | Type et interprétation |
|---|---|
| source, target | Chaînes AI4I, Machine failure = 1, classification instantanée du benchmark |
| model_version, status | Chaînes de version et de statut académique |
| udi | Entier facultatif recopié uniquement si fourni |
| raw_rf_score | Nombre [0,1], moyenne des 200 scores bruts de classe 1 |
| calibrated_failure_probability | Nombre [0,1], expit(8.502521599874305 × score brut − 5.964236375404795) |
| binary_prediction, decision_threshold | Entier 0 ou 1, seuil numérique inclusif 0,16 |
| normalized_entropy | Nombre, entropie binaire normalisée en base 2 |
| tree_dispersion | Nombre, écart-type population des scores individuels bruts |
| distance_to_threshold, review_boundary | Nombres, distance absolue à 0,16 et frontière 0,15076093003084715 |
| selective_decision | Chaîne REVIEW si distance ≤ frontière, sinon ALERT si classe 1, sinon NORMAL |
| input_validation_status | Chaîne VALID pour toute ligne acceptée |
| support_warnings | Liste de chaînes, noms des champs hors plage ou thermal_gap_K |
| technical_confirmation_recommended | Booléen vrai pour tout ALERT, indication de confirmation avant intervention coûteuse |
| explanation | Objet facultatif TreeSHAP, défini ci-dessous |

À part les mesures physiques et la métadonnée, les scores et distances sont sans
unité. REVIEW reste en attente. La confirmation technique est une précaution
distincte, sans suppression d'alerte ni hypothèse sur l'efficacité humaine.

TreeExplainer 0.51.0 utilise tree_path_dependent, model_output raw et la référence
interne des arbres. output et positive_class identifient le score RF de classe 1.
reference est la base scalaire. contributions associe les huit noms à leurs
effets signés. physical_values reproduit les six champs physiques et catégoriels.
increasing et decreasing donnent au plus trois noms par signe, par amplitude
décroissante. additivity_error est le résidu absolu de la somme avec la référence
(tolérance 1e-8, rtol nul). Ces contributions ne s'additionnent pas sur la probabilité
Sigmoid. Elles n'établissent aucune causalité ou réparation.

## Intégration et limites

Le tableau de bord proposé pourra afficher cette sortie avec son contexte propre,
sans fusionner probabilités, identités ou observations de sources indépendantes.
Le benchmark synthétique ne démontre ni horizon de panne ni validité industrielle.
Les indicateurs ne décomposent pas exactement les incertitudes. La vitesse est
sensible aux variations de mesure, les fausses alertes élevées peuvent échapper
à la revue et les pannes manquées restent possibles. Évaluation finale en attente.
