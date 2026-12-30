# Audit final intégral

> Étape précédente. État de la version finale : [FINAL_RELEASE_AUDIT.md](FINAL_RELEASE_AUDIT.md).

Audit du 30 décembre 2026, sur la branche `hind/refonte-interface`, commit `5646dba`, et sur les corrections qui le suivent. Hind a ensuite demandé leur envoi dans la demande de fusion 105. Chaque
constat vient d'une exécution. Les preuves sont dans [preuves/audit_final](preuves/audit_final/). **« Validé » décrit le logiciel sur ce
poste, jamais une qualification industrielle.**

## État initial constaté

| Élément | Constat à 17 h 24 UTC |
|---|---|
| Git | Branche identique à GitHub. Deux fichiers modifiés localement : titre de la première page masqué à la demande de Hind. `main` à `67b363b` |
| Demandes de fusion | [103](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/103), [104](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/104), [105](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/105) et [106](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/106) ouvertes, sans conflit, sans relecture |
| CI | Réussie sur le dernier commit envoyé. Les corrections de cet audit passent la CI dans la demande 105 |
| Tests avant changement | 1 096 réussis, 0 échec, 1 sauté |
| Modèles | 4 sur 4 présents, SHA-256 conformes au registre |
| Archives historiques H1 | Présentes. Les 16 tests qui échouaient le 23 décembre passent |
| Fichiers absents | Encodeur et index multilingues, expérimentaux : [liste](../progress/artefacts_manquants_hind.md) |
| Docker | Installé, moteur arrêté. Rien n'a été démarré ni modifié |

## Résultat global

Les preuves citées sans dossier sont dans `preuves/audit_final/`.

| Fonctionnalité | Composant | Statut initial | Vérification effectuée | Anomalie détectée | Gravité | Correction appliquée | Résultat final | Preuve | Limite éventuelle |
|---|---|---|---|---|---|---|---|---|---|
| Parcours en cinq étapes | `src/dossier.py`, `journey.js` | Pages séparées | Recette A à H, navigateur | Aucune étape visible, contexte perdu d'une page à l'autre | P1 | Dossier ouvert suivi sur toutes les pages, prochaine action calculée par le serveur | CORRIGÉ ET VALIDÉ | `scenarios.json` | — |
| Centre de contrôle | `app.js`, `/api/overview` | Compteurs seuls | Comparaison avec la base, 5 000 dossiers | Rien n'indiquait quoi traiter | P2 | File « À traiter », interventions, flotte, question à l'agent | CORRIGÉ ET VALIDÉ | `volume_5000_dossiers.txt` | 0,39 s avec 5 000 dossiers |
| Diagnostic industriel | `src/manufacturing` | Fonctionnel | 38 contrôles recalculés à part | Lent : 1 diagnostic par seconde à huit | P2 | Lecture directe des arbres, scores identiques au bit près | CORRIGÉ ET VALIDÉ | `science.json`, `robustesse_apres.json` | TWF faible, RNF sans modèle |
| Mesures manquantes ou hors domaine | `predict.py` | Fonctionnel | Valeurs absentes, 4 relevés hors domaine | Aucune | — | — | VALIDÉ | `science.json` | — |
| Explications | `predict.py`, agent | Fonctionnel | Shapley recalculé par permutations | L'agent citait un seul facteur quand deux pesaient autant | P2 | Tous les facteurs principaux nommés, résultat d'abord | CORRIGÉ ET VALIDÉ | `science.json` | Décrit le modèle, pas la cause |
| Inspection visuelle | `src/prediction/vision` | Fonctionnel | 8 photos jamais vues, carte contrôlée en masquant des cases | Aucune | — | — | PARTIELLEMENT VALIDÉ | `scenarios.json` | Type juste à 44 %, étiquettes et droits non vérifiés |
| Surveillance de flotte | `src/fleet.py`, `fleet.js` | Fonctionnel | Scores et survie recalculés | Analyse enregistrée impossible à rouvrir | P2 | Analyses relues telles qu'enregistrées, rang affiché | CORRIGÉ ET VALIDÉ | `science.json` | Score, pas une probabilité |
| Survie et temps restant | `src/prediction` | Fonctionnel | Cox et Weibull recalculés | Barre du dossier : « facteurs du score » pour une explication de survie | P2 | Libellé corrigé | PARTIELLEMENT VALIDÉ | `science.json` | Calibration refusée, 0 sur 4 |
| Agent | `src/agent` | 14 défauts de conversation | 42 cas de test, 50 scénarios, questions réelles | Répétait le diagnostic, ignorait le dossier ouvert | P1 | 4 outils de lecture, contexte, définitions | CORRIGÉ ET VALIDÉ | `agent_routage.json` | 23 bons choix sur 28 sur le jeu indépendant |
| Groq | `src/rag/groq.py` | Fonctionnel | 10 demandes réelles | Une réponse en mode dégradé, une phrase affirmait une panne sans modèle | P1 | Faits plus clairs, règle de rejet ajoutée | CORRIGÉ ET VALIDÉ | `groq_essais_reels.json`, `groq_apres_correction.json` | Quota gratuit, préversion pour l'image |
| Recherche dans les manuels | `src/rag/french.py` | Français très faible | Deux jeux annotés, 74 questions | 3 bonnes réponses sur 18 | P1 | Verbes, mots proches, vocabulaire général | PARTIELLEMENT VALIDÉ | `recherche_controle_apres.json` | 13 sur 18, 10 sur 14 en français |
| Documents importés | `src/rag/library.py` | Fonctionnel | Abîmés, contradictoires, piégés, retirés | Chemin personnel dans un message d'erreur | P1 | Message court en français | CORRIGÉ ET VALIDÉ | `scenarios.json` | Recherche par mots |
| Décisions et validation | `src/store.py` | Fonctionnel | Attaques par l'API, huit demandes simultanées | Deux erreurs 500, intervention ouverte cachée après 100 dossiers | P1 | Types contrôlés, travaux ouverts toujours listés | CORRIGÉ ET VALIDÉ | `securite_apres.json` | — |
| Planning, ressources, stocks | `src/store.py` | Fonctionnel | Conflits, pénurie, clôture simultanée | Agent en erreur si deux interventions commencent à la même heure | P2 | Tri corrigé | CORRIGÉ ET VALIDÉ | `scenarios.json` | Une unité par pièce |
| Coûts | `src/decision_support` | Fonctionnel | Calculs relus, valeurs réservées | Coût absent au moment de décider | P2 | Coût et incertitudes sur la carte de décision | CORRIGÉ ET VALIDÉ | `test_dossier.py` | Valeurs saisies par l'utilisateur |
| Rapports | `src/reports.py` | Fonctionnel | Comparés à l'API et à la base | Rapport de flotte sans planning ni responsable | P2 | Priorité, date, durée, ressources, responsable | CORRIGÉ ET VALIDÉ | `scenarios.json` | — |
| Base de données | `src/store.py` | Fonctionnel | Clés étrangères, orphelins, concurrence, coupure | Aucune | — | — | VALIDÉ | `securite_apres.json` | SQLite, un seul poste |
| Sauvegarde et restauration | `src/backup.py` | Fonctionnel | Copie en cours d'usage, fichier abîmé | Aucune | — | — | VALIDÉ | `robustesse_apres.json` | — |
| MLflow | `src/mlops` | Fonctionnel | 10 tests | Aucune | — | — | VALIDÉ | `tests.json` | Suivi seulement, le registre Git décide |
| Docker | `Dockerfile` | Validé le 23 décembre | Liste des fichiers copiés relue | Non rejoué | — | — | BLOQUÉ PAR UNE DÉPENDANCE EXTERNE | [docker.json](preuves/docker.json) | Moteur Docker arrêté |
| Recherche multilingue | `rag_env` | Expérimental | Fichiers cherchés | Encodeur absent | — | — | BLOQUÉ PAR UNE DÉPENDANCE EXTERNE | [liste](../progress/artefacts_manquants_hind.md) | Jamais servie par défaut |
| Test officiel SCANIA, AI4I G2 | — | Verrouillés | Aucun fichier ouvert | — | — | — | NON VALIDÉ | [Limites](LIMITES_RESIDUELLES.md) | Protocole |

