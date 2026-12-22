# Lancer Maintenance Lab avec Docker

Docker est une seconde façon de lancer l'application. Le [guide Windows](../../dashboard/README.md) reste la référence.

## Démarrer

Il faut Docker Desktop. Depuis la racine du dépôt :

```powershell
docker compose up --build
```

Ouvrez http://127.0.0.1:8765/. `Ctrl+C` arrête l'application. Les enregistrements sont gardés dans le volume `records`.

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

**Limite :** le conteneur convient à une démonstration locale. Ce n'est pas un déploiement industriel.
