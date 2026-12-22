# Comparatif des solutions existantes

Pages publiques lues le 2026-12-22. « Non indiqué » veut dire : absent de la page lue. Cela ne prouve pas que le produit ne le
fait pas. Les affirmations des éditeurs n'ont pas été vérifiées.

## Produits et logiciels libres

| Besoin | IBM Maximo APM [1] | Siemens Senseye [2] | openMAINT [3] | Apache StreamPipes [4] | Maintenance Lab |
|---|---|---|---|---|---|
| Prévoir une panne | Oui, à partir de l'historique et de modèles | Modèles de comportement des machines | Non indiqué | Non indiqué, alertes par seuil | Oui, sur données simulées |
| Nommer le type de panne | Modes connus utilisés pour le diagnostic | Non indiqué | Non indiqué | Non indiqué | Oui : 4 modes sur 5, plusieurs à la fois |
| Photo de la pièce | Non indiqué | Non indiqué | Non indiqué | Non indiqué | Oui, facultative et expérimentale |
| Recommandations | Oui, avec IA | Oui, tirées de cas passés | Non indiqué | Non indiqué | Oui, avec document et page |
| Assistant en langage naturel | Agents IA mentionnés | Oui | Non indiqué | Non indiqué | Oui, local et facultatif |
| Impact et propagation | Risque métier et criticité | Non indiqué | Coûts et budgets de maintenance | Non indiqué | Oui, valeurs saisies par l'utilisateur |
| Réparer ou remplacer | Décisions de remplacement mentionnées | Non indiqué | Non indiqué | Non indiqué | Oui, critères et intervalles |
| Validation humaine tracée | Non indiqué | Non indiqué | Non indiqué | Non indiqué | Oui, deux personnes et journal chaîné |
| Capteurs en direct | Données IoT citées | Données des machines, sans détail | Non indiqué | Oui, c'est son rôle | **Non** |
| Lien avec un ERP ou une GMAO | Relié à l'exécution de la maintenance | Échange avec des logiciels de maintenance | C'est une GMAO | Non indiqué | **Non** |
| Preuve en usine | Gains annoncés par l'éditeur | Non indiqué | Sans objet | Sans objet | **Aucune** |
| Installation | Non indiqué | Cloud privé, abonnement | Logiciel libre AGPL | Sur ses serveurs, Apache 2.0 | Un seul ordinateur, sans envoi externe |

**SAP Asset Performance Management** relie modes de panne, analyse AMDEC et notifications de maintenance, d'après les extraits
publics de SAP [5]. La page du produit n'a pas pu être lue en entier, il n'est donc pas noté dans le tableau.

**Amazon Lookout for Equipment** détectait des anomalies sur capteurs. AWS l'a fermé aux nouveaux clients en octobre 2024 et a annoncé la fin du service
pour le 7 octobre 2026 [6]. Dépendre d'un service externe est un risque réel : c'est une raison de garder ce prototype local.

## Études sur les mêmes données

| Étude | Données | Résultat publié | Comparable au projet ? |
|---|---|---|---|
| Kharazian et al. [7] | SCANIA Component X | Présente les données et une matrice de coûts. Rater une panne coûte 200 à 500, une fausse alerte 7 à 10 | Aucun modèle de référence dans l'article |
| Dimidov et al., 2026 [8] | SCANIA, Test officiel | Coût total 37 733 avec XGBoost, contre 39 123 pour le meilleur résultat antérieur cité | **Non.** Le Test officiel est verrouillé ici, donc aucun coût n'est annoncé |
| Fiche UCI d'AI4I [9] | AI4I 2020 | Règles de création des cinq pannes | Oui : le projet vérifie ces règles sur Train et Validation |

Un bon score publié sur AI4I doit être lu avec prudence. Trois pannes sur cinq sont des formules, une est tirée au sort et
RNF ne dépend d'aucune mesure. Voir l'[audit scientifique](modeling/scientific_audit.md).

## Ce que le projet apporte, et ce qui lui manque

**Apport :**

- une réponse par type de panne, avec « incertain » et « hors du domaine » plutôt qu'une réponse forcée ;
- une photo facultative gardée séparée des mesures, sans fausse probabilité commune ;
- une chaîne complète et lisible : mesures, panne, impact, orientation, comparaison, planning, décision, rapport ;
- des règles de décision versionnées, avec la raison de chaque orientation ;
- des documents cités à la page, et un agent qui ne peut rien approuver.

**Manque, face à un produit industriel :** capteurs en direct, données d'une vraie usine, lien avec une GMAO, gestion des
stocks et des équipes, calibration validée, support et certification.

**Choix conseillé pour une usine :** garder la GMAO existante, collecter les mesures avec un outil dédié comme StreamPipes,
puis reprendre de ce prototype la partie décision et traçabilité, après validation sur ses propres données.

## Sources

1. [IBM Maximo APM, maintenance prédictive](https://www.ibm.com/products/ibm-maximo-asset-performance-management/predictive-maintenance-insights)
2. [Siemens, IA générative dans Senseye, 5 février 2024](https://press.siemens.com/global/en/pressrelease/generative-artificial-intelligence-takes-siemens-predictive-maintenance-solution-next)
3. [openMAINT, modules](https://www.openmaint.org/en/product/modules) et [licence](https://www.openmaint.org/en/download/license)
4. [Apache StreamPipes](https://streampipes.apache.org/)
5. [SAP APM, fonctions](https://www.sap.com/products/scm/apm/features.html) et [AMDEC dans SAP APM](https://blogs.sap.com/t5/supply-chain-management-blogs-by-sap/sap-asset-performance-management-fmea-failure-modes-effects-analysis/ba-p/13644442) : extraits de recherche seulement
6. [AWS, Lookout for Equipment](https://aws.amazon.com/lookout-for-equipment) et [solutions de remplacement](https://aws.amazon.com/blogs/machine-learning/preserve-access-and-explore-alternatives-for-amazon-lookout-for-equipment) : extraits de recherche seulement
7. [SCANIA Component X dataset, arXiv 2401.15199](https://arxiv.org/html/2401.15199v2)
8. [An Empirical Study on Predictive Maintenance for Component X, arXiv 2606.12486](https://arxiv.org/html/2606.12486)
9. [AI4I 2020, UCI](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset)
