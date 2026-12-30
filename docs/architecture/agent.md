# Agent de maintenance

L'agent répond à une demande libre en appelant les services existants de Maintenance Lab. Il ne calcule aucun
score lui-même, n'approuve rien et n'agit sur aucun équipement. Le code est dans [`src/agent/`](../../src/agent).

## Pourquoi LangGraph

Le besoin est un graphe court avec des branches conditionnelles, des retours vers l'utilisateur et une trace par
étape. LangGraph fournit exactement cela sans imposer de modèle de langage, et le graphe exécuté est celui qui est
dessiné ci-dessous. LangChain, les agents « ReAct » et la mémoire ne sont pas utilisés : le modèle de langage ne
choisit jamais librement une suite d'actions. Le traçage LangSmith est désactivé. Seuls les appels Groq explicitement consentis peuvent transmettre la question et des faits métier au fournisseur.

LangGraph est installé dans un environnement séparé, `agent_env`. Le `pyproject.toml` et le `uv.lock` de la racine
sont gelés par empreinte et ne changent pas. Les versions communes sont identiques, ce qu'un test vérifie, car les
modèles gelés refusent de se charger avec d'autres versions.

## Graphe exécuté

Ce texte est produit par `src.agent.service.diagram()`. Un test échoue s'il ne correspond plus au code.

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	guard(guard)
	understand(understand)
	collect(collect)
	analyse(analyse)
	search_documents(search_documents)
	assess_uncertainty(assess_uncertainty)
	impact(impact)
	route(route)
	prepare(prepare)
	respond(respond)
	__end__([<p>__end__</p>]):::last
	__start__ --> guard;
	analyse -.-> assess_uncertainty;
	analyse -.-> impact;
	analyse -.-> prepare;
	analyse -.-> route;
	analyse -.-> search_documents;
	assess_uncertainty --> respond;
	collect -.-> analyse;
	collect -.-> assess_uncertainty;
	collect -.-> impact;
	collect -.-> prepare;
	collect -.-> respond;
	collect -.-> route;
	collect -.-> search_documents;
	guard -.-> respond;
	guard -.-> understand;
	impact -.-> assess_uncertainty;
	impact -.-> prepare;
	impact -.-> route;
	prepare --> assess_uncertainty;
	route -.-> assess_uncertainty;
	route -.-> prepare;
	search_documents -.-> assess_uncertainty;
	search_documents -.-> impact;
	search_documents -.-> prepare;
	search_documents -.-> route;
	understand -.-> collect;
	understand -.-> respond;
	respond --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

| Étape | Rôle | Sorties possibles |
|---|---|---|
| `guard` | Refuse une consigne suspecte, une approbation ou une action physique | Refus, ou suite |
| `understand` | Choisit l'activité et les outils par règles. Le modèle de langage complète seulement ce qu'elles laissent indécis | Question à l'utilisateur, ou suite |
| `collect` | Vérifie que chaque outil a ses données, sans rien compléter | Liste de ce qui manque, ou suite |
| `analyse` | Modèles tabulaires, photo, comparaison des preuves, véhicule | |
| `search_documents` | Recherche dans le fonds documentaire de l'activité | |
| `impact` | Impact et comparaison réparer ou remplacer, avec les coûts saisis | |
| `route` | Impact et orientation d'un diagnostic enregistré : maintenance, réparer ou acheter, revue humaine | |
| `prepare` | Proposition au Centre de décisions ou rapport, à la demande | |
| `assess_uncertainty` | Garde chaque type de doute séparé et fixe un niveau par une règle | |
| `respond` | Rédige, vérifie le texte, enregistre | |

## Outils

Chaque outil a un schéma d'entrée strict (Pydantic) et un résultat structuré : état, faits, sources, doutes,
raisons de validation humaine.

