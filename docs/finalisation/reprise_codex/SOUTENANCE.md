# Complément académique et scénario de démonstration

Travail de Hind HILAL et Asmaa El Rherari. Synthèse de la reprise technique du 29 décembre 2026 ; ce complément ne remplace pas un mémoire institutionnel relu et approuvé. Toutes les mesures ci-dessous renvoient au [bilan vérifié](BILAN_REPRISE.md) et à ses fichiers de preuve.

## Résumé

Maintenance Lab étudie la maintenance prédictive lorsque les preuves sont incomplètes ou incertaines. Le prototype combine diagnostic tabulaire, inspection visuelle facultative, analyse de flotte et recherche documentaire tout en maintenant des frontières explicites entre les sources. Les sorties alimentent une aide à la décision, un calcul d'impact à partir de valeurs déclarées et un circuit de validation humaine. Cette reprise a vérifié les artefacts, reproduit les parcours et corrigé l'instrumentation d'évaluation et de lancement. Les résultats logiciels sont favorables ; les limites de généralisation, de calibration et de compréhension documentaire en français restent ouvertes.

Mots-clés : maintenance prédictive, incertitude, explicabilité, abstention, retrieval documentaire, LangGraph, décision humaine, reproductibilité.

## Problématique et hypothèses

Un système utile doit savoir distinguer un score de classement d'une probabilité fiable, une corrélation apprise d'une explication physique et une absence de preuve d'une absence de risque. La question de recherche est donc : comment organiser des outils prédictifs hétérogènes pour aider une personne à décider, sans masquer leurs limites ?

Le prototype ne pose pas l'hypothèse que les trois jeux décrivent un même équipement. AI4I 2020 est un benchmark simulé par ses auteurs. Les photographies Kaggle ne sont pas appariées aux relevés AI4I. SCANIA décrit des véhicules et des réparations enregistrées, sans correspondance avec ces photographies ou ces observations industrielles simulées. La séparation des contextes est une exigence de validité.

## Méthode et architecture

Les quatre paquets opérationnels restent gelés : classification des modes de défaillance, inspection des défauts visuels, classement du risque de flotte et modèles de survie. Le registre des empreintes contrôle leur chargement. Les partitions autorisées fournissent les cas de recette ; les Test protégés restent fermés. Aucun ajustement du modèle sur ces cas n'est effectué.

Le serveur HTTP Python sert une interface JavaScript française sans chaîne de construction frontend. SQLite conserve comptes, diagnostics, propositions, ordres et journal. L'explication d'un score et la simulation « et si » utilisent les services existants. Les stocks, coûts, durées et ressources sont déclarés par l'utilisateur ; aucun montant industriel n'est inventé pour produire une recommandation réelle.

Le graphe LangGraph organise les appels aux outils, vérifie les entrées, rassemble les résultats et explicite les informations manquantes. Aucun outil ne lui permet d'approuver une intervention. Le modèle de langage distant est une option soumise au consentement et à la disponibilité d'un compte gratuit ; cette option n'a pas été validée pendant la reprise, faute de configuration. Le mode effectivement observé est déterministe et explicitement signalé.

La recherche documentaire locale combine BM25 et TF-IDF avec fusion des rangs. Chaque extrait doit provenir d'une page approuvée. L'évaluation distingue le rang de la première page pertinente, le rappel des pages jugées, la fidélité textuelle et les refus hors corpus. La correction du dénominateur de Recall@5 améliore la validité de la mesure, pas la performance du moteur.

Les architectures détaillées et UML restent dans [platform.md](../../architecture/platform.md), [uml.md](../../architecture/uml.md), [agent.md](../../architecture/agent.md) et [mlops.md](../../architecture/mlops.md).

## Résultats et interprétation

Les suites principales totalisent 917 tests Python réussis, auxquels s'ajoutent six nouveaux tests distincts du lanceur. Dix tests Node vérifient les défaillances de transport navigateur. Les recettes reproduisent 17/17 étapes décisionnelles, 26/26 contrôles d'interface et 30/31 scénarios d'acceptation ; M5 reste non observé. Les vérifications Windows comptent 50 réussites et cinq contrôles délégués, couverts dans les recettes séparées. Ces résultats attestent un comportement logiciel sur le périmètre testé, sans démontrer une qualification industrielle.

Le nouveau jeu documentaire exploratoire obtient une bonne page sur six questions répondables en français, contre six sur six en anglais. Les MRR@5 sont 0,1667 et 0,9167. Les huit questions hors corpus sont refusées et les douze extraits retournés sont fidèles à leurs pages. Ce petit ensemble rédigé par un développeur, avec traductions appariées et pages pertinentes non exhaustives, n'est pas une évaluation indépendante externe. Il confirme une priorité de recherche ; il ne justifie pas un gain annoncé par rapport à l'ancien jeu de dix questions.