## Verdicts

| Sujet | Verdict | Raison |
|---|---|---|
| Qualité scientifique | Solide dans son périmètre | Tous les chiffres servis ont été recalculés. Les données machines sont simulées, la survie n'est pas calibrée, TWF est faible. Ces limites sont affichées |
| Qualité logicielle | Bonne | Tests en réussite, règles au même endroit pour les pages, l'agent et les rapports. La CI de la demande 105 rejoue les contrôles publics |
| Robustesse | Bonne sur un poste | Arrêt brutal, base occupée, sauvegarde abîmée et huit demandes simultanées sont supportés |
| Sécurité | Adaptée à un poste local | 41 attaques sur 41 sans effet. HTTP simple, aucun test par un tiers |
| Logique métier | Cohérente | De la mesure au compte rendu, avec une validation par une autre personne |
| Intelligence de l'agent | Utile et prudente | Il suit le dossier, dit ce qu'il ignore et ne décide pas. Il choisit encore mal son outil dans 5 cas sur 28 |
| Expérience utilisateur | Claire | Prochaine action toujours visible, 23 vues sans débordement sur trois tailles. Aucun essai avec un vrai technicien |
| Reproductibilité | Bonne sous Windows | Versions et empreintes gelées. Docker à rejouer |
| Préparation à la soutenance | Prête, sous réserves | Restent la relecture par Asmaa et les points de la [checklist](CHECKLIST_FINALE_SOUTENANCE.md) |

## Les autres documents

[Logique métier](AUDIT_LOGIQUE_METIER.md) · [Science](AUDIT_SCIENTIFIQUE_FINAL.md) · [Agent, recherche et Groq](AUDIT_AGENT_RAG_GROQ.md) ·
[Sécurité](AUDIT_SECURITE.md) · [Interface](AUDIT_FRONTEND_UX.md) · [Matrice de validation](MATRICE_VALIDATION_END_TO_END.md) ·
[Avant et après](CORRECTIONS_AVANT_APRES.md) · [Limites](LIMITES_RESIDUELLES.md) · [Checklist](CHECKLIST_FINALE_SOUTENANCE.md)
