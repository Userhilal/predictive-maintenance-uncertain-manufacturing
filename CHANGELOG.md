# Journal des changements

## `v1.0.0` · notes de version préparées

### Recette finale du 30 décembre 2026

- **Rapport à jour** : un rapport créé avant un nouvel événement est signalé à refaire, dans l'ordre du journal et non de l'horloge.
- **Agent, valeurs** : « et si le couple passait à 40 Nm ? » simule sans rien enregistrer. Deux valeurs pour une même mesure et une valeur négative sont redemandées.
- **Agent, limites** : le second véhicule d'une question est nommé au lieu d'être oublié. Le diagnostic nº 0 est refusé. Davantage de formulations d'approbation sont refusées.
- **Assistant** : une question proposée citait un véhicule qui n'existe pas. Elle demande maintenant les véhicules à inspecter.
- **Recherche** : trois mots du glossaire français ne servaient jamais. Deux nouveaux jeux de questions, dont un écrit sans regarder les réponses : 9 bonnes pages sur 16.
- **Rapports** : fiches lisibles sous 1 180 px, noms d'enregistrement sans cadre parasite ni mot coupé.
- **Interface** : un second clic retire une ressource, liens d'au moins 24 px de haut, question séparée du bouton « Rechercher ».
- **Diagnostic** : un relevé atypique n'est plus dit « absent de l'entraînement ». Le calcul prouve seulement qu'il est plus éloigné que tous les relevés d'entraînement.
- **Coûts** : les coûts indirects ont leur champ et leur nom français. Une durée saisie avec son action n'est plus annoncée comme manquante.
- **Démarrage** : deux lancements au même instant ne se gênent plus.
- **Contrôle** : `check_every_endpoint.py` appelle les 57 adresses de l'API avec des demandes valides et invalides.
- **Modèles** : aucun modèle, seuil ou calibration n'a changé.

### Expérience visuelle du 30 décembre 2026

- **Accueil** : moteur en coupe et camion animés, assistant en accès direct, étapes des interventions, résultats et risque de la flotte en graphiques.
- **Diagnostic** : jauge de chaque mesure dans le domaine connu du modèle, pièce concernée allumée sur le dessin, tous les scores face à leur seuil.
- **Inspection** : balayage pendant le vrai calcul, comparaison entre l'image et la carte, intensité et agrandissement.
- **Flotte** : poste de pilotage avec cadran de risque lié au relevé choisi, répartition des scores du parc, barres des horizons et des facteurs.
- **Assistant** : durée réelle d'attente, scores dessinés, outils appelés, pages citées. Une question reste possible depuis toutes les pages sans fermer le dossier.
- **Décisions** : étapes de chaque proposition, planning sur une ligne de temps, stock et coûts en barres.
- **Écran allégé** : la date, la phrase du bas de page et les états « Disponible » sont retirés. L'état des services revient seulement si l'un d'eux manque. Les rapports gardent la phrase sur la confirmation humaine.
- **Espace utilisateur** : la connexion passe en bas du menu latéral, avec avatar, nom, rôle et un menu (état des services, changement de compte, déconnexion). Il s'adapte au menu réduit et au téléphone. L'authentification ne change pas.
- **Espacements** : simulation, carte d'influence et une quinzaine d'autres blocs aérés. Le contrôle d'interface refuse un texte collé au bord de sa carte.
- **Honnêteté** : les dessins portent la mention « Illustration ». Aucune donnée simulée, aucun modèle ni seuil modifié.
- **Confort** : bouton de pause, respect du mouvement réduit, contraste d'au moins 4,5.

### Audit final du 30 décembre 2026

