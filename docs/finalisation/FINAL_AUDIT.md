# Audit initial et état final

> Document du 23 décembre, gardé comme historique. **L'état actuel est dans [FINAL_DEEP_AUDIT.md](FINAL_DEEP_AUDIT.md).**

Audit du 2026-12-23. Branche `hind/finalisation-soutenance`, issue de la branche d'Asmaa à `da2fc69` ([demande de fusion 99](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/99)). `main` est à `1874674`.

## Environnement constaté

| Élément | Constat |
|---|---|
| Ordinateur | Intel i7-1255U, 15,6 Go de mémoire, environ 20 Go libres sur le disque (96 % occupés) |
| Système | Windows 11, Python 3.11.9, Docker Desktop 29.3.1 avec WSL 2 |
| Dépôt | Public. 5 tickets ouverts : 2, 3, 43, 54 et 56. Aucune version publiée |
| Modèles | 4 sur 4 présents, empreintes conformes : [FINAL_ARTIFACT_MANIFEST.json](FINAL_ARTIFACT_MANIFEST.json) |
| Absents de ce poste | Paquet H1, données SCANIA Train brutes, deux anciens paquets. Aucun n'est utilisé par les parcours principaux |
| DVC | Non utilisé. Les empreintes SHA-256 du registre remplissent ce rôle |

Les autres programmes du poste, dont un ancien tableau de bord et d'autres projets Docker, n'ont pas été touchés.

## Matrice

« Avant » décrit `da2fc69`. « Après » décrit cette branche.

| Fonctionnalité | Implémentation | Avant | Problème | Priorité | Action | Après | Preuve |
|---|---|---|---|---|---|---|---|
| Documents confidentiels | `src/rag/library.py`, `src/reports.py` | BROKEN | Titre visible sans compte | P0 | Filtre sur le serveur, y compris pour les anciens rapports | VERIFIED | UI-19, `test_library.py` |
| Propositions en attente | `src/store.py` | BROKEN | Un visiteur pouvait annuler une proposition | P0 | Auteur ou approbateur seulement | VERIFIED | `test_platform.py`, `test_planning.py` |
| Noms des personnes | `dashboard/platform_api.py` | BROKEN | Lisibles sans compte | P0 | Masqués pour un visiteur | VERIFIED | `test_simulation_and_follow_up.py` |
| Requêtes mal formées | `dashboard/server.py` | BROKEN | 8 connexions coupées sur environ 950 essais | P1 | Erreurs 400 ou 500 en JSON | VERIFIED | Tests de non-régression |
| Limite de débit | `dashboard/server.py` | MISSING | Aucune | P1 | 600 envois et 30 connexions par minute | VERIFIED | Test dédié |
| Prolonger une intervention commencée | `src/decision_support/planning.py` | BROKEN | Refusée, « date déjà passée » | P1 | Contrôle depuis le début réel | VERIFIED | `test_planning.py` |
| Diagnostic AI4I | `src/manufacturing` | VERIFIED | TWF faible, limite des données | P1 | Cause mesurée, aucun réglage | VERIFIED | M1 à M3, [évaluation](FINAL_MODEL_EVALUATION.md) |
| Explication d'un résultat | `src/manufacturing/predict.py` | FUNCTIONAL BUT INCOMPLETE | Effet d'une mesure à la fois | P2 | Valeurs de Shapley exactes, importance globale | VERIFIED | UI-04, écart d'additivité 2e-16 |
| Simulation « et si » | `dashboard/simulate.js` | MISSING | — | P2 | Ajoutée | VERIFIED | UI-05 |
| Photo | `src/prediction/vision` | FUNCTIONAL BUT INCOMPLETE | 44 % sur le type, droits non vérifiés | P2 | Inchangée, limites affichées | FUNCTIONAL BUT INCOMPLETE | M4 à M7, M12, M13 |
| Flotte SCANIA | `src/fleet.py` | VERIFIED | Calibration 0 sur 4 | P1 | Inchangée | VERIFIED, calibration BLOCKED WITH EVIDENCE | S1 à S15 |
| Recherche en français | `src/rag/french.py` | BROKEN | 2 réponses sur 10 questions nouvelles | P1 | Vocabulaire et mots inconnus nommés | FUNCTIONAL BUT INCOMPLETE : toujours 2 sur 10 | [Évaluation](FINAL_RAG_EVALUATION.md) |
| Recherche en anglais | `src/rag/manufacturing.py` | VERIFIED | — | — | Contrôlée après le changement | VERIFIED | [Évaluation](FINAL_RAG_EVALUATION.md) |
| Agent | `src/agent` | VERIFIED | Ne connaissait pas les stocks | P2 | Outil `check_resources` | VERIFIED, mode règles | UI-16, UI-17 |
| Ressources et stocks | `src/store.py`, `dashboard/resources.js` | MISSING | — | P2 | Déclarations, pénuries, conflits | VERIFIED | UI-08, UI-12 |
| Suivi et dérive | `src/monitoring.py` | MISSING | Suivi technique seulement | P2 | Qualité, dérive, scores | VERIFIED | UI-20 |
| Sauvegarde | `src/backup.py` | MISSING | Copie manuelle | P2 | Créer, vérifier, restaurer | VERIFIED | Test et essai réel |
| Docker | `Dockerfile`, `compose.yaml` | FUNCTIONAL BUT INCOMPLETE | Jamais lancé avec les quatre modèles. Photos muettes | P1 | Poids CLIP montés, absence annoncée | VERIFIED | [docker.json](preuves/docker.json) |
| Contrôle de l'interface | `scripts/run_interface_check.py` | MISSING | Vérifications à la main | P1 | Contrôle automatique dans un vrai navigateur | VERIFIED | [interface_check.json](preuves/interface_check.json) |
| RNF | — | NOT APPLICABLE | Aucune mesure ne l'explique | — | Affiché « non pris en charge » | NOT APPLICABLE | M9 |
| AI4I G2, Test officiel SCANIA | — | BLOCKED WITH EVIDENCE | Accord ou calibration manquants | — | Rien, par protocole | BLOCKED WITH EVIDENCE | [Limites](FINAL_LIMITATIONS.md) |
| Groq | `src/rag/groq.py` | BLOCKED WITH EVIDENCE | Aucune clé sur ce poste | P3 | Mode sans modèle de langage contrôlé | BLOCKED WITH EVIDENCE | UI-16 |

## Aucune fonction cachée

Le contrôle ouvre les 23 vues de l'application sur trois tailles d'écran. Il ne trouve aucun bouton sans nom ni aucune erreur. Les anciennes routes de recherche (`/api/ai4i`, `/api/scania/predict`) demandent des paquets facultatifs et restent accessibles dans **Administration**, onglet **Outils**.
