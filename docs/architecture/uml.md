# Diagrammes de conception

Ces diagrammes décrivent le code du dépôt. Un test compare les classes, les méthodes, les tables et les états au code.
Les détails techniques sont dans [platform.md](platform.md) et [agent.md](agent.md).

## 1. Cas d'utilisation

Il n'y a que deux rôles : opérateur et approbateur. Un visiteur est une personne non connectée sur le même ordinateur.

```mermaid
flowchart LR
  V["👤 Visiteur"]
  O["👤 Opérateur connecté"]
  A["👤 Approbateur connecté"]
  G["⚙️ Agent de maintenance"]
  subgraph ML["Maintenance Lab"]
    U1(["Diagnostiquer une machine"])
    U2(["Ajouter une photo"])
    U3(["Évaluer l'impact et l'orientation"])
    U4(["Comparer réparer et remplacer"])
    U5(["Suivre un véhicule"])
    U6(["Interroger les documents"])
    U7(["Créer un rapport"])
    U8(["Proposer une intervention"])
    U9(["Planifier et suivre un ordre de travail"])
    U10(["Importer un document"])
    U11(["Approuver ou refuser une proposition"])
    U12(["Approuver ou retirer un document"])
  end
  V --- U1
  V --- U3
  V --- U5
  V --- U6
  V --- U7
  U1 -. "peut inclure" .-> U2
  U3 -. "peut inclure" .-> U4
  O --> V
  O --- U8
  O --- U9
  O --- U10
  A --> O
  A --- U11
  A --- U12
  G -. "au nom de la personne, à sa demande" .- U1
  G -.- U3
  G -.- U6
  G -.- U7
  G -.- U8
```

Une flèche entre deux personnes veut dire « peut faire tout ce que fait l'autre ». L'agent n'a aucun lien avec les deux cas
d'approbation : aucun outil ne le permet.

## 2. Architecture générale

```mermaid
flowchart TB
  N["Navigateur<br/>JavaScript simple"] --> S["Serveur local 127.0.0.1<br/>dashboard/server.py, platform_api.py"]
  S --> IND
  S --> FLO
  S --> DEC
  S --> LIB["Bibliothèque de documents importés<br/>src/rag/library.py, OCR local"]
  S --> AG["Agent facultatif<br/>src/agent"]
  AG --> IND
  AG --> FLO
  AG --> DEC
  AG --> LIB
  subgraph IND["Équipements industriels"]
    MO["Types de panne<br/>ModePredictor"]
    VI["Photo<br/>DefectInspector"]
    FU["Comparaison des preuves<br/>fusion.py"]
    MA["Manuels approuvés<br/>ManufacturingDocuments"]
  end
  subgraph FLO["Flotte de véhicules"]
    FL["Risque et survie<br/>Fleet"]
    PA["Articles sur les données<br/>ScaniaDocuments"]
  end
  subgraph DEC["Aide à la décision, src/decision_support"]
    IM["Impact et propagation"]
    OR["Orientation<br/>decision_routing.json"]
    CO["Réparer ou remplacer"]
    PL["Planning, stocks et conflits"]
  end
  S --> DB[("SQLite, src/store.py<br/>comptes, propositions, ordres, journal")]
  LIB --> DB
  S --> RA["Rapports<br/>src/reports.py"]
  S --> SU["Qualité et dérive<br/>src/monitoring.py"]
  DB --> SU
  RE["Registre SHA-256<br/>model_registry.json"] --> IND
  RE --> FLO
  ML[("MLflow local<br/>historique seulement")] -.-> S
```

Les deux activités partagent les comptes, le journal et les rapports. Elles ne partagent aucun modèle, aucune mesure, aucun
score et aucun document. L'orientation existe pour les équipements industriels seulement : la flotte garde sa propre règle de seuil.

## 3. Classes principales

