# Maintenance Lab · Suivi technique

> Suivi historique de la branche `codex/pfa-finalisation`. L'état actuel est dans [l'audit final](FINAL_AUDIT_AND_COMPLETION_TRACKER.md).

Base locale propre `1d8b3a7`, branche `codex/pfa-finalisation`. Les preuves de cette reprise sont conservées sous `data/processed/app/engineering-*`. Les partitions protégées, les paquets gelés et les jeux d’évaluation précédents restent sous leurs contrôles d’origine.

| Tâche | Priorité | Statut | Cause et solution | Fichiers et preuves / blocage |
| --- | --- | --- | --- | --- |
| A · Reprise Git et services | P0 | COMPLETED | Comparaison du HEAD, des refs et des preuves historiques. `origin/main` confirme `67b363b`. Le serveur Windows, MLflow et Docker répondaient à la reprise. | `git status -sb`, `git ls-remote`, HTTP 200 ports 8765, 5000 et 8796 |
| B · Restauration H1 | P0 | IN_PROGRESS | Rechercher les archives d’origine et vérifier les empreintes avant toute restauration. | Inventaire local, manifestes gelés et preuves privées |
| C · Réévaluation ML | P1 | IN_PROGRESS | TWF et RNF manquent d’événements informatifs. SCANIA conserve censure et statut exploratoire. Vérifications sur les données autorisées et protocoles avant expérience. | Modèles figés, Validation AI4I et Train SCANIA authentifiés |
| D/H/I · Incertitude, explications et décisions | P0 | IN_PROGRESS | Les critères décrivaient un accord avec des mesures manquantes et utilisaient un budget partiel comme s’il était complet. Qualification explicite des éléments disponibles et restitution dans l’interface et les rapports. | `src/decision_support/`, `src/reports.py`, `dashboard/assessment.js`, tests d’impact |
| E · Vision et M5 | P1 | IN_PROGRESS | Rejouer l’acceptation sur l’archive Kaggle authentifiée et conserver les seuils figés. | Recette et preuves visuelles locales |
| F · Recherche française | P0 | IN_PROGRESS | Le candidat précédent a une couverture limitée. Mesurer les méthodes avec réglage séparé et validation indépendante. | Scripts et rapports d’évaluation RAG |
| G · Agent et conversations | P0 | IN_PROGRESS | Renforcer le contexte local, l’isolement, l’exécution des outils et la résilience. | `src/agent/`, vues et tests agent |
| G · Groq Free en production de test | P1 | BLOCKED | L’option distante est différée pour ce sprint à la demande de l’utilisatrice. | Aucun `.env` configuré au départ, aucun appel d’inférence distant |
| J · Frontend | P1 | IN_PROGRESS | Rendre l’orientation et le suivi lisibles avec des états explicites. | Rejeu en navigateur sur trois tailles et scénario historique |
| K · Robustesse et sécurité | P0 | IN_PROGRESS | Un échec SQLite pouvait perdre les compteurs. Reprise des écritures et logs limités au type d’erreur. | `src/telemetry.py`, `dashboard/server.py`, tests et audit de dépendances |
| L · Windows et Docker | P1 | IN_PROGRESS | L’état HTTP du serveur ne vérifiait pas les modules chargés. Contrôle de disponibilité local et refus anticipé des ports occupés. | `scripts/start_platform.ps1`, `/api/readiness`, vérification HTTP sur les deux déploiements |
| M · Recette intégrée | P0 | IN_PROGRESS | Rejouer les groupes de tests actuels et les scénarios authentiques. | Journaux de suites, inventaire et recettes locales |
| GitHub · Publication et CI distante | P1 | NOT_APPLICABLE | La branche et les preuves restent locales pour ce sprint. | Profil public et contrôles de conflit exécutables localement |

Les travaux sur les supports de soutenance sont hors périmètre.
