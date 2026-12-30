# Validation de bout en bout

> Document du 23 décembre, gardé comme historique. **La validation actuelle est dans [MATRICE_VALIDATION_END_TO_END.md](MATRICE_VALIDATION_END_TO_END.md).** Les 16 tests en échec ci-dessous passent depuis l'arrivée des archives H1.

Exécutée le 2026-12-23 avec les vrais modèles, sur des bases jetables. **« Réussi » décrit le logiciel, pas la justesse d'un modèle.**

| Contrôle | Réussis | Échecs | Non observés | Preuve |
|---|---:|---:|---:|---|
| Interface, dans un vrai navigateur | 26 | 0 | 0 | [interface_check.json](preuves/interface_check.json) |
| Scénarios M1 à M16 et S1 à S15 | 30 | 0 | 1 | [scenarios.json](preuves/scenarios.json) |
| Parcours de décision E1 à E17 | 17 | 0 | 0 | [decision.json](preuves/decision.json) |
| Tests automatiques | 882 | 9 échecs et 7 erreurs | 13 sautés | [FINAL_TEST_RESULTS.json](FINAL_TEST_RESULTS.json) |

Le contrôle de l'interface a tourné sur le commit `ff9577a`, en 90 secondes. Il commence par ajouter quatre défauts exprès : il les trouve tous.

**Les 16 tests en échec ou en erreur sur le poste de Hind** lisent les archives H1 d'origine, présentes sur le poste d'Asmaa seulement. Lancés le même jour sur le poste d'Asmaa, ils échouaient aussi, pour une autre raison : le code gelé de H1 relève l'empreinte de chaque fichier `configs/ai4i_*.json`, et cette branche en avait ajouté un. Ce fichier s'appelle maintenant `configs/manufacturing_training_reference.json`, et un test empêche que cela se reproduise. Les 541 tests de `tests/prediction` et `tests/preprocessing` réussissent sur le poste d'Asmaa, sans changer un modèle ni une empreinte.

## Les 15 parcours demandés