```mermaid
classDiagram
  class Platform {
    +dispatch(handler, method, path, query)
    +predict(record, actor)
    +assess(identifier, values, actor)
    +evaluate(vehicle, step, actor)
    +report(kind, identifier, actor)
  }
  class ModePredictor {
    +status()
    +predict(record)
  }
  class DefectInspector {
    +status()
    +inspect(image)
  }
  class ManufacturingDocuments {
    +recommend(modes)
    +query(question)
  }
  class Fleet {
    +vehicles(query)
    +history(vehicle, sensor)
    +evaluate(vehicle, step)
  }
  class ScaniaDocuments {
    +query(question)
  }
  class Library {
    +declare(values, user)
    +receive(identifier, data, user)
    +decide(identifier, decision, reason, user)
    +query(question, context, user)
    +for_modes(modes, user)
  }
  class Store {
    +login(username, password)
    +record_diagnosis(payload, actor)
    +record_evaluation(result, actor)
    +submit(prediction_id, action, reason, plan, user)
    +decide(proposal_id, version, decision, reason, user)
    +plan(order_id, version, plan, user)
    +advance(order_id, status, user)
    +audit(limit)
  }
  class Agent {
    +status()
    +ask(payload, actor, user)
  }
  class Toolbox {
    +call(name)
  }
  class LanguageModel {
    +status()
    +plan(question, known, earlier)
    +compose(question, facts, earlier)
  }
  Platform o-- ModePredictor
  Platform o-- DefectInspector
  Platform o-- ManufacturingDocuments
  Platform o-- Fleet
  Platform *-- Library
  Platform o-- Store
  Platform o-- Agent
  Library --> Store
  Agent ..> Toolbox : crée pour chaque demande
  Agent o-- LanguageModel
  Toolbox --> Platform
  Toolbox --> ScaniaDocuments
```

Le calcul d'impact, l'orientation, la comparaison et la fusion sont des fonctions sans état : `case.assess`, `routing.route`,
`options.compare_options`, `propagation.spread` et `fusion.aggregate`. Elles n'apparaissent donc pas comme des classes.

## 4. Données enregistrées

```mermaid
erDiagram
  predictions ||--o{ proposals : "donne lieu à"
  predictions ||--o{ reports : "figée dans"
  proposals ||--o| decisions : "reçoit"
  proposals ||--o| work_orders : "ouvre"
  users ||--o{ decisions : "prend"
  users ||--o{ sessions : "ouvre"
  documents ||--o{ passages : "contient"
  predictions {
    INTEGER id PK
    TEXT context
    TEXT payload
    TEXT actor
  }
  proposals {
    INTEGER id PK
    INTEGER prediction_id FK
    TEXT equipment
    TEXT action
    TEXT status
    TEXT plan
    TEXT submitted_by
  }
  decisions {
    INTEGER proposal_id FK
    TEXT decision
    TEXT username FK
    TEXT reason
  }
  work_orders {
    INTEGER id PK
    INTEGER proposal_id FK
    TEXT status
    TEXT plan
  }
  documents {
    INTEGER id PK
    TEXT collection
    TEXT rights
    TEXT confidentiality
    TEXT status
    TEXT sha256
  }
  resources {
    INTEGER id PK
    TEXT name
    TEXT kind
    INTEGER quantity
    INTEGER version
  }
  passages {
    INTEGER document_id FK
    INTEGER page
    TEXT text
    TEXT method
  }
  audit {
    INTEGER seq PK
    TEXT actor
    TEXT action
    TEXT previous
    TEXT hash
  }
```

## 5. Séquence : de la mesure au rapport

