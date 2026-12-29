# Maintenance Lab

## Maintenance prédictive dans un environnement industriel incertain

**Projet de fin d’année de Hind HILAL et Asmaa EL RHERARI**

### Résumé

Maintenance Lab étudie la manière dont un opérateur peut passer d’un signal de panne incertain à une décision de maintenance motivée. Le prototype relie le diagnostic, l’explication du score, la recherche de preuves documentaires, l’estimation d’impact et la validation humaine. Il traite séparément des mesures industrielles simulées, des images de pièces et des historiques de véhicules. L’évaluation met en évidence des performances utiles pour certaines tâches de classement, ainsi que des limites sur l’usure d’outil, les types de défaut visuel et la calibration du temps avant réparation. Les recettes logicielles vérifient la circulation de ces informations jusqu’au rapport d’intervention.

**Mots-clés** — Maintenance prédictive, abstention, explicabilité, analyse de survie, recherche documentaire, validation humaine.

## 1. Problématique et objectifs

Un score seul renseigne peu sur la conduite à tenir. L’opérateur doit savoir quelles mesures influencent le résultat, si le modèle couvre la situation, quelles informations manquent et comment la proposition affecterait les ressources. La question du PFA est la suivante.

> Comment fournir une aide à la maintenance lorsque les preuves disponibles sont partielles, hétérogènes et d’une fiabilité variable ?

Le projet implémente quatre fonctions complémentaires.

1. Produire un diagnostic contextualisé et signaler les situations où l’application doit s’abstenir.
2. Relier une recommandation aux mesures, aux calculs d’impact et, lorsqu’un passage pertinent existe, à une page de manuel.
3. Soumettre une intervention à une personne habilitée et conserver la décision, les conflits éventuels, l’ordre de travail et le rapport.
4. Rendre les résultats auditables par des protocoles de validation, des empreintes d’artefacts et des preuves de recette.

## 2. Données et périmètre de validité

| Source autorisée | Unité d’observation | Usage dans le prototype | Limite principale |
|---|---|---|---|
| AI4I 2020 | Relevé individuel d’un benchmark simulé par ses auteurs | Classification de modes de défaillance et explication locale | Les étiquettes de plusieurs modes proviennent de formules qui utilisent les mêmes grandeurs que le modèle |
| Industrial Machinery Fault Images | Photo de pièce | Signal visuel facultatif et proposition d’un type sous conditions de confiance | Les noms de dossiers servent d’étiquettes faibles. Une expertise et la vérification des droits restent nécessaires |
| SCANIA Component X v2 | Historique de véhicule, relevés et événement de réparation | Classement du risque et recherche de temps avant réparation | Les pas sont anonymisés. Un véhicule peut quitter l’étude avant l’événement |

Les trois sources sont indépendantes et ne fournissent aucune clé commune. Une observation visuelle reste distincte du relevé industriel auquel l’opérateur l’ajoute. Le score de flotte a sa propre cible et sa propre évaluation. Les corpus documentaires sont distincts des jeux de données d’apprentissage. Les manifestes épinglent la provenance, l’autorisation d’usage et l’empreinte des documents approuvés.

