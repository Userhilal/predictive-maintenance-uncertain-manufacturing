# Lancer Maintenance Lab avec Docker

Docker est une seconde façon de lancer l'application. Le [guide Windows](../../dashboard/README.md) reste la référence.

## Démarrer

Il faut Docker Desktop. Depuis la racine du dépôt :

```powershell
docker compose up --build
```

Ouvrez http://127.0.0.1:8765/. `Ctrl+C` arrête l'application. Les enregistrements sont gardés dans le volume `records`.

La première construction prend environ 8 minutes et l'image pèse 1,3 Go. Ensuite, `docker compose up` suffit.

Le conteneur limite BLAS et OpenMP à deux threads par défaut. `MAINTENANCE_LAB_THREADS` permet d’adapter ce plafond. Le contrôle Compose confirme que le serveur HTTP répond. `GET /api/readiness` indique séparément si les six modules locaux sont chargés, avec un code 503 si certains manquent.

**Pour analyser les photos,** le conteneur doit voir les poids publics CLIP du cache Hugging Face de votre compte. Sans eux, l'application le dit au démarrage et le reste fonctionne :

```powershell
docker compose -f compose.yaml -f compose.pictures.yaml up
```

Pour un autre port :

```powershell
$env:MAINTENANCE_LAB_PORT = "8790"; docker compose up
```

Pour ajouter les images de référence et le modèle binaire H1 :

```powershell
$env:MAINTENANCE_LAB_OPTIONS = "--vision-archive data/raw/industrial_fault_images.zip --ai4i-package data/external/ai4i_h1_dashboard --ai4i-integrity-sha256 994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585"; docker compose up
```

Créer un compte, pendant que l'application tourne. Le mot de passe est demandé, jamais écrit dans la commande :

```powershell
docker compose exec maintenance-lab agent_env/.venv/bin/python -m src.store VOTRE_NOM --role approver --database /app/state/maintenance.sqlite3
```

## Ce que contient l'image

| Élément | Où il se trouve |
|---|---|
| Code, règles et preuves publiées | Dans l'image, par une liste d'autorisation (`.dockerignore`) |
| Python 3.11.9, agent, lecture de PDF, Tesseract français et anglais | Dans l'image, avec les versions verrouillées de `agent_env` |
| Modèles, index et données | **Jamais dans l'image.** Le dossier `data/` est monté en lecture seule |
| Comptes, décisions et documents importés | Volume `records`, séparé de la base utilisée sous Windows |

Sauvegarder les enregistrements du conteneur, dans son volume :

```powershell
docker compose exec maintenance-lab agent_env/.venv/bin/python -m src.backup create --database /app/state/maintenance.sqlite3 --folder /app/state/backups
```

Un modèle absent est annoncé comme sous Windows. Une empreinte différente arrête le démarrage.

## Protections

- Le port est publié sur `127.0.0.1` seulement. L'application refuse aussi toute autre adresse.
- Le conteneur tourne sans droits administrateur, avec un système de fichiers en lecture seule et sans privilège Linux.
- Aucune clé n'est transmise. L'agent suit donc ses règles, sans modèle de langage. MLflow n'est pas inclus.

## Vérifié le 2026-12-22

Sur Docker Desktop, avec un volume d'essai séparé :

- page servie, et adresse étrangère refusée (403) ;
- modèle H1 authentifié et utilisé. Les quatre autres modèles n'étaient pas encore sur ce poste : ils ont été annoncés absents ;
- page numérisée lue par Tesseract, refus d'approuver son propre document (403), puis citation à la page ;
- écriture dans `data/` refusée, exécution sans droits administrateur ;
- compte créé avec la commande ci-dessus, arrêt propre en moins de deux secondes.

## Vérifié le 2026-12-23, avec les quatre modèles

Image construite depuis la branche finale et lancée avec un volume d'essai. Preuve : [docker.json](../finalisation/preuves/docker.json).

| Contrôle | Résultat |
|---|---|
| Modèles authentifiés | 4 sur 4, avec `compose.pictures.yaml` |
| Diagnostics comparés à Windows, à 1e-9 près | 6 identiques sur 6 |
| Photos comparées à Windows, à 1e-4 près | 4 identiques sur 4 |
| Flotte, manuels, agent par règles | Réponses correctes, pages 113 et 63 citées |
| Hôte étranger, écriture dans `data/` | Refusés |
| Utilisateur du conteneur | 10001, sans droits administrateur |
| Sauvegarde dans le conteneur | Créée et restaurée à blanc |
| Redémarrage | 12,7 s. Compte, ressource et journal retrouvés |
| Mémoire, sans analyse de photo | Environ 200 Mo |

La première photo a demandé 33 secondes, le temps de lire les poids, puis 4 à 9 secondes chacune, sur un poste qui manquait de mémoire.

**Limite :** le conteneur convient à une démonstration locale. Ce n'est pas un déploiement industriel.