| # | Parcours | Avant | Attendu | Observé | Durée | Résultat | Autre preuve |
|---|---|---|---|---|---:|---|---|
| 1 | Diagnostic d'un relevé réel | Modèle AI4I installé, partition Validation | Panne prédite, contributions affichées | Surcharge mécanique, sans autre panne (OSF) : Une défaillance prédite Pour cet exemple, le banc d'essai… | 1,1 s | Réussi, UI-04 | M1 à M3 |
| 2 | Véhicule SCANIA autorisé | Données de relecture installées | Score, survie, unités anonymisées, limites | Risque au pas 223,6 Revue suggérée Score de risque 0,8581, seuil 0,114 Ce qu'il mesure Il classe les… | 0,6 s | Réussi, UI-18 | S1 à S6 |
| 3 | Photo réelle | Diagnostic de UI-04, photo de l'archive locale | Observation séparée, résultat des mesures inchangé | Anomalie visible Observation visuelle Anomalie visible probable. Son type ne peut pas être déterminé. Score… | 11,1 s | Réussi, UI-06 | M6, M12, M13 |
| 4 | Mesures et photo, résultats séparés | Diagnostic de UI-04, photo de l'archive locale | Observation séparée, résultat des mesures inchangé | Anomalie visible Observation visuelle Anomalie visible probable. Son type ne peut pas être déterminé. Score… | 11,1 s | Réussi, UI-06 | M7. M5 non observé |
| 5 | Recherche avec citation vérifiée | Index des manuels installé | Page citée avec lien, puis mot inconnu nommé sans réponse inventée | https://www1.eere.energy.gov/femp/pdfs/OM_9.pdf#page=113 ; euves insuffisantes Aucune recommandation vérifiée… | 0,6 s | Réussi, UI-15 | M10, M14 |
| 6 | Recommandation documentée | Diagnostic de UI-04, opérateur connecté | Impact calculé, proposition en attente | Orientation de la décision Aide à la décision de maintenance Impact modéré Impact modéré sur les 3 critères… | 1,2 s | Réussi, UI-09 | E11 |
| 7 | Proposition | Diagnostic de UI-04, opérateur connecté | Impact calculé, proposition en attente | Orientation de la décision Aide à la décision de maintenance Impact modéré Impact modéré sur les 3 critères… | 1,2 s | Réussi, UI-09 | E8 |
| 8 | Approbation et refus | Approbateur connecté | Motif exigé, puis ordre de travail ouvert | Proposition nº 1 approuvée. L'ordre de travail nº 1 est… | 1,1 s | Réussi, UI-11 | S8, S15 |
| 9 | Ordre de travail | Ordre de UI-11 | En cours, en pause, repris | Inspecter : Tour de test Approuvée Référence Proposition nº 1, diagnostic nº 3 Proposée par operator.test, le… | 1,0 s | Réussi, UI-13 | S9 |
| 10 | Planning, conflit et stock | Ordre de UI-11 actif, stock déclaré de 1 | Conflit et stock insuffisant signalés, refus enregistré avec motif | Intervention Début Fin Priorité Ressources État Inspecter : Tour de test 25 déc. 2026, 12:58 25 déc. 2026,… | 3,8 s | Réussi, UI-12 | E9 |
| 11 | Rapport | Ordre de UI-11 | Page imprimable complète, données téléchargeables | 13906 caractères, 7 clés de… | 1,1 s | Réussi, UI-14 | E10 |
| 12 | Suivi et dérive | Diagnostics enregistrés | Chiffres réels ou absence expliquée, chaîne du journal intacte | Diagnostics enregistrés 4 Relevés différents 4 Relevés complets 3 sur 4 Hors du domaine du modèle 1 sur 4,… | 0,8 s | Réussi, UI-20 | M16 |
| 13 | Relecture après redémarrage | Serveur arrêté puis relancé sur la même base | Décisions, ordre, ressources, document et rapport présents | Enregistrement Objet Résultat Date Personne Rapport Proposition d'intervention nº 3 Véhicule (numéro retiré),… | 1,6 s | Réussi, UI-22 | S11 |
| 14 | Personne sans droit | Proposition de UI-09, son auteur connecté | Aucun bouton de décision | Inspecter : Tour de test En attente Référence Proposition nº 1, diagnostic nº 3 Proposée par operator.test,… | 0,2 s | Réussi, UI-10 | S8, E8 |
| 15 | Modèle de langage absent | Agent installé, aucun modèle de langage | Outil réellement appelé, stock déclaré, limites | Quelles pièces de rechange sont en stock ? Réponse complète Règles seules Incertitude : modérée Foret de… | 0,5 s | Réussi, UI-16 | E12 |

Les entrées de chaque étape sont dans le fichier de preuve.

## Limites de cette validation

- **M5 n'a pas été observé.** Aucune photo de fissure n'est reconnue avec assez de confiance pour montrer un accord entre photo et mesures. Aucun exemple n'a été fabriqué.
- Les coûts, la machine et les motifs saisis sont des valeurs de test.
- Les tests sautés demandent l'ancien paquet H1 et ses preuves locales, absents de ce poste.
- Le parcours 15 montre l'absence de modèle de langage. Une panne de Groq pendant une réponse est testée avec un service simulé seulement.

## Temps de réponse

Mesurés dans le même ordinateur, avec d'autres programmes ouverts. Chargement des quatre modèles : 3,8 s.

| Demande | Essais | Erreurs | Médiane | 95 % sous |
|---|---:|---:|---:|---:|
| Page d'accueil | 20 | 0 | 2,5 ms | 2,8 ms |
| État de la plateforme | 20 | 0 | 27,5 ms | 31,7 ms |
| Diagnostic d'un relevé | 18 | 0 | 156,3 ms | 197,0 ms |
| Simulation avec courbe | 6 | 0 | 475,7 ms | 671,7 ms |
| Question aux manuels | 15 | 0 | 17,3 ms | 30,2 ms |
| Historique d'un véhicule | 10 | 0 | 8,2 ms | 22,4 ms |
| Suivi et dérive | 10 | 0 | 6,6 ms | 23,3 ms |
| Quatre diagnostics en même temps | 24 | 0 | 1038,1 ms | 1354,0 ms |

Peu d'essais : ce sont des ordres de grandeur, pas un test de charge.
