# Architecture finale

Cette page donne la vue d'ensemble. Les diagrammes détaillés sont comparés au code par des tests : [diagrammes de conception](../architecture/uml.md) et [agent](../architecture/agent.md).

## Composants

```mermaid
flowchart LR
  U["Navigateur<br/>JavaScript simple"] -->|HTTP local| S["Serveur Python<br/>127.0.0.1"]
  S --> M["Modèles vérifiés<br/>pannes, photo, flotte"]
  S --> R["Manuels et documents<br/>recherche avec page"]
  S --> D["Aide à la décision<br/>impact, orientation, planning, stocks"]
  S --> A["Agent facultatif<br/>LangGraph"]
  A --> M & R & D
  S --> B[("SQLite<br/>comptes, décisions, journal")]
  S --> Q["Suivi<br/>qualité, dérive, temps de réponse"]
  G["Registre SHA-256"] --> M
```

## Parcours métier

```mermaid
flowchart TD
  X["Six mesures"] --> P["Prédiction ou abstention"]
  P --> E["Explication et simulation"]
  P --> F["Photo facultative<br/>résultat séparé"]
  P --> C["Manuels cités"]
  E & F & C --> I["Impact et orientation"]
  I --> O["Proposition<br/>par une personne connectée"]
  O --> V{"Décision<br/>d'une autre personne"}
  V -->|Refus motivé| H["Historique et rapport"]
  V -->|Approbation| T["Ordre de travail"]
  T --> L["Planning, stocks, conflits"] --> H
```

## Déploiement

```mermaid
flowchart TB
  subgraph PC["Un seul ordinateur"]
    subgraph W["Windows"]
      L["start_dashboard.ps1<br/>Python 3.11.9 verrouillé"]
    end
    subgraph K["Docker, au choix"]
      N["Conteneur sans droits<br/>système en lecture seule"]
    end
    DA[("data/<br/>modèles et index, hors Git")]
    L --> DA
    N -->|lecture seule| DA
    N --> VO[("Volume records")]
  end
```

## Choix à défendre

| Choix | Raison |
|---|---|
| Trois jeux jamais fusionnés | Aucune machine commune |
| Modèles chargés par empreinte | Un fichier changé ne peut pas répondre |
| Agent sans outil d'approbation | La décision reste humaine, même en cas d'injection |
| SQLite et bibliothèque standard | Suffisant pour un poste, peu de dépendances à surveiller |
| Environnements Python séparés | Le verrou principal est gelé avec les modèles |
| Autorisations dans le serveur | Une page modifiée ne donne aucun droit |

## Où lire le détail

| Sujet | Document |
|---|---|
| Séquences, classes, tables, états | [uml.md](../architecture/uml.md) |
| Pipelines AI4I, photo et SCANIA | [platform.md](../architecture/platform.md) |
| API | [Routes](../../dashboard/README.md#local-api) |
| MLflow et suivi | [mlops.md](../architecture/mlops.md) |
| Fiches des modèles | [model_cards.md](../modeling/model_cards.md) |
| Jeux de données | [usage_matrix.md](../datasets/usage_matrix.md) |