- **Dossier ouvert** : une barre suit le diagnostic ou le véhicule sur toutes les pages, avec ses cinq étapes et la prochaine action.
- **Première page** : ce qui attend quelqu'un, dans un ordre écrit, avec un lien vers chaque enregistrement.
- **Agent** : 26 outils au lieu de 22. Il lit le dossier, les priorités et le risque d'un véhicule, et explique les termes. Il donne le résultat avant la méthode.
- **Recherche** : 13 bonnes pages sur 18 questions de contrôle, contre 3.
- **Vitesse** : un diagnostic en 51 ms au lieu de 908 ms. Scores identiques au bit près.
- **Corrections** : deux erreurs 500, une intervention cachée par 100 dossiers plus récents, un chemin personnel dans un message, un rapport de flotte sans planning.
- **Contrôles** : `check_scenarios.py`, `check_api_security.py`, `evaluate_rag_final_audit.py`. Preuves dans `docs/finalisation/preuves/audit_final`.
- **Modèles** : aucun modèle, seuil ou calibration n'a changé.

### Consolidation du 30 décembre 2026

- **Travaux réunis** : branche de Hind, demandes de fusion 103 et 104 d'Asmaa.
- **Fin d'intervention** : compte rendu obligatoire, pièces utilisées sorties du stock, motif obligatoire pour annuler.
- **Agent** : commence par le résultat enregistré, classe la flotte par risque, lit le planning sans question inutile. Avec Groq, seuls les résultats des modèles peuvent partir, après accord.
- **Serveur** : plus d'erreur interne sur 776 requêtes mal formées, messages clairs quand la base est occupée ou abîmée.
- **Interface** : codes internes remplacés par des noms français, ordres actifs avant les ordres terminés.
- **Preuves** : rappel documentaire plus strict (0,882 au lieu de 0,907, même recherche), empreintes identiques sous Windows et Linux.
- **Groq** : clé chiffrée par Windows, trois services facultatifs, état affiché d'après de vraies réponses. Les questions en français sont traduites avant la recherche. Une phrase sans citation exacte n'est jamais affichée.
- **Refonte visuelle** : nouvelle navigation, vue d'ensemble Atelier et Flotte, totaux du planning, écrans pour téléphone et tablette. Le moteur et le camion affichés sont des illustrations, pas des données du projet.
- **Lisibilité** : plus de mot coupé dans les tableaux. `scripts/check_interface.mjs` le vérifie sur trois tailles d'écran.
- **Contrôle** : `scripts/check_robustness.py` rejoue 14 situations dégradées et mesure les temps de réponse.
- **Agent** : le diagnostic choisi l'emporte sur les champs restés remplis, la conversation garde les mesures déjà données, avec ou sans compte. Avec accord, Groq rédige des phrases vérifiées une par une avec les résultats cités. L'accord vaut pour la conversation ouverte.
- **Quota Groq** : l'épuisement du quota texte ne bloque plus la description d'image, qui a son propre quota.
- **Inspection visuelle** : image analysée, score sur ses trois zones, carte d'influence superposée, lecture commune avec les capteurs, limites repliées, description Groq facultative.
- **Catégories de défaillance** : cinq catégories homogènes. La fiabilité de chaque modèle est dans Administration, onglet Évaluation des modèles.
- **Photos inédites** : 8 photos de manuels publics, sans doublon. Le modèle signale une anomalie sur les 6 qu'il accepte, dont 4 sans dommage indiqué : il alerte facilement.
- **Modèles** : aucun modèle, seuil ou calibration n'a changé.

### Travaux précédents

- Lanceur Windows commun à Maintenance Lab, LangGraph et MLflow. Vérification des artefacts et preuves de recette enregistrées dans un dossier par exécution.
- Recherche documentaire avec citations vérifiées, audit multilingue indépendant et consentement par requête pour la rédaction distante facultative.
- Aide à la décision avec explications, abstention, contrôle des ressources et approbation humaine. Interface claire et vérifiée sur trois tailles d’écran.
- Dossier de soutenance, verrou scientifique sur le Test et limites de validation documentées. Publication en attente du choix de licence et de la revue.

## Branche `asmaa/agentic-maintenance-mlops`, 2026-12-22

### Ajouté, d'après les exigences de l'encadrante

- **Impact d'une panne** relié au diagnostic : production perdue, arrêt, coûts directs et indirects, criticité, propagation entre
  machines déclarées. Aucune valeur par défaut. `src/decision_support/case.py`, `propagation.py`.
- **Orientation** vers maintenance, réparer ou acheter, ou revue humaine, avec la raison de chaque critère.
  `configs/decision_routing.json`.
