# Agent de maintenance

L'agent répond à une demande libre en appelant les services existants de Maintenance Lab. Il ne calcule aucun
score lui-même, n'approuve rien et n'agit sur aucun équipement. Le code est dans [`src/agent/`](../../src/agent).

## Pourquoi LangGraph

Le besoin est un graphe court avec des branches conditionnelles, des retours vers l'utilisateur et une trace par
étape. LangGraph fournit exactement cela sans imposer de modèle de langage, et le graphe exécuté est celui qui est
dessiné ci-dessous. Le programme exécute un ensemble d'outils définis dans le code et impose l'ordre des étapes :
LangChain et les agents « ReAct » ne sont pas utilisés. Le traçage LangSmith est désactivé. Rien n'est envoyé à Groq
sans l'accord de l'utilisateur pour la conversation ouverte.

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
| `simulate_reading` | Industrie | Recalculer un diagnostic enregistré en changeant une mesure citée par l'utilisateur, sans rien enregistrer | Non |
| `rank_vehicles` | Flotte | Classer les véhicules par score de risque | Non |
| `get_vehicle_history` | Flotte | Lire l'historique d'un véhicule | Non |
| `predict_vehicle_risk` | Flotte | Lire le score de risque d'un véhicule | Non |
| `estimate_remaining_time` | Flotte | Estimer le temps avant une réparation enregistrée | Non |
| `explain_vehicle_risk` | Flotte | Lire les entrées qui font varier l'estimation de survie de Cox. Le score de risque n'a pas d'explication par capteur, et l'agent le dit | Non |
| `retrieve_scania_documents` | Flotte | Chercher dans les documents sur les données de flotte | Non |
| `estimate_failure_impact` | Industrie, Flotte | Calculer l'impact d'une panne avec les valeurs de l'utilisateur | Non |
| `compare_repair_or_replacement` | Industrie, Flotte | Comparer réparer et remplacer avec les coûts de l'utilisateur | Non |
| `prepare_maintenance_proposal` | Flotte | Enregistrer l'analyse d'un véhicule et soumettre une proposition à un approbateur | Oui, à la demande |
| `search_imported_documents` | Industrie, Flotte | Chercher dans les documents importés et approuvés | Non |
| `route_decision` | Industrie | Évaluer l'impact d'un diagnostic et l'orienter | Oui |
| `read_case_file` | Industrie, Flotte | Lire l'avancement d'un dossier : étape en cours, proposition, ordre de travail, rapport et prochaine action | Non |
| `read_priorities` | Industrie, Flotte | Lire ce qui attend une personne, le plus pressant d'abord | Non |
| `explain_term` | Industrie, Flotte | Expliquer un terme ou une démarche de l'application. Le texte est une définition, jamais un résultat | Non |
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
| `LLM_AGENT` | Groq a proposé un plan de lecture ou rédigé des phrases. Chaque phrase cite les résultats calculés sur le poste et a passé le contrôle ci-dessous. |
| `DETERMINISTIC` | Aucun modèle de langage n'a servi à cette réponse. Le même graphe suit des règles fixes. |
| `DEGRADED` | Le modèle de langage est configuré, mais il n'a pas répondu correctement. Les règles ont pris le relais. |

Le mode par défaut est `DETERMINISTIC`. Pour proposer Groq, trois conditions indépendantes sont nécessaires :

1. le propriétaire du compte vérifie le plan gratuit, puis déclare `GROQ_FREE_ACCOUNT_VERIFIED=1` ;
2. le serveur reçoit `GROQ_ALLOW_AGENT=1`, `GROQ_API_KEY` et `GROQ_TEXT_MODEL=openai/gpt-oss-20b` ;
3. l'utilisateur coche l'accord d'envoi pour **sa** conversation. Une nouvelle conversation, un changement de compte ou un clic retire cet accord.

La clé reste dans l'environnement du serveur. Le script [`start_groq_agent.ps1`](../agent/finalisation/SETUP_GROQ.md) la
demande en saisie masquée et ne l'écrit pas sur le disque. La liste des modèles du compte ne prouve ni le plan de
facturation, ni le quota restant : cela se vérifie dans la console Groq.

**Ce qui part avec l'accord :** la question, les trois dernières questions de la conversation envoyées avec accord, le nom des
données fournies et les résultats des modèles.
**Ce qui reste ici :** les passages de documents, les photos, et tout résultat sur les personnes, les stocks, le planning ou
les montants. La question part telle qu'elle est écrite : n'y mettez pas de nom ou de montant.

L'agent fait au plus deux appels distants par demande, un pour le plan et un pour la rédaction. Sur les documents de flotte,
la traduction et la réponse citée utilisent leurs propres appels. Un appel échoué n'est jamais renvoyé automatiquement. Après une
erreur ou un dépassement de quota, les appels s'arrêtent pendant 60 secondes, ou plus longtemps si Groq l'indique, et
les règles prennent le relais. Les en-têtes de quota observés sont visibles dans `/api/agent/status`.

## Contrôle des phrases rédigées

`src/agent/writing.py` relit chaque phrase de Groq avec les seuls faits qu'elle cite. Une phrase est retirée si elle contient un
nombre, une panne, une relation au seuil ou un mot porteur de sens absent de ces faits. Seuls des mots de liaison sont libres. Les faits que Groq n'a pas repris restent
affichés sous « Autres résultats », et les résultats exacts des outils restent dans le panneau « Fiabilité et étapes de l'analyse ».
Ce contrôle est un filtre, pas une preuve : une tournure trompeuse mais conforme aux mots cités peut passer.