```mermaid
sequenceDiagram
  actor O as Opérateur
  actor A as Approbateur
  participant P as Platform
  participant M as ModePredictor
  participant D as Aide à la décision
  participant S as Store
  O->>P: Six mesures
  P->>M: predict
  M-->>P: Un résultat par type de panne, ou une abstention
  P->>S: Enregistrer le diagnostic
  opt Photo fournie
    O->>P: Image et composant
    P->>P: DefectInspector puis fusion, scores séparés
  end
  O->>P: Durées, coûts, liens entre machines
  P->>D: assess
  D-->>O: Impact, orientation et raison de chaque critère
  O->>P: Intervention, motif et planning
  P->>S: Proposition en attente
  A->>P: Approuver ou refuser, avec un motif
  P->>S: Vérifier le rôle, la version, le modèle et l'auteur
  alt L'approbateur est l'auteur de la proposition
    S-->>A: Refus, une autre personne doit valider
  else Approbation
    S-->>A: Ordre de travail ouvert
  end
  O->>P: Créer le rapport
  P->>S: Rapport figé avec le statut de validation
```

## 6. Séquence : une demande à l'agent

```mermaid
sequenceDiagram
  actor O as Utilisateur
  participant A as Agent
  participant L as Modèle de langage local
  participant T as Toolbox
  participant P as Platform
  O->>A: Demande en français
  A->>A: Refuser une approbation, une action physique ou une consigne suspecte
  A->>A: Choisir l'activité et les outils par règles
  opt Demande peu claire et modèle disponible
    A->>L: Quels outils ?
    L-->>A: Noms d'outils seulement
  end
  alt Une donnée manque
    A-->>O: Liste de ce qu'il faut fournir
  else Données présentes
    loop Chaque outil prévu
      A->>T: call
      T->>P: Service existant
      P-->>T: Résultat
      T-->>A: Faits, sources, doutes
    end
    A->>A: Vérifier chaque nombre du texte
    A-->>O: Réponse, incertitudes, sources et mode utilisé
  end
```

## 7. Séquence : importer un document

```mermaid
sequenceDiagram
  actor O as Personne connectée
  actor A as Autre personne, approbateur
  participant L as Library
  participant X as Lecture isolée du fichier
  participant S as SQLite
  O->>L: Titre, version, droits, confidentialité
  L->>S: Brouillon
  O->>L: Fichier
  L->>X: Texte natif, ou OCR local pour une page numérisée
  X-->>L: Texte par page et méthode
  L->>S: En attente. Passages suspects marqués
  A->>L: Approuver, avec un motif
  L->>S: Approuvé, donc cherchable et citable à la page
```

## 8. Activité : orienter une panne

```mermaid
flowchart TD
  D(["Diagnostic enregistré"]) --> E{"Preuve incertaine, faible<br/>ou contredite par la photo ?"}
  E -- "oui" --> H["Revue humaine"]
  E -- "non" --> F{"Une panne est-elle prédite ?"}
  F -- "non" --> M["Maintenance"]
  F -- "oui" --> I["Lire quatre critères : criticité, arrêt,<br/>coût rapporté au budget, machines arrêtées"]
  I --> J{"Impact élevé,<br/>même avec les valeurs basses ?"}
  J -- "oui" --> R["Réparer ou acheter"]
  J -- "non" --> K{"Impact élevé seulement<br/>avec les valeurs hautes ?"}
  K -- "oui" --> H
  K -- "non" --> C{"Au moins deux critères connus ?"}
  C -- "non" --> H
  C -- "oui" --> M
  R --> Z["Comparer les deux options,<br/>puis proposer une intervention"]
  M --> Z
  H --> Z
  Z --> V{"Une autre personne approuve ?"}
  V -- "oui" --> W(["Ordre de travail"])
  V -- "non" --> N(["Proposition refusée, avec un motif"])
```

Les seuils sont dans [`configs/decision_routing.json`](../../configs/decision_routing.json). Ce sont des propositions
académiques, à valider par l'exploitant.

## 9. États d'un ordre de travail

```mermaid
stateDiagram-v2
  [*] --> OPEN : approbation
  OPEN --> IN_PROGRESS
  OPEN --> ON_HOLD
  OPEN --> CANCELLED
  IN_PROGRESS --> DONE
  IN_PROGRESS --> ON_HOLD
  IN_PROGRESS --> CANCELLED
  ON_HOLD --> IN_PROGRESS
  ON_HOLD --> CANCELLED
  DONE --> [*]
  CANCELLED --> [*]
```
