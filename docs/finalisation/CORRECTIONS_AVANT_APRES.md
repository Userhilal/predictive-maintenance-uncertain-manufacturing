# Corrections, avant et après

Méthode : reproduire, trouver la cause, corriger, ajouter un test, relancer les suites. P0 critique, P1 majeur, P2 modéré, P3 mineur. **Aucun
défaut P0 trouvé.** Aucun test supprimé ni désactivé.

| # | Gravité | Défaut reproduit | Cause | Correction | Test |
|---|---|---|---|---|---|
| 1 | P1 | Erreur 500 sur une proposition ou un avancement | Valeur d'un mauvais type | `src/store.py` | `test_an_action_or_a_status_of_any_type…` |
| 2 | P1 | Intervention ouverte absente après 100 dossiers plus récents | Limite de lecture | Travaux ouverts d'abord, jamais coupés | `test_an_open_intervention_stays_visible…` |
| 3 | P2 | Agent en erreur si deux interventions ont la même heure | Tri sur des objets | `src/agent/tools.py` | `test_two_interventions_at_the_same_time…` |
| 4 | P2 | Diagnostic en 0,9 s | Appel lent de la bibliothèque, répété | Lecture directe des arbres | `test_reading_the_trees_directly_changes_no_bit…` |
| 5 | P1 | Questions en français sans réponse | Verbes conjugués et mots proches inconnus | `src/rag/french.py` | `test_the_measured_quality_of_the_served_search…` |
| 6 | P1 | 13 questions mal comprises par l'agent | Aucun outil pour le dossier, contexte ignoré | 4 outils, contexte, définitions | `test_case_questions.py` |
| 7 | P1 | Dossier et conversation perdus d'une page à l'autre | État gardé dans la page seulement | `journey.js`, adresses par étape | Contrôle dans le navigateur |
| 8 | P1 | Phrase de Groq : une panne sans modèle « existe » | Règle absente | Phrase rejetée | `test_a_failure_without_a_model…` |
| 9 | P2 | Explication : méthode d'abord, un seul facteur sur deux | Ordre des faits | `src/agent/tools.py` | `test_an_explanation_starts_with_the_result…` |
| 10 | P1 | Chemin personnel dans le refus d'un PDF | Message de la bibliothèque recopié | `src/rag/extract.py` | `test_a_damaged_pdf_is_refused…` |
| 11 | P2 | Rapport de flotte sans planning | Champs absents | `src/reports.py` | `test_a_fleet_report_shows_the_planned_intervention` |
| 12 | P2 | « Facteurs du score » pour une explication de survie | Libellé commun | `src/dossier.py` | Contrôle dans le navigateur |
| 13 | P2 | Conversation gardée après la fin d'une session | Copie ignorée, pas effacée | `agent.js` | Relecture |
| 14 | P2 | Première page sans action | — | `/api/overview` | `test_dossier.py` |
| 15 | P3 | Colonnes et libellés mal placés | Style | `app.css` | Captures |

## Mesures

| Mesure | Avant | Après |
|---|---:|---:|
| Tests réussis | 1 096 | 1 159 |
| Attaques sans effet | 38 sur 41 | 41 sur 41 |
| Recherche, jeu de contrôle | 3 sur 18 | 13 sur 18 |
| Diagnostic complet | 908 ms | 51 ms |
| Scores, seuils, modèles | — | Identiques |

## Second audit

Une relecture de tous les changements, après les corrections, a trouvé les défauts 9, 10, 12 et 13. Ils ont été corrigés, puis les suites et
les scénarios ont été relancés.
