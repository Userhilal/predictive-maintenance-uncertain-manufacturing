# Agent de maintenance

L'agent répond à une demande libre en appelant les services existants de Maintenance Lab. Il ne calcule aucun
score lui-même, n'approuve rien et n'agit sur aucun équipement. Le code est dans [`src/agent/`](../../src/agent).

## Pourquoi LangGraph

Le besoin est un graphe court avec des branches conditionnelles, des retours vers l'utilisateur et une trace par
étape. LangGraph fournit exactement cela sans imposer de modèle de langage, et le graphe exécuté est celui qui est
dessiné ci-dessous. Le programme exécute un ensemble d'outils définis dans le code et impose l'ordre des étapes. Le
traçage LangSmith est désactivé. Lorsque Groq est activé, le modèle reçoit un vocabulaire fermé de catégories et
d'outils. La question, les documents et les faits calculés restent sur le poste.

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
| `analyse` | Modèles tabulaires, photo, comparaison des preuves, contributions et historique du véhicule | |
| `search_documents` | Recherche dans le fonds documentaire de l'activité | |
| `impact` | Impact et comparaison réparer ou remplacer, avec les coûts saisis | |
| `route` | Impact et orientation d'un diagnostic enregistré : maintenance, réparer ou acheter, revue humaine | |
| `prepare` | Proposition au Centre de décisions ou rapport, à la demande | |
| `assess_uncertainty` | Garde chaque type de doute séparé et fixe un niveau par une règle | |
| `respond` | Assemble les faits produits par les outils et enregistre la réponse | |

## Outils

Chaque outil a un schéma d'entrée strict (Pydantic) et un résultat structuré : état, faits, sources, doutes,
raisons de validation humaine.

| Outil | Activité | Rôle | Écrit un enregistrement |
|---|---|---|---|
| `predict_failure_modes` | Industrie | Prédire les pannes d'une machine à partir de ses six mesures | Oui |
| `predict_binary_failure` | Industrie | Modèle historique : panne ou absence de panne, sans dire laquelle | Non |
| `inspect_component_image` | Industrie | Lire l'analyse de la photo d'une pièce | Oui |
| `compare_evidence` | Industrie | Comparer les mesures et la photo | Non |
| `get_diagnosis` | Industrie | Consulter l'état et les modes d'un diagnostic enregistré | Non |
| `explain_diagnosis` | Industrie | Lire les contributions de Shapley enregistrées pour le diagnostic, avec le score de référence | Non |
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
| `LLM_AGENT` | Groq a aidé à planifier une lecture ou à ordonner les résultats des outils. Le texte vient des résultats calculés sur le poste. |
| `DETERMINISTIC` | Aucun modèle de langage n'a servi à cette réponse. Le même graphe suit des règles fixes. |
| `DEGRADED` | Le modèle de langage est configuré, mais il n'a pas répondu correctement. Les règles ont pris le relais. |

L'agent s'exécute en mode déterministe par défaut. Pour activer `openai/gpt-oss-20b` à distance, vérifiez que
l'organisation qui détient la clé est sur le plan **Free**, puis configurez `GROQ_API_KEY` dans l'environnement
privé du serveur, `GROQ_ALLOW_AGENT=1` et `GROQ_AGENT_FREE_PLAN=1`. La clé n'est jamais retournée au navigateur.