## Mesures

Après la correction du contexte, les règles seules obtiennent 40 sur 40 au réglage et 23 sur 28 sur le second jeu. Ce second jeu
a déjà été lu : ce n'est plus une mesure indépendante.

Sur 16 cas publics, Groq et les règles ont obtenu le même résultat, 16 sur 16, avec un seul appel distant utile :
**aucun gain de pertinence n'est démontré**. Voir [les résultats réels](../agent/finalisation/GROQ_REAL_RESULTS.md),
obtenus par Asmaa avant la réunion des deux branches.

`python -m scripts.evaluate_agent` compare le plan à la réponse attendue sur des questions écrites par le développeur.
L'option `--groq` envoie les questions indécises de ce jeu public. Le tableau ci-dessous est une mesure historique, avec
un modèle local retiré depuis ([`agent_evaluation.json`](../modeling/agent_evaluation.json)).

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
| Mélanger une machine et un véhicule | Le diagnostic ou le véhicule choisi fixe l'activité et l'emporte sur les champs restés remplis. Une question qui nomme les deux activités est renvoyée à l'utilisateur. |
| Inventer un nombre, une cause ou une décision | Chaque phrase est comparée aux faits cités et retirée en cas d'écart. Les résultats exacts des outils restent consultables, sans omission. |
| Attribuer un résultat au mauvais modèle | Chaque phrase renvoie à des numéros de faits existants. Le code affiche aussi les faits qu'elle n'utilise pas. |
| Transformer un score en probabilité | Les outils génèrent les faits et leurs limites sur le poste. Chaque score conserve sa sémantique d'origine. |
| Exposer des données privées ou déformer un document | Sans accord pour la conversation, rien n'est envoyé. Avec accord, les passages, les photos, les personnes, les stocks et les montants restent sur le poste. |
| Suivre une consigne cachée dans un document | Les passages ne déclenchent aucun outil. Un passage suspect est écarté. |
| Approuver | Aucun outil d'approbation n'existe. La décision passe par le Centre de décisions, avec un compte approbateur. |

Les expressions régulières de `guard.py` sont un premier filtre. La sécurité ne repose pas sur elles : une
formulation non reconnue n'ouvre aucun droit supplémentaire.

## Traces

Chaque demande est enregistrée dans SQLite (table `agent_runs`). Le journal chaîné reçoit seulement l'état, le mode
et les outils appelés. Le compte auteur peut relire ses 20 demandes les plus récentes et reprendre leur contexte.
Un visiteur garde sa conversation dans son navigateur : rien de
plus n'est enregistré pour lui, et fermer l'onglet l'efface. Les anciennes demandes isolées restent lisibles par leur auteur.

## Reprendre un diagnostic ou une question sur la flotte

- Avec ou sans compte, saisissez la question suivante dans la même conversation. Pour préparer une proposition
  dans un tour de suivi, cochez la case prévue et indiquez les données exigées par l'intervention.
- Les références du diagnostic ou du véhicule et du pas peuvent être reprises. Un diagnostic est aussi consultable
  en indiquant son numéro dans la question, par exemple « Consulte le diagnostic nº 12 ».
- L'agent garde les mesures déjà données et demande seulement celles qui manquent. Une valeur sans unité est acceptée si une seule
  mesure est attendue. Une valeur ambiguë fait l'objet d'une question, jamais d'une supposition.
  Les coûts, photos, motifs, choix et instructions d'écriture doivent être fournis pour la demande qui les utilise.
- Un dossier ouvert sur une autre page (diagnostic ou véhicule analysé) devient le sujet de la question suivante : « ce diagnostic », « ce véhicule ».
  Un numéro écrit dans la question l'emporte toujours. Un dossier seulement ouvert ne complète jamais des mesures partielles.
- « Que faut-il faire ? », « Où en est la proposition ? » et « Quelles interventions sont prioritaires ? » lisent `src/dossier.py`, la même source que les pages.
- Le bouton « Nouvelle conversation » détache le contexte. L'historique permet de revenir à une demande plus ancienne.
  Un changement de compte efface de l'écran la conversation et les pièces jointes. La lecture et le suivi vérifient
  le compte auteur au serveur.

## Limites connues

- La reprise porte sur les références d'analyses, l'activité et les mesures partielles. La réponse vient toujours des
  outils exécutés pour la demande en cours.
- Le modèle distant peut proposer un outil inutile. La page affiche toujours les outils appelés.
- Il peut choisir et reformuler les faits, jamais en ajouter. Une erreur d'un outil ou de ses données reste possible.
- Une réponse lit un seul véhicule. Si la question en nomme deux, l'agent dit lequel il a lu et lequel reste à demander.
- Deux valeurs pour une même mesure, un nombre sans nom de mesure ou une valeur négative arrêtent la prédiction. L'agent pose la question.
- Il comprend des mots et des tournures, pas toutes les phrases. S'il ne comprend pas, il demande une précision.
- Le jeu de 28 questions a été écrit par un développeur. Il ne mesure pas l'usage dans un atelier.
