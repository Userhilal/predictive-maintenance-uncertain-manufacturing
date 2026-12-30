# Explicabilité et incertitude : renforcement ciblé

## Résultat

Les moteurs scientifiques existaient déjà ; aucun n’a été réimplémenté. Corrections de présentation et de propagation uniquement : suppression du vocabulaire causal, avertissement sur les coalitions de Shapley, masquage des scores d’abstention dans les rapports, contrôles de saisie What-if alignés sur le serveur, libellés de quantiles SCANIA et limites transmises à l’agent.

Référence b1bdcf2. Aucun entraînement, recalibrage, seuil, règle OOD, poids ou modèle modifié. Aucun Test protégé, appel Groq ou modification des configurations/index/preuves RAG et de l’évaluation Groq. Les nouveaux tests emploient Validation autorisée et des scénarios hypothétiques explicitement désignés ; ils ne sont pas des mesures industrielles ni une évaluation prédictive indépendante. [Protocole](PROTOCOL.md).

## Audit différentiel et vérifications existantes

| Mécanisme | Observation et preuve |
|---|---|
| Multimode : explication locale | Valeurs de Shapley exactes sur les cinq mesures avec type de produit fixe et référence aux médianes Train ; leur somme reconstitue score moins référence. Tests numériques existants et nouveaux réussis. Ce n’est pas TreeSHAP, ni un effet causal d’intervention. Certaines coalitions mélangent des températures/couples non observés ; l’avertissement est désormais explicite. |
| Binaire historique : TreeSHAP compatible | Test `test_actual_shap` sur trois lignes autorisées : contrat de classe positive, référence et erreur d’additivité respectés. Modèle/contrat/explications historiques vérifiés, sans réentraînement. Cette explication du score brut RF n’est pas une décomposition additive après sigmoid. |
| SHAP global et local archivés | `test_saved_evidence_when_available` a réellement passé (aucun saut), vérifiant le manifeste C/D,42 fichiers, cartes locales et agrégats de permutation. Expérience globale historique sur1497 Validation conservée, pas réexécutée. [Rapport original](../modeling/ai4i_step513_cd_results.md). Les classements globaux du binaire ne sont pas attribués artificiellement au multimode servi. |
| Global du multimode | Importance enregistrée existante et référence d’entraînement vérifiées par les tests d’intégration ; aucune nouvelle importance globale SHAP multimode annoncée. |
| OOD du multimode | Plages marginales, écart de température et distance conjointe déjà gelés. Abstention et absence de contributions hors domaine ; courbes What-if interrompues. Pas une garantie de détection universelle d’anomalies ou de faisabilité physique. |
| Manquants | Pas d’imputation silencieuse. Le formulaire What-if rejetait déjà un champ vide ; ce comportement est préservé et vérifié dans Edge. Les mesures invalides sont refusées par le serveur, et les négatifs/zéros non admis sont maintenant signalés avant requête. |
| Désaccord et contradictions | Votes des membres donnent un statut UNCERTAIN, distinct d’un intervalle de confiance. Fusion mesures/image par règles, sans moyenne ni machine commune ; contradiction et OOD remontent en incertitude élevée et revue humaine. Tests agent et intégration existants conservés. |
| Refus et escalade | OOD : pas de décision opérationnelle automatique ; agent HIGH et human_review.required. RNF reste non pris en charge, proposition soumise à une personne, aucun outil d’approbation ajouté. |

AI4I2020 est un benchmark simulé par ses auteurs. Aucune correspondance avec les images Kaggle ou les véhicules SCANIA n’est supposée. La vérification des preuves archivées n’en fait pas une validation humaine ou un Test indépendant.

## Comparaison avant / après

| Sujet | Avant | Après |
|---|---|---|
| Barres de contribution |« aggrave/protège », portée peu visible|« augmente/diminue le score », unités de score et arrondis, absence de causalité, référence fixe et coalitions potentiellement hors support ;20 barres accessibles observées |
| Rapport OOD, scénario couple500 hypothétique |Quatre scores numériques affichés malgré ABSTAINED|Zéro score numérique affiché ; quatre abstentions et RNF masqués par « — ». Prédiction brute conservée ; pas de nouvelle décision |
| Rapport sans explication OOD |« Aucune défaillance prédite » pouvait suggérer une absence de panne|« Aucune explication retenue hors du domaine du modèle » |
| What-if |Contrôles physiques seulement serveur pour les négatifs|Contrôle de positivité du contrat côté interface, valeur manquante toujours refusée ; domaine conjoint vérifié par le serveur, sans nouveau seuil |
| Agent |Limites du score et votes déjà présents|Doute EXPLANATION_SCOPE dans la sortie structurée, visible au dashboard ; aucun changement des prompts ni des outils RAG |
| Survie |« Intervalle du modèle » malgré quantiles non calibrés|« Quantiles du modèle », explicitement pas un intervalle de confiance, couverture individuelle non validée ; même message dans agent et rapport |

