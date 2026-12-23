# Contributions de Hind HILAL

Relevé fait le 2026-12-23, après la fusion de la demande 100, dans l'historique Git et les demandes de fusion. Le projet est un travail à deux : la dernière partie décrit celui d'Asmaa EL RHERARI.

## En chiffres

| Source | Hind HILAL | Asmaa EL RHERARI |
|---|---:|---:|
| Demandes de fusion acceptées | 58 | 15 |
| Demandes fermées sans fusion | 15 | 0 |

**Le nombre de commits ne mesure pas la valeur d'un travail.** Les découpages sont très différents. Les 15 demandes fermées de Hind sont surtout des études SCANIA, regroupées ensuite dans les demandes 84, 95 et 97.

Le développement récent a été fait avec l'assistant Claude Code, chez les deux auteures. Les commits concernés portent la mention `Co-Authored-By`.

## Réalisations et preuves

| Domaine | Contribution | Preuves |
|---|---|---|
| Données | Collecte, audit et nettoyage des trois sources, découpages sans fuite, contrats de données | Demandes 1 à 63, dossier `docs/datasets/` |
| SCANIA | Survie Cox et Weibull, incertitude, calibration censurée, règles d'arrêt avant le Test | Demandes 78, 80, 84 et 95, `docs/modeling/scania_*.md` |
| Documents | OCR contrôlé par les droits, index SCANIA, réponses avec citation vérifiée | Demande 79, `8b155df`, `fc4227c`, `cb88cae` |
| Plateforme | Diagnostic des pannes, photo, relecture de flotte, centre de décisions, rapports, comptes et journal | Demande 97, `f115b39`, `8e0a925`, `2ab8e85` |
| Évaluation | Mesures AI4I, SCANIA et documents, validation répétée des photos | `063cc81`, `cd9c925` |
| Robustesse Windows | Port occupé, rafales de connexions, fins de ligne | Demande 98, `26050c1`, `ec30cc0` |
| Relecture | Contrôle complet de la demande 99, deux défauts de sécurité trouvés | [Relecture](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/99#pullrequestreview-6475345805) |
| Finalisation | Sécurité des documents et des décisions, simulation, contributions exactes, stocks, dérive, sauvegarde, contrôle dans un navigateur | `a442278`, `61aefa9`, `ac0fa77`, `6824672` |

## Défendre ces choix devant le jury

**Pourquoi le Test officiel SCANIA est-il resté fermé ?** J'ai écrit la règle avant les calculs : pas d'ouverture sans calibration acceptée. Aucun des quatre candidats n'a passé la règle. Ouvrir le Test quand même aurait rendu son résultat inutilisable.

**Pourquoi l'apprentissage de survie ?** Beaucoup de véhicules quittent l'étude avant toute réparation. Un classificateur simple les compterait à tort comme sains. La censure en tient compte.

**Comment expliquez-vous une prédiction ?** Cinq mesures donnent 32 combinaisons. Je les calcule toutes : les valeurs de Shapley sont exactes et leur somme redonne le score.

**Pourquoi ne pas améliorer TWF ?** Parce que l'information n'est pas dans les données. Dans la zone d'usure concernée, 5 % des machines tombent en panne et aucune autre mesure ne les distingue.

**Comment empêchez-vous une décision automatique ?** L'agent n'a pas d'outil pour approuver, et le serveur refuse que l'auteur d'une proposition la valide.

**Qu'avez-vous mesuré qui n'a pas marché ?** La recherche en français. Mon vocabulaire réussit sur les questions vues, mais seulement 2 fois sur 10 sur des questions nouvelles. J'ai gardé ce chiffre.

**Quel défaut avez-vous trouvé dans le projet ?** Le titre d'un document confidentiel restait lisible sans compte. Je l'ai trouvé en relisant la demande 99, puis corrigé sur le serveur avec un test.

## Contributions d'Asmaa EL RHERARI

| Domaine | Contribution | Preuves |
|---|---|---|
| AI4I | Protocole, comparaison des modèles, calibration, explicabilité, paquet H1 portable | Demandes 64 à 75 |
| SCANIA | Chaîne protégée, modèles temporels, incertitude | Demande 76 |
| Photos | Recherche OpenCLIP hors ligne et sensibilité | Demande 77 |
| Agent et MLOps | Agent LangGraph, historique MLflow, suivi technique, Docker | Demande 99, `33d8c0e`, `6d2dc8d` |
| Décision | Impact, propagation, orientation, réparer ou remplacer, planning, bibliothèque de documents | Demande 99, `aaf1cb4` |
| Relecture finale | Conflit avec le modèle H1 gelé trouvé et corrigé, noms des ressources masqués, conflits de planning mieux signalés | Demande 100, `1608159`, `9d7294d` |
| Validation | Audit scientifique, recette complète sur un second ordinateur | `docs/modeling/scientific_audit.md`, `docs/acceptance/final/` |

La branche finale contient ces commits sans les modifier.