Sources — [AI4I 2020](https://data.mendeley.com/datasets/5ww3zv87y7/1), [Industrial Machinery Fault Images](https://www.kaggle.com/datasets/zara2099/industrial-machinery-fault-image-dataset/data), [SCANIA Component X v2](https://researchdata.se/en/catalogue/dataset/2024-34/2), [matrice d’usage des données](../../datasets/usage_matrix.md).

## 3. Méthodes

### 3.1 Classification et incertitude sur AI4I

Après exclusion documentée de 27 incohérences d’étiquetage, le protocole compte 6 981 lignes en Train, 1 497 en Validation et 1 495 dans la partition Test protégée. Seize configurations ont été comparées sur cinq plis de Train. Le modèle servi est une forêt aléatoire alimentée par les mesures et des grandeurs dérivées. L’évaluation emploie la précision, le rappel, le F1 et la précision moyenne par mode, car les pannes sont rares et plusieurs modes peuvent coexister. Dans le découpage historique par ligne, l’audit ne relève aucun doublon exact entre Train et Validation. Il recense toutefois 1 364 relevés de Validation sur 1 497 avec une ligne adjacente de la séquence simulée dans Train. Cette proximité limite la portée des mesures à une interpolation dans la même simulation. [Audit scientifique du découpage](../../modeling/scientific_audit.md#fuite-de-données).

Le serveur examine la présence des valeurs et les bornes du domaine d’apprentissage avant de calculer les scores. Il signale les désaccords des cinq modèles de plis autour du seuil. Ce désaccord est un indicateur opérationnel d’incertitude. Les scores bruts du prototype industriel servent à comparer une sortie au seuil du modèle, avec la prudence adaptée au mode demandé.

Pour une prédiction, les contributions de Shapley sont calculées sur les 32 sous-ensembles des cinq mesures. La référence est construite avec les médianes de Train pour les mesures et le type de produit du cas analysé. La somme des contributions redonne l’écart de score avec cette référence. L’importance globale par permutation apporte une lecture complémentaire sur Validation. La simulation « et si » appelle deux fois le même modèle et montre sa sensibilité au changement saisi. La démonstration porte sur le comportement du modèle. Toute conclusion sur l’effet physique demanderait un essai indépendant.

### 3.2 Inspection visuelle

La chaîne contrôle la qualité de l’image, extrait une représentation avec des poids CLIP vérifiés et compare le signal à des références autorisées. Elle peut proposer qu’une anomalie soit visible ou s’abstenir. Le type de défaut apparaît sous conditions supplémentaires de confiance. La validation répétée regroupe les quasi-doublons pour réduire le risque de fuite entre plis.

### 3.3 Classement et survie sur SCANIA

Le modèle C1 classe les véhicules selon la perspective d’une réparation enregistrée dans les 48 pas anonymisés suivant l’observation. La comparaison avec l’âge seul mesure la valeur ajoutée à charge de revue comparable. Les véhicules dont l’issue à 48 pas est inconnue contribuent à la charge de revue. La précision des alertes utilise les cas dont l’issue est connue.

L’analyse de survie estime le temps avant réparation en présence de censure. Les approches Cox PH et Weibull AFT sont comparées à Kaplan–Meier sans capteurs. Le C-index mesure la capacité de classement. Le score de Brier, la vraisemblance et les écarts entre valeurs prédites et observées apportent des éléments sur la qualité probabiliste. Les résultats disponibles justifient un statut exploratoire pour les courbes et le verrouillage du Test officiel.

Sources — [rapport scientifique et tableaux complets](../../modeling/evaluation_report.md), [fiches des modèles](../../modeling/model_cards.md), [protocole SCANIA](../../modeling/scania_scientific_acceptance_protocol.md).

## 4. Architecture et parcours

```mermaid
flowchart LR
    U["Navigateur en français"] --> P["Serveur Python local"]
    P --> D["Diagnostic et explication"]
    P --> R["Recherche citée"]
    P --> F["Relecture de flotte"]
    P --> A["Agent LangGraph facultatif"]
    D --> I["Impact et proposition"]
    R --> I
    F --> I
    I --> H["Validation par une personne habilitée"]
    H --> S["Ordre de travail et planning"]
    H --> T["Historique et rapport"]
    S --> T
    P --> Q[("SQLite et journal d’audit")]
```

Le registre associe un chemin, une version et une empreinte aux paquets de modèles. SQLite conserve les comptes, les cas et les décisions. Le serveur applique les permissions et contrôle les transitions. Les estimations d’impact utilisent les durées, montants et dépendances saisis par l’utilisateur. Les comparaisons entre réparation et remplacement gardent les hypothèses visibles et signalent les marges qui se chevauchent. Le planning vérifie les ressources et les pièces déclarées. Le module de suivi expose la qualité des entrées, la dérive lorsqu’elle est mesurable et le journal des actions.

La recherche documentaire restitue des extraits avec le document et la page physique. Un accès restreint s’applique aux documents privés. Les flux d’OCR et d’import suivent la procédure de déclaration, puis d’approbation par une autre personne. L’agent LangGraph consulte des outils existants selon ses permissions. Son mode à règles fonctionne localement. L’intégration facultative de Groq limite le fournisseur à un rôle de planification et n’expose que les catégories et noms d’outils autorisés. La question, les documents et les résultats des outils restent sur le poste dans ce flux. Une décision d’approbation exige l’action explicite d’une personne habilitée dans le parcours serveur.

Sources — [architecture de la plateforme](../../architecture/platform.md), [UML](../../architecture/uml.md), [contrats HTTP](../../../dashboard/README.md#local-api), [architecture MLflow](../../architecture/mlops.md).

## 5. Résultats scientifiques de référence

Ces résultats sont documentés dans le dépôt depuis décembre 2026. Ils décrivent les modèles gelés et les partitions de validation indiquées.

| Question | Résultat observé | Interprétation |
|---|---|---|
| Quels modes AI4I sont bien classés sur Validation ? | F1 de 0,94 pour HDF et 1,00 pour PWF et OSF | Les scores reflètent principalement la récupération des formules du benchmark simulé |
| L’usure TWF est-elle exploitable ? | F1 de 0,15, précision de 0,10, rappel de 0,33 sur six événements Validation | Un signal faible. Dans la zone d’usure observée avant les pannes Train, 5,1 % des 623 relevés déclenchent TWF |
| Le projet traite-t-il les événements aléatoires RNF ? | Une observation positive en Train et zéro en Validation. Aucun modèle | Les données disponibles ne permettent pas une évaluation exploitable |
| La photo est-elle informative ? | 87 % des anomalies repérées en validation répétée sur 219 images. Exactitude de 44 % pour le type, sur 66 images réservées | L’observation visuelle peut aider à examiner une pièce. L’identification précise du défaut demeure fragile |
| Quelle utilité pour le score SCANIA ? | À 5 % de charge de revue, 31 réparations retrouvées sur 120, contre 4 avec l’âge seul | Résultat de classement sur 4 681 véhicules réservés. Au seuil opérationnel proposé, 18 alertes correctes parmi 54 dont l’issue est connue sur le sous-ensemble d’évaluation |
| Les probabilités de survie sont-elles utilisables ? | C-index de 0,747 pour Cox PH et 0,748 pour Weibull AFT. Zéro candidat sur quatre satisfait les critères de calibration | Les courbes décrivent un classement et des horizons exploratoires. Test officiel fermé |

Le C-index et la précision moyenne renseignent sur la discrimination. Une déclaration probabiliste demande un contrôle distinct de calibration. Les étiquettes simulées, les étiquettes d’images non expertisées et les événements de réparation empêchent d’extrapoler ces mesures à des pannes physiques d’atelier.

Sources — [rapport scientifique](../../modeling/evaluation_report.md), [audit TWF](../../modeling/ai4i_twf_audit.json), [évaluation finale des modèles](../FINAL_MODEL_EVALUATION.md).

## 6. Résultats documentaires et recette

### Références historiques

Le corpus industriel comprend quatre manuels en anglais et 592 passages. L’évaluation précédente documente 25 extraits conformes à leurs pages. Le dernier jeu français indépendant donne deux bonnes premières pages sur dix et six refus corrects sur six cas hors sujet. Le dernier jeu anglais donne dix refus corrects sur dix. Les questions proviennent de l’équipe, ce qui limite la portée de l’étude. Le mode à règles de l’agent trouve les bons outils pour 22 des 28 nouvelles questions de son évaluation historique. Ce résultat porte sur le choix d’outils.

Le 23 décembre 2026, la recette du poste Hind consigne **26/26** contrôles d’interface, **17/17** étapes décisionnelles et **30/31** scénarios réussis. M5 reste non observé selon les critères d’accord entre le diagnostic et la photo. Le même ensemble de preuves recense **882 tests réussis**, **9 échecs**, **7 erreurs** et **13 tests sautés** sur ce poste. Les archives H1 privées expliquent les échecs et erreurs documentés. Le poste d’Asmaa, équipé de ces archives, consigne **911 tests réussis** sur la version finale historique `0dfbec2`.

Sources — [évaluation documentaire](../FINAL_RAG_EVALUATION.md), [évaluation de l’agent](../../architecture/agent.md), [recette historique](../FINAL_E2E_VALIDATION.md), [validation du poste Asmaa](../FINAL_RELEASE_READINESS.md).

### Vérifications locales du 29 décembre 2026

L’inventaire du poste de Hind a vérifié les quatre paquets du registre académique, les poids CLIP, les deux index documentaires et la source AI4I. Il a également authentifié l’archive Kaggle locale et les deux fichiers Train SCANIA disponibles hors dépôt. Les paquets historiques absents restent signalés séparément.

| Contrôle | Observation du 29 décembre | Portée |
|---|---|---|
| Recette API | 30 scénarios sur 31 réussis, zéro échec, M5 non observé | Parmi 66 photos de Validation, aucune prédiction de fissure n’a franchi la confiance requise pour M5. Les critères en vigueur s’appliquent |
| Parcours de décision | 17 étapes réussies sur 17 | La recette utilise une base dédiée et couvre le déroulement jusqu’au planning, rôles et journal inclus |
| Interface | 26 contrôles réussis sur 26 après correction de l’attente de rendu d’UI-22 | Premier passage à 25/26. La recette finale attend le rendu de la bibliothèque après redémarrage et conserve les assertions. Vingt-trois vues contrôlées à 1 440, 768 et 390 px, avec contrôle du focus du menu mobile |
| MLflow | 10 tests réussis sur 10 et 48 exécutions historiques importées | L’import relie les traces aux expériences existantes. Aucun entraînement n’a été lancé |
| Docker | Conteneur démarré et sain. Les quatre modules sont disponibles | OCR français et anglais contrôlé. Le processus tourne avec l’UID non privilégié 10001 |
| Réinférence AI4I | F1 macro de 0,773. Pour TWF, F1 de 0,154, 2 vrais positifs, 18 fausses alertes et 4 cas manqués | 1 497 relevés de Validation, paquets et seuils figés |
| Suite ML de départ sur le poste Hind | 512 réussis, 9 échecs et 7 erreurs liés à H1, 12 sautés et un échec de création de lien matériel dans le bac à sable | Le contrôle du lien matériel est passé lors d’un essai isolé hors du bac à sable. Les archives nécessaires à H1 restent indisponibles sur ce poste |

Sources — [audit et recette du 29 décembre](../RECETTE_2026-12-29.md), [procédure d’inventaire et de restauration](../../progress/artifacts.md).

### Évaluation indépendante de la recherche en français

Le nouveau jeu comprend 13 questions pour lesquelles des pages pertinentes ont été annotées et 12 questions hors corpus. Le tableau compare les méthodes sur ce même jeu. La présence d’une bonne page parmi les cinq premières compte chaque question une fois. Recall@5 considère la part des pages pertinentes retrouvées pour chaque question.

| Méthode | Bonne page au rang 1 | Une bonne page dans les cinq premières | MRR@5 | Recall@5 |
|---|---:|---:|---:|---:|
| Recherche lexicale de référence | 0/13 | 0/13 | 0 | 0 |
| Recherche dense expérimentale | 2/13 | 3/13 | 0,1923 | 0,1923 |
| Recherche hybride expérimentale | 2/13 | 3/13 | 0,1923 | 0,1923 |

Les trois méthodes refusent correctement les 12 questions hors corpus. Chaque candidat fournit cinq extraits et les cinq concordent avec la page citée. Les méthodes denses et hybrides améliorent le rang sur ce lot tout en laissant la majorité des questions sans bonne page dans les cinq premières. Le prototype expérimental reste désactivé dans l’application. Le petit nombre de questions et la couverture du corpus limitent la portée de l’évaluation. [Protocole et mesures détaillées](../../rag/multilingual_evaluation.md).

## 7. Protocole de recherche proposé

Toute expérience future demande un protocole approuvé avant entraînement. Le plan devra fixer la population, le découpage, les variables admissibles au moment de la prédiction, les baselines, le critère principal, les marges d’acceptation, la procédure d’incertitude et le responsable de l’ouverture éventuelle du Test.

| Priorité | Hypothèse à vérifier et dispositif | Critère d’analyse |
|---|---|---|
| TWF et RNF | Revoir le signal et le nombre d’événements. Réserver des blocs de la séquence simulée, fixer une séparation des plis et comparer le modèle à l’usure seule sur les mêmes partitions autorisées | Précision moyenne et courbes précision-rappel par mode. Intervalles tenant compte de la rareté et du regroupement. Seuil de puissance fixé au protocole |
| Type visuel | Faire relire les étiquettes avec un protocole d’accord entre experts et grouper les quasi-doublons avant tout découpage | F1 macro, sensibilité par classe, couverture de l’abstention et exactitude conditionnelle sur les réponses |
| Fausses alertes SCANIA | Comparer les classements sur les mêmes véhicules et les mêmes budgets de revue. Conserver un horizon et une politique de censure définis à l’avance | Rappel à budget fixe, précision des cas à issue connue, charge totale et intervalle de différence apparié par véhicule |
| Survie et calibration | Séparer la sélection du modèle, la calibration et l’évaluation. Vérifier la vraisemblance face à une référence sans capteurs et examiner la calibration par horizon et sous-groupe | Brier avec traitement de la censure, calibration par horizon et critères d’arrêt préétablis. L’accès au Test reste conditionné à l’accord et au franchissement des seuils |
| Recherche documentaire | Figer un nouveau jeu bilingue, annoter les pages admissibles et figer les méthodes avant la mesure | Recall@K, MRR, fidélité des citations et exactitude des refus. Publier les dénominateurs et les exemples d’erreur autorisés |

Les comparaisons avant/après emploient les mêmes partitions et définitions. Les changements de modèle, d’index approuvé ou de portée des données demandent une nouvelle preuve de provenance. Le présent rapport décrit le protocole proposé sans entraîner de modèle ni ouvrir de partition protégée.

## 8. Contributions et conclusion

**Hind HILAL** a notamment contribué aux audits de provenance, aux études de survie SCANIA, à la recherche documentaire avec citations, à l’intégration web, à l’explication des modes et à la recette dans un navigateur. **Asmaa EL RHERARI** a notamment contribué au protocole AI4I et au paquet H1, à la chaîne SCANIA protégée, à la recherche OpenCLIP, à l’agent LangGraph, à MLflow, aux règles d’aide à la décision et à la validation sur un second poste. L’historique Git détaille les travaux de chacune et les relectures croisées.

Le prototype permet d’étudier et de démontrer une chaîne complète d’aide à la décision dans laquelle l’opérateur peut examiner les raisons d’un score, reconnaître une preuve insuffisante et transmettre une proposition à une autre personne. Une qualification industrielle exigerait des mesures et des événements expertisés du site visé, une validation prospective, une calibration adéquate et des règles approuvées par l’exploitant. Les limites et les résultats négatifs font partie de la démonstration.

Sources — [contributions documentées](../HIND_HILAL_CONTRIBUTIONS.md), [limites scientifiques](../FINAL_LIMITATIONS.md), [guide de soutenance](../FINAL_DEMO_GUIDE.md).