[Avant](before.json), [après](after.json). Le couple500 est une sonde de fonctionnement choisie avant mesure, pas un relevé observé ni un exemple utilisé pour modifier le domaine. Les prédictions, contributions et seuils numériques n’ont pas changé. Les scénarios procédé plus froid que l’air sont hors support de ce benchmark ; cela n’est pas qualifié d’impossibilité physique universelle.

## Sens des grandeurs et limites par source

-  **Score multimode** : score non calibré de classement/alerte ; le vote des membres décrit leur désaccord, sans couverture statistique ou probabilité fiable. TWF demeure peu performant et dépend de l’aléa introduit par les auteurs ; ses avertissements de faible fiabilité restent affichés. RNF n’a pas de modèle exploitable : aucun résultat ou signature visuelle inventé.
-  **Binaire historique** : probabilité calibrée sur benchmark simulé uniquement, sans transport garanti vers une usine. Le TreeSHAP porte sur le score brut du RF, pas sur des contributions transformées terme par terme par la sigmoid.
-  **Vision** : anomalie visible et classe de défaut restent distinctes ; classification de type faible et collection susceptible de biais. Une image ne confirme pas chaleur, puissance, gravité, causalité ou urgence. Filtre hors sujet et qualité ne sont pas un certificat OOD universel. Aucune fusion numérique avec les mesures, aucun lien de machine démontré. Droits et vérité terrain restent ceux de l’audit existant.
-  **SCANIA** : score de risque non probabiliste et fausses alertes importantes ; quantiles/horizons de survie non calibrés. q10/q90 ne sont pas un intervalle de confiance individuel validé. Cible : réparation enregistrée, pas durée de vie physique. Extrapolation et borne au-delà du suivi sont averties, pas masquées.
-  **What-if** : changement mathématique de mesure, pas action industrielle recommandée ni preuve d’évitement de panne. Le modèle n’identifie pas les contraintes physiques complètes ni les effets couplés d’un réglage. Les validations de positivité sont celles du contrat d’entrée existant ; elles ne déclarent pas qu’une machine arrêtée serait physiquement impossible.

## Validation exécutée

- 31 tests scientifiques : SHAP global/local historique, incertitude AI4I et audit survie ; tous réussis en7,93s, trois avertissements SHAP préexistants de dépréciation Matplotlib. Aucun saut.
- 249 tests d’intégration réussis en144,30s ;101 tests agent réussis en70,53s. Aucun échec ni saut sur le poste authentique.
- Neuf contrôles ciblés supplémentaires après clarification des notes SCANIA réussis en12,36s (57 cas hors sélection explicitement deselected). Ils recoupent les suites et ne s’additionnent pas comme nouveaux tests indépendants.
- Nouveaux tests utilisant des modèles authentiques conditionnés à leur présence dans l’environnement local, selon le contrat existant du dépôt. Sur CI publique sans poids privés, cette précondition est signalée ; aucun modèle privé committé pour contourner ce manque.
- Vrai Edge desktop sur http://127.0.0.1:8771/ :20 contributions accessibles, manquant et négatif rejetés, OOD affiché sans réponse exploitable, portée XAI visible via l’agent déterministe, aucun runtime error. Seconde visite : quantiles et avertissement de couverture visibles. [Preuve XAI](ui_validation.json), [preuve survie](ui_survival.json).
- Propagation actuelle des quantiles vérifiée sur le serveur QA rechargé et un rapport reconstruit de sa relecture locale ; aucun identifiant de véhicule publié. [Preuve](survival_propagation.json).

Le serveur QA8771 a été rechargé seul après les derniers libellés ; instances utilisateur et Groq8768 préservées. Aucun appel distant requis. Les captures et bases locales restent sous `data/processed/xai_validation/`, hors Git. Les exports des preuves JSON ne contiennent aucun secret ou document privé.

## Limites restantes et décision

Amélioration démontrée de cohérence et lisibilité, pas de performance prédictive, calibration ou détection OOD. Aucune nouvelle probabilité, bande d’incertitude ou conclusion causale. Le choix de référence médiane et les coalitions non physiques limitent la portée des Shapley multimodes. Un affichage de somme arrondie peut différer légèrement du score affiché : les tests vérifient les valeurs brutes.

Tout futur changement de modèles, seuils, domaine OOD, calibration ou génération d’intervalles requiert son protocole et l’accord prévu, avec Test toujours protégé. Validation humaine RAG séparée. La revue de PR104 reste nécessaire ; aucune fusion ni release.