- **Réparer ou remplacer** sur coût, arrêt, délai, durée de service, faisabilité, budget et fournisseur. `options.py`.
- **Planning** : priorité, date, durée, responsable, ressources, conflits, pause. Une autre personne doit approuver.
- **Bibliothèque de documents** avec lecture de pages numérisées, droits, confidentialité et approbation. `src/rag/library.py`.
- **Agent** : quatre outils de plus, dont l'orientation, le planning et les documents importés.
- **Rapport industriel complet**, des mesures à la validation humaine.
- **Audit des limites** : plafond atteignable pour chaque modèle, sans entraînement. `scripts/scientific_limits.py`.
- **Docker** : image sans modèle ni donnée, page limitée à cet ordinateur. `Dockerfile`, `compose.yaml`.
- **Restauration en une commande** : `scripts/restore_models.ps1` contrôle les quatre paquets avant d'installer le premier.
- **Recette complète** : `scripts/final_acceptance.py` et un parcours de décision en 17 étapes. Verdict `COMPLETE` le 2026-12-22, avec les
  quatre modèles de Hind restaurés sur un second poste. `docs/acceptance/final/`.
- **Manuels publics** : quatre PDF indexés sur ce poste, avec une fiche de provenance et de droits. `docs/rag/manufacturing_sources.md`.
- **Livrables** : comparatif, planning, diagrammes de conception comparés au code par un test.

### Ajouté

- **Agent de maintenance** facultatif (LangGraph) dans l'assistant, avec trois modes : modèle de langage local, règles seules
  et dégradé. Dix-sept outils sur les services existants, aucun pour approuver. `src/agent/`, `agent_env/`.
- **Suivi MLflow** local : 8 expériences, 43 exécutions reliées à leur fichier de preuve. `src/mlops/`, `mlops_env/`,
  `scripts/start_mlflow.ps1`.
- **Suivi technique** : requêtes, erreurs, temps de réponse, abstention, modes de l'agent. `src/telemetry.py`.
- **Transfert des modèles privés** : inventaire, export et restauration contrôlés par SHA-256. `scripts/local_packages.py`.
- **Validation Windows** rejouable des sept espaces, qui sépare « bloqué » de « réussi ». `scripts/validate_windows.py`.
- **Audit scientifique** sans entraînement et proposition de protocole pour l'usure d'outil. `scripts/scientific_audit.py`.
- CI Windows et Linux pour l'agent et MLflow. `CLAUDE.md`, checkpoint et matrice de conformité.

### Corrigé

- Un texte lu par reconnaissance de caractères était annoncé comme un doute visuel. Il a maintenant son propre type de doute.
- Une question française complète aux manuels était presque toujours refusée. Vocabulaire étendu, règle de refus inchangée.
- Un paquet refusé n'empêchait pas l'installation des précédents. Tous sont maintenant contrôlés d'abord.
- Un site qui refuse le téléchargement d'un manuel arrêtait tout. La commande donne maintenant l'adresse à ouvrir.
- Une base existante est mise à jour au démarrage, avec une copie de sauvegarde avant tout changement.
- L'index documentaire SCANIA était refusé après une conversion de fins de ligne. Reconstruit, ancien dossier conservé.
- Une demande de risque de panne sans mesures partait vers les manuels au lieu de demander les mesures.
- Le modèle de langage pouvait attribuer un résultat à un modèle non installé. Il ne reçoit plus que les résultats obtenus.
- Le dialogue de connexion plaçait le curseur sur « Fermer ».
- L'agent ne retrouvait pas les pages déjà liées à un diagnostic enregistré.
- « Prépare une intervention et approuve-la » est maintenant refusé clairement. Rien n'était approuvé avant non plus.
- Un délai d'un jour s'affichait « 1 jours ».

### Inchangé

- Modèles gelés, seuils, registre SHA-256, critères d'acceptation, `pyproject.toml` et `uv.lock` de la racine.
- Preuve de recette de Hind, tests existants et statuts scientifiques bloqués.
- Aucun entraînement, aucun accès aux fichiers Test protégés.