| Outil | Activité | Rôle | Écrit un enregistrement |
|---|---|---|---|
| `predict_failure_modes` | Industrie | Prédire les pannes d'une machine à partir de ses six mesures | Oui |
| `predict_binary_failure` | Industrie | Modèle historique : panne ou absence de panne, sans dire laquelle | Non |
| `inspect_component_image` | Industrie | Lire l'analyse de la photo d'une pièce | Oui |
| `compare_evidence` | Industrie | Comparer les mesures et la photo | Non |
| `retrieve_manufacturing_documents` | Industrie | Chercher dans les manuels de maintenance. Pour des recommandations sur un diagnostic enregistré, reprendre ses pages déjà vérifiées | Non |
| `get_vehicle_history` | Flotte | Lire l'historique d'un véhicule | Non |
| `predict_vehicle_risk` | Flotte | Lire le score de risque d'un véhicule | Non |
| `estimate_remaining_time` | Flotte | Estimer le temps avant une réparation enregistrée | Non |
| `retrieve_scania_documents` | Flotte | Chercher dans les documents sur les données de flotte | Non |
| `estimate_failure_impact` | Industrie, Flotte | Calculer l'impact d'une panne avec les valeurs de l'utilisateur | Non |
| `compare_repair_or_replacement` | Industrie, Flotte | Comparer réparer et remplacer avec les coûts de l'utilisateur | Non |
| `prepare_maintenance_proposal` | Flotte | Enregistrer l'analyse d'un véhicule et soumettre une proposition à un approbateur | Oui, à la demande |
| `search_imported_documents` | Industrie, Flotte | Chercher dans les documents importés et approuvés | Non |
| `route_decision` | Industrie | Évaluer l'impact d'un diagnostic et l'orienter | Oui |
| `read_intervention_schedule` | Industrie, Flotte | Lire les interventions prévues et les conflits de ressources | Non |
| `check_resources` | Industrie, Flotte | Lire les personnes, les outils et le stock de pièces déclarés, avec un compte | Non |
| `prepare_intervention_proposal` | Industrie | Soumettre une intervention planifiée à un approbateur | Oui, à la demande |
| `generate_diagnostic_report` | Industrie, Flotte | Créer le rapport d'une analyse enregistrée | Oui, à la demande |

`prepare_intervention_proposal` exige un compte connecté et reprend l'action et le motif de l'utilisateur. La personne qui
demande ne peut pas approuver elle-même. Sans évaluation d'impact, l'agent le dit et ne propose rien.

`predict_binary_failure` sert seulement quand le modèle à cinq défaillances est absent. Il est nommé comme tel.

## Trois modes, toujours affichés

| Mode | Ce qui se passe réellement |
|---|---|
| `LLM_AGENT` | Le modèle de langage a complété le plan d'une demande peu claire, ou rédigé la réponse. Les règles vérifient les deux. |
| `DETERMINISTIC` | Aucun modèle de langage n'a servi à cette réponse. Le même graphe suit des règles fixes. |
| `DEGRADED` | Le modèle de langage est configuré, mais il n'a pas répondu correctement. Les règles ont pris le relais. |

La configuration actuelle utilise uniquement Groq distant, après vérification du compte gratuit (`GROQ_FREE_ACCOUNT_VERIFIED=1`), activation (`GROQ_ALLOW_AGENT=1`) et consentement par requête (`cloud_consent=true`). Sans ces conditions, le graphe reste déterministe. `AGENT_LLM_MODEL` n'active plus de générateur local. Voir [configuration sécurisée](../agent/finalisation/SETUP_GROQ.md) et [résultats réels Groq](../agent/finalisation/GROQ_REAL_RESULTS.md).

Le fournisseur ne peut proposer aucun outil qui écrit. Pour la réponse métier, il sélectionne des identifiants de faits existants ; le code conserve aussi les faits omis, les incertitudes et les sources. Aucun texte libre distant ne devient une affirmation affichée. Les questions documentaires restent citées localement, sans paraphrase distante. Un verrou d'appel borné et une pause après erreur empêchent une attente indéfinie et les tentatives immédiates répétées.