La documentation publique de Groq affiche 10 requêtes/min, 100 requêtes/jour, 8 000 jetons/min et 200 000 jetons/jour
pour ce modèle sur le plan Free. Les limites réelles dépendent de l'organisation. Le serveur vérifie le modèle via
`GET /models` et conserve les valeurs numériques de quota fournies par les réponses du compte. La vérification de
`GET /models` ne suffit pas à établir le solde, le plan de facturation ou la capacité de génération.
[Modèles](https://console.groq.com/docs/models) · [Limites Free](https://console.groq.com/docs/rate-limits) · [JSON structuré](https://console.groq.com/docs/structured-outputs) · [État public du service](https://groqstatus.com/)

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.evaluate_agent --probe-groq
```

Le contrôle vérifie le modèle du compte, une génération sur les seules catégories publiques « équipement
industriel » et « documentation », et les en-têtes de quota. Sans clé configurée, il se termine avec
`CREDENTIALS_MISSING`. La confirmation du plan gratuit relève du propriétaire du compte. Un dépassement de quota
ou une erreur de fournisseur déclenche le repli sur les règles locales, avec un état `DEGRADED` pour la demande
concernée.

L'agent traite au plus une génération Groq à la fois. Une demande concurrente continue avec les règles locales.
Après une limite 429, les générations sont suspendues pendant le délai `Retry-After` ou 30 secondes si le fournisseur
ne précise pas de délai. Une génération échouée ou trop longue ne part pas une deuxième fois. Les contrôles de
transport utilisent des doublures de test. L'activation sur le compte réel est reportée pour ce sprint.

## Mesure du routage

`python -m scripts.evaluate_agent` compare le plan à la réponse attendue sur des questions écrites par le
développeur. Après validation du compte gratuit et du modèle, `--groq` évalue le routage assisté sur les mêmes
questions. Le tableau ci-dessous est la mesure historique de la configuration précédente, archivée dans
[`agent_evaluation.json`](../modeling/agent_evaluation.json).

| Jeu historique | Règles seules | Avec l'ancien modèle local |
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
| Inventer un nombre, une cause ou une décision | Le modèle ne produit aucun fait affiché. Le code assemble les faits de tous les outils, sans omission. |
| Attribuer un résultat au mauvais modèle | Au moment de la synthèse, le service distant peut seulement renvoyer une permutation des noms des outils ayant répondu. |
| Transformer un score en probabilité | Les outils génèrent les faits et leurs limites sur le poste. Chaque score conserve sa sémantique d'origine. |
| Exposer des données privées ou déformer un document | Les seules données envoyées par l'agent sont des catégories génériques et des noms d'outils prédéfinis. Les documents sont recherchés localement. |
| Suivre une consigne cachée dans un document | Les passages ne déclenchent aucun outil. Un passage suspect est écarté. |
| Approuver | Aucun outil d'approbation n'existe. La décision passe par le Centre de décisions, avec un compte approbateur. |

Les expressions régulières de `guard.py` sont un premier filtre. La sécurité ne repose pas sur elles : une
formulation non reconnue n'ouvre aucun droit supplémentaire.

## Traces

Chaque demande est enregistrée dans SQLite (table `agent_runs`). Le journal chaîné reçoit seulement l'état, le mode
et les outils appelés. Le compte auteur peut relire ses 20 demandes les plus récentes et reprendre leur contexte.
Un visiteur reçoit uniquement la réponse immédiate. Les anciennes demandes isolées restent lisibles par leur auteur.

## Reprendre un diagnostic ou une question sur la flotte

- Après une demande signée, saisissez la question suivante dans la même conversation. Pour préparer une proposition
  dans un tour de suivi, cochez la case prévue et indiquez les données exigées par l'intervention.
- Les références du diagnostic ou du véhicule et du pas peuvent être reprises. Un diagnostic est aussi consultable
  en indiquant son numéro dans la question, par exemple « Consulte le diagnostic nº 12 ».
- L'agent peut reprendre les mesures partielles validées lorsque la prochaine question apporte les mesures manquantes.
  Les coûts, photos, motifs, choix et instructions d'écriture doivent être fournis pour la demande qui les utilise.
- Le bouton « Nouvelle conversation » détache le contexte. L'historique permet de revenir à une demande plus ancienne.
  Un changement de compte efface de l'écran la conversation et les pièces jointes. La lecture et le suivi vérifient
  le compte auteur au serveur.

## Limites connues

- La reprise porte sur des références d'analyses et des mesures partielles, ainsi que sur l'activité. La réponse
  s'appuie sur les résultats des outils exécutés pour la demande en cours.
- Le routage distant voit uniquement des catégories. Une demande ambiguë sans catégorie reconnue nécessite une
  clarification. La page affiche toujours les outils appelés.
- La mesure historique du routage repose sur un jeu de 28 questions rédigées par un développeur. La qualité du
  routage assisté par Groq doit être mesurée avec le compte de l'utilisateur.