La survie demeure non calibrée, le mode TWF faible, RNF non pris en charge et le type de défaut visuel insuffisamment fiable. La source simulée des labels AI4I limite fortement l'interprétation des scores élevés des autres modes. La conformité des empreintes garantit l'identité des fichiers ; elle ne garantit ni la qualité scientifique des données ni les droits de diffusion des images.

## Discussion et perspectives

La contribution centrale est l'organisation de preuves et d'incertitudes autour d'une décision humaine traçable. Une abstention explicite, une demande d'information ou une escalade sont des sorties défendables. Les contributions du modèle expliquent son calcul ; elles n'identifient pas à elles seules une cause de panne. La simulation décrit la réaction du modèle à une modification d'entrée et ne constitue pas une intervention physique validée.

La suite logique est une expérience multilingue préenregistrée avec un jeu final non exposé et une annotation experte, puis une validation du fournisseur distant sur un compte gratuit confirmé. Un entraînement ou une recalibration requiert un protocole et l'accord écrit des deux auteures. Le choix de licence précède toute publication v1.0.0. L'utilisation réelle en usine demanderait des relevés longitudinaux, des règles métier validées et une étude prospective absents du périmètre actuel.

## Trame orale, environ douze minutes

| Séquence | Message à défendre | Preuve à montrer |
|---|---|---|
| Introduction | Aider à décider malgré l'incertitude | Vue d'ensemble, périmètre académique |
| Données | Trois sources indépendantes et traçables | Provenance en Administration ; AI4I simulé |
| Diagnostic | Score et limites doivent être lus ensemble | Cas authentique de Validation proposé dans le formulaire |
| Explicabilité | Expliquer le calcul et simuler sans modifier les preuves | Contributions et « et si » |
| Incertitude | Données manquantes et désaccords conduisent à prudence | Messages d'abstention et limites de calibration |
| Décision | Proposition, ressources et validation par une autre personne | Parcours stocks, planning, approbation |
| Documents et agent | Citations vérifiables, outils réels, aucun pouvoir d'approbation | Page source, trace d'outil, mode règles |
| Évaluation | Tests logiciels et validation scientifique sont distincts | Fichiers de preuve et métriques RAG |
| Conclusion | Prototype présentable avec limites publiées | Priorités multilingues et calibration sous protocole |

## Scénario vidéo, environ six minutes

| Temps indicatif | Action réelle | Voix et précautions |
|---|---|---|
| 00:00–00:30 | Afficher la page d'accueil et l'état des services | « Maintenance Lab est un prototype académique d'aide à la décision. » Ne pas afficher de clé ou compte privé. |
| 00:30–01:15 | Choisir un exemple réel disponible dans le formulaire et lancer son diagnostic | Nommer le benchmark simulé ; lire le score et la limite du mode détecté. Aucun résultat préparé n'est substitué au calcul. |
| 01:15–02:00 | Ouvrir les contributions puis modifier une entrée dans « et si » | « Nous observons la sensibilité du modèle ; cela ne prouve pas une causalité. » |
| 02:00–02:45 | Examiner l'impact et préparer une proposition | Saisir des valeurs explicitement étiquetées scénario logiciel, sans les présenter comme coûts industriels réels. Montrer données manquantes ou conflits si présents. |
| 02:45–03:30 | Se connecter avec un autre compte autorisé pour valider la proposition | Masquer mots de passe et noms privés au montage. Montrer l'ordre et le journal ; l'agent n'approuve pas. |
| 03:30–04:15 | Consulter une page documentaire trouvée et sa citation | Montrer aussi un refus. Si une question française échoue, garder cette limitation à l'écran. |
| 04:15–05:00 | Demander les stocks à l'agent et consulter sa trace | Annoncer « mode règles LangGraph », jamais « LLM distant validé ». Aucune fausse animation d'outil. |
| 05:00–05:35 | Ouvrir un cas de flotte authentique et la courbe de survie | Dire « temps avant réparation enregistrée » et « non calibré ». Ne pas relier ce véhicule au cas industriel. |
| 05:35–06:00 | Montrer le rapport et les preuves de recette | Mentionner M5 non observé, faiblesse RAG française et validation humaine. Terminer sur les perspectives, sans musique ajoutée. |

La durée est une proposition de réalisation, pas une vidéo déjà enregistrée. La présentation livrée est un support de soutenance ; le mémoire académique complet et la vidéo finale restent à relire et produire selon les exigences de l'établissement.
