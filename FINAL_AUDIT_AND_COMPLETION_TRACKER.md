# Audit final et suivi

> Suivi de la consolidation, gardé comme historique. État actuel : [audit final intégral](docs/finalisation/FINAL_DEEP_AUDIT.md).

État au 30 décembre 2026, branche locale `consolidation/pfa-finale`. Statuts : `TODO`, `IN_PROGRESS`, `COMPLETED`, `BLOCKED`, `NOT_APPLICABLE`.

**Verdict : le logiciel est prêt pour la soutenance et pour une revue. La version `v1.0.0` n'est pas prête à publier.** Il manque la licence, la
revue d'Asmaa et le contrôle de l'image Docker. Les limites scientifiques restent entières et sont écrites dans [les limites](docs/finalisation/FINAL_LIMITATIONS.md).

## Vérifications sur la branche consolidée

| Contrôle | Résultat | Preuve |
|---|---|---|
| Intégration, API, sécurité | 269 réussis | `tests/integration` |
| Agent | 114 réussis, 1 sauté : paquet H1 privé absent | `tests/agent` |
| Recherche documentaire | 72 réussis | `tests/rag` |
| MLflow | 10 réussis | `tests/mlops` |
| Protocole du navigateur | 10 réussis | `browser_protocol.test.mjs` |
| Prédiction et préparation | 513 réussis, 12 sautés, **9 échecs et 7 erreurs** : archives H1 absentes de ce poste | [Fichiers manquants](docs/progress/artefacts_manquants_hind.md) |
| Interface, navigateur réel, trois tailles | 28 sur 28 | [interface_check.json](docs/finalisation/preuves/2026-12-30/interface_check.json) |
| Modèles, de bout en bout | 30 sur 31, M5 non observé | [scenarios.json](docs/finalisation/preuves/2026-12-30/scenarios.json) |
| Décisions, de bout en bout | 17 sur 17 | [decision.json](docs/finalisation/preuves/2026-12-30/decision.json) |
| Situations dégradées | 14 sur 14 | [robustness.json](docs/finalisation/preuves/2026-12-30/robustness.json) |
| Requêtes mal formées | 776 envoyées, 0 erreur interne, contre 4 avant correction | Tests de non-régression dans `test_dashboard_http.py` |
| Lanceur Windows | Application et MLflow démarrés puis arrêtés | `scripts.start_platform --check` |
| Docker | **Non rejoué** : Docker Desktop ne démarre pas sur ce poste | Voir plus bas |

## Suivi par module

