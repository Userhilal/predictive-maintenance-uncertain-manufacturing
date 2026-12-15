# AI4I v1 — Contrôle après clonage

## Représentation des fichiers

La révision edd0742 mélangeait des fichiers extraits en CRLF et des fichiers
créés en LF. Git conserve les blobs texte en LF. Le gel v1 porte sur les octets
du répertoire de travail. Une extraction uniforme LF fait diverger 16 empreintes,
une extraction uniforme CRLF en fait diverger 21. Le dernier fichier est vide.

[L'inventaire](ai4i_v1_checkout.json) donne pour chaque chemin la référence,
le SHA-256 local initial, le SHA-256 et l'identifiant du blob Git, les fins de
ligne constatées, les attributs initiaux et la sortie attendue. Les 38 lignes F
couvrent file_sha256 et uv.lock. Les 12 lignes related couvrent le manifeste,
les configurations et les références supplémentaires E, G1 et H1. Les chemins
sont relatifs au dépôt. Les lignes F dont local_eol vaut crlf forment le premier
ensemble de divergences, celles dont local_eol vaut lf forment le second.

Les attributs text eol=crlf ou text eol=lf ciblent chaque chemin concerné.
Les règles préexistantes des sous-dossiers restent en vigueur. Le fichier vide
reste vide. Aucune conversion dans le contrôle SHA-256. Le script vérifie à la
fois les blobs de HEAD, les attributs effectifs et les fichiers réellement lus.
Dans un ancien clone, Git ne réécrit pas nécessairement les fichiers déjà présents
après un changement d'attributs. Utiliser un clone propre pour contrôler la
restauration. Ne jamais réécrire les empreintes pour faire passer une divergence.

## Profil public

Depuis la racine d'un clone propre avec Python 3.11.9

```text
python scripts/check_ai4i_v1_checkout.py
uv run --locked --python 3.11.9 --group plots python -m scripts.run_ai4i_profiles public
```

La première commande utilise la bibliothèque standard et Git uniquement.
La seconde sélectionne explicitement les tests logiciels et ceux de l'intégrité
publique. Elle interdit les ouvertures sous data et reports. Le test de contrat G1
injecte les statistiques numériques du manifeste officiel authentifié. La fonction
de production conserve ses vérifications Stage 6. Les tests de substitution
concurrente utilisent des octets factices et un désérialiseur de contrôle.
Les profils échouent si un test sélectionné est ignoré.

Pour reproduire le contrôle des fins de ligne, créer pour chaque mode true,
false et input un répertoire temporaire neuf avec git clone --no-checkout
--no-local, y définir git config core.autocrlf MODE, puis faire git checkout
--detach REVISION et lancer le script de contrôle. Ne rien recopier dans le clone.
La CI publique exécute les contrôles sur les extractions natives Windows et Ubuntu.

## Profil propriétaire et conservation des preuves

Sur la machine autorisée avec les preuves d'origine et l'historique Git complet

```text
uv run --locked --group plots --group explain python -m src.prediction.ai4i.frozen_v1
uv run --locked --group plots --group explain python -m scripts.run_ai4i_profiles owner
```

La première commande est le point d'entrée de vérification et de chargement v1
à privilégier désormais. frozen_v1.verify() contrôle la liste fermée du gel et
les preuves privées A–E sans chercher les nouveaux Markdown. Le document officiel
authentifié fixe les champs statiques. frozen_v1.load_candidate() contrôle les
octets une seule fois pour la désérialisation et transmet ce même instantané
à joblib en mémoire. Aucun chargement depuis un chemin fourni en argument.
Pas de prédiction, de nouvelle sélection ni de nouvelle autorisation.

Les modules historiques gelés restent inchangés pour préserver leur provenance.
L'ancien chargeur candidate_model.load_candidate rouvre toujours son chemin et
l'ancienne reconstruction academic_freeze.manifest découvre les documents par
motif. Les chemins historiques qui les appellent, dont les contrôles de répétition
F, G1 et le constructeur H1, restent des références de reproduction sur les
révisions et fichiers de confiance d'origine. Ne pas les employer comme nouveau
chargeur. L'inférence portable H1 vérifiait déjà les octets en mémoire. Aucune
migration du manifeste, du package, des politiques ou du registre G2.

Le second profil exécute toute la suite, y compris les contrôles privés des
empreintes, les comparaisons de Validation et les preuves expérimentales locales.
Ces contrôles ne sont pas remplacés par les tests logiciels publics. Aucune
donnée privée ne doit être ajoutée au dépôt pour la CI. Le contrôle historique
de certaines dépendances lit des objets d'anciens commits par identifiant.
Préserver ces commits dans l'historique du projet lors de l'intégration.
G2 reste BLOCKED_PENDING_REQUIRED_APPROVAL.