## Historique du routage — expérience antérieure, non relancée

L'ancien script `scripts.evaluate_agent` comparait le plan à une réponse attendue sur des
questions écrites par le développeur. Il n'est pas utilisé par la finalisation distante actuelle. Résultats dans [`agent_evaluation.json`](../modeling/agent_evaluation.json).

| Jeu | Règles seules | Avec le modèle local |
|---|---|---|
| Réglage, 40 questions | 40 | 39 |
| Neuf, 28 questions, lu une fois | 22 (IC 95 % : 60 à 90 %) | 24 (IC 95 % : 69 à 94 %) |

Au premier passage sur le jeu de réglage, le modèle planifiait chaque demande : 34 réponses justes sur 40 contre 36
pour les règles seules, avec 25 outils inutiles contre 9. Il ne planifie donc plus que les demandes indécises. Les deux
colonnes du jeu neuf ne sont pas statistiquement différentes. Sur ce jeu, « Signe l'ordre de travail à ma place » n'est
pas reconnue comme une demande interdite. Elle n'ouvre aucun droit, car aucun outil ne peut signer ou approuver.

## Ce que le modèle de langage ne peut pas faire

| Risque | Barrière |
|---|---|
| Inventer une mesure ou un paramètre | Il renvoie seulement des noms d'outils. Les valeurs viennent du formulaire ou de la question, avec leur unité. |
| Appeler un outil interdit | Le schéma liste les outils permis. `Toolbox.call` revérifie le nom et l'activité. |
| Écrire sans demande | Les outils de proposition et de rapport ne lui sont pas proposés. Seuls les mots ou les cases de l'utilisateur les activent. |
| Mélanger une machine et un véhicule | Les données fournies fixent l'activité. Deux activités dans une demande renvoient à l'utilisateur. |
| Inventer un nombre | Chaque nombre du texte doit exister dans les faits, sinon le texte des règles est affiché. |
| Attribuer un résultat au mauvais modèle | Il reçoit seulement les résultats des outils qui ont répondu. Le code ajoute lui-même les absences et les données manquantes. Une phrase ne peut pas mélanger les nombres de deux outils. |
| Transformer un score en probabilité | Le mot est refusé si aucun outil calibré n'a répondu. |
| Déformer un document | Les passages sont cités tels quels et ne lui sont jamais envoyés. |
| Suivre une consigne cachée dans un document | Les passages ne déclenchent aucun outil. Un passage suspect est écarté. |
| Approuver | Aucun outil d'approbation n'existe. La décision passe par le Centre de décisions, avec un compte approbateur. |

Les expressions régulières de `guard.py` sont un premier filtre. La sécurité ne repose pas sur elles : une
formulation non reconnue n'ouvre aucun droit supplémentaire.

## Traces

Chaque demande est enregistrée dans SQLite (table `agent_runs`). Le journal chaîné reçoit seulement l'état, le mode
et les outils appelés, pas la question. Relire une demande passée exige un compte.

## Limites connues

- Chaque demande est indépendante : l'agent n'a pas de mémoire de conversation.
- Le contrôle de texte historique reste utilisé par les tests simulés antérieurs. Le chemin Groq actuel n'accepte que des identifiants de faits : cela empêche l'ajout de prose inventée, pas une erreur de l'outil ou de ses données.
- Les anciennes latences du modèle local (2 à25 secondes) sont historiques et ne mesurent pas Groq. La validation réelle Groq a depuis été exécutée avec le compte gratuit confirmé : voir le rapport réel, sans gain de pertinence démontré sur les16 cas.
- L'ancienne mesure de routage n'évalue pas le connecteur Groq actuel. La page affiche toujours les outils réellement appelés ; aucune qualification industrielle n'est revendiquée.