| Module | Fonctionnalité | État initial | Défaut identifié | Sévérité | Cause racine | Correction | Fichiers | Tests | Résultat et preuve | Statut |
|---|---|---|---|---|---|---|---|---|---|---|
| Git | Consolidation | Deux branches divergentes, 14 fichiers non enregistrés | Risque de perte | Haute | Travaux parallèles | Sauvegardes, puis fusion locale des trois branches | Tout le dépôt | Toutes les suites | `f6dd1db`, `b7845fb` | COMPLETED |
| Artefacts | Inventaire | Non comparé | 9 fichiers absents | Moyenne | Index multilingue créé chez Asmaa | Liste avec empreintes | `docs/progress/` | Comparaison SHA-256 | [Liste](docs/progress/artefacts_manquants_hind.md) | BLOCKED |
| Décisions | Fin d'intervention | La pièce utilisée revenait au stock | Stock faux | Haute | Le stock n'était jamais diminué | Sortie de stock dans la même transaction | `src/store.py`, `decisions.js` | 6 ajoutés, UI-25 | `e680356` | COMPLETED |
| Décisions | Annulation | Possible sans motif | Décision non justifiée | Moyenne | Aucun champ | Motif et compte rendu obligatoires | `src/store.py`, `src/reports.py` | Inclus | `e680356` | COMPLETED |
| Serveur | Requêtes mal formées | 4 erreurs 500 | JSON profond, numéro géant, caractère invalide | Moyenne | Exceptions non prévues | Refus en français | `server.py`, `platform_api.py` | 2 ajoutés | `e680356` | COMPLETED |
| Serveur | Base occupée ou abîmée | Erreur 500 ou trace Python | Message inutilisable | Moyenne | Exceptions SQLite non traduites | Réponse 503, arrêt propre | `server.py`, `backup.py` | 1 ajouté | `a555b24` | COMPLETED |
| Agent | Question sur un diagnostic | Réponse sur la photo absente | Réponse à côté | Haute | Plan par défaut | Le résultat enregistré vient d'abord | `planner.py`, `tools.py` | 3 ajoutés | `1d79ee2` | COMPLETED |
| Agent | Véhicule le plus à risque | Renvoyait à la documentation | Fonction absente | Moyenne | Aucun outil de classement | Outil `rank_vehicles` | `tools.py` | 1 ajouté | `1d79ee2` | COMPLETED |
| Agent | Planning, photo | Demandait une précision inutile | Réponse à côté | Basse | Activité exigée | Lecture directe | `planner.py` | 2 ajoutés | `1d79ee2` | COMPLETED |
| Agent | Panne d'un outil | Aucune trace | Diagnostic impossible | Moyenne | Exception silencieuse | Journal sans le texte saisi | `tools.py`, `telemetry.py` | 1 ajouté | `1d79ee2` | COMPLETED |
| Agent | Données envoyées à Groq | Coûts et noms possibles | Fuite possible | Haute | Tous les faits étaient partagés | Seuls les résultats des modèles partent, un appel par demande | `graph.py`, `llm.py` | Suite agent | `f6dd1db` | COMPLETED |
| Agent, RAG, Vision | Groq avec la clé de Hind | Non configuré | Aucun essai sur ce poste | Basse | Clé personnelle nécessaire | Clé chiffrée, trois services actifs après accord, état tiré de vraies réponses | `src/groq_settings.py`, `src/rag/groq.py`, `grounded_groq.py`, `scania.py` | 16 contrôles réels sur 16, puis essai dans le navigateur. Réponses en français instables | [Preuve](docs/finalisation/preuves/2026-12-30/groq_real_check.json) | COMPLETED |
| RAG | Mesure du rappel | Limitée à cinq pages | Rappel surestimé | Moyenne | Définition | Toutes les pages comptent : 0,882 au lieu de 0,907 | `evaluate_manufacturing_rag.py` | Suite RAG | `9555a6c` | COMPLETED |
| RAG | Empreintes | Différentes sous Windows | Preuves non reproductibles | Moyenne | Fins de ligne | Règles LF | `.gitattributes` | Comparaison SHA-256 | `9555a6c` | COMPLETED |
| RAG | Français | 2 bonnes pages sur 10 | Recherche par mots | Haute | Manuels en anglais | Deux essais mesurés, aucun promu | `docs/rag/` | Lots séparés | Annotation indépendante requise | BLOCKED |
| Données et modèles | Chiffres publiés | Non rejoués après fusion | Aucun écart numérique | — | — | Aucune | — | Recalcul AI4I, photos, flotte | 190 valeurs comparées | COMPLETED |
| Modèles | Usure de l'outil, aléatoire | F1 de 0,15, aucun modèle | Limite des données | Haute | Tirage au hasard dans le jeu, 1 seul exemple | Affichée partout | — | Audit scientifique | Limite, pas un défaut du logiciel | NOT_APPLICABLE |
| Flotte | Calibration | 0 candidat sur 4 | Aucune probabilité utilisable | Haute | Suivi censuré | Aucune sans protocole approuvé | — | — | Accord des deux auteures | BLOCKED |
| Explication | Hors domaine | Aucune explication affichée | Aucun | — | — | Vérifié en situation réelle | — | Robustesse | [robustness.json](docs/finalisation/preuves/2026-12-30/robustness.json) | COMPLETED |
| Vision | Scénario M5 | Non observé | Aucune photo authentique ne remplit les critères | Moyenne | Peu de photos | Critères inchangés | — | 31 scénarios | `NOT_OBSERVED` conservé | BLOCKED |
| Interface | Codes internes | `prediction:3`, `forest_physical` | Illisible, en anglais | Basse | Valeurs brutes | Noms en français | `reports.py`, `admin.js` | 1 ajouté | `66d2183` | COMPLETED |
| Interface | Modèles | « Cinq défaillances » | Une n'a pas de modèle | Moyenne | Texte trop affirmatif | « Quatre défaillances prédites » | `admin.js` | Interface | `66d2183` | COMPLETED |
| Lancement | Procédure | Trois scripts concurrents | Confusion | Moyenne | Ajouts successifs | Une commande principale | `start_platform.py` | Lanceur | `f6dd1db` | COMPLETED |
| Docker | Image consolidée | Contrôlée le 23 décembre | Non rejouée | Moyenne | Fichiers de communication bloqués dans Docker Desktop | Remède documenté | [Dépannage](docs/finalisation/FINAL_DEPLOYMENT_GUIDE.md) | `test_container.py` réussi | La CI construit aussi l'image | BLOCKED |
| Publication | `v1.0.0` | Non publiée | Licence absente | Haute | Décision des auteures | Notes prêtes | `CHANGELOG.md` | — | Accord explicite requis | BLOCKED |

## Temps de réponse

Intel Core i7-1255U, 16 Go de mémoire, une personne connectée. Médiane de 15 requêtes.

| Opération | Durée |
|---|---:|
| Démarrage de l'application | 6,3 s |
| Diagnostic complet | 294 ms |
| Simulation avec courbe | 764 ms |
| Recherche dans les manuels | 12 ms |
| Question à l'agent sur un diagnostic | 39 ms |
| Analyse d'un véhicule | 15 ms |

L'application occupe environ 590 Mo de mémoire. Huit personnes à la fois : 2,9 diagnostics par seconde, sans erreur.

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.check_robustness --output data/processed/app/robustness.json
```

## Ce qui dépend d'une personne

| Action | Qui |
|---|---|
| Envoyer les fichiers manquants par un lien privé | Asmaa |
| Relire la branche consolidée | Asmaa |
| Réparer Docker Desktop, puis lancer `docker compose up --build` | Hind |
| Annoter de nouvelles questions sans voir le moteur | Une personne extérieure de préférence. Asmaa et Hind ont réglé le moteur |
| Choisir la licence | Asmaa et Hind |
