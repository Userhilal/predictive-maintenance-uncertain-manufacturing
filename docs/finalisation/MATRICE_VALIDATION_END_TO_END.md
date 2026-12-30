# Matrice de validation de bout en bout

> Mesures de l'audit du 30 décembre. La version finale a sa propre matrice : [FINAL_TEST_MATRIX.json](FINAL_TEST_MATRIX.json) et [rapport](FINAL_END_TO_END_REPORT.md).

Exécutée le 30 décembre 2026 avec les vrais modèles, sur des bases jetables. Les documents importés, l'équipement et le stock sont des valeurs
d'essai. **« Réussi » décrit le logiciel.**

| Parcours | Interface | API | Base | Rapport | Résultat |
|---|---|---|---|---|---|
| A. Diagnostic industriel complet | UI-04 à UI-14, UI-25 | Oui | Scores, stock, journal | Score, seuil, motif, date, décision, compte rendu | Réussi |
| B. Flotte | UI-18, UI-24 | Oui | Score | Score et limite | Réussi |
| C. Documents | UI-15, UI-19 | Oui | — | — | Réussi, 17 contrôles |
| D. Conversation | UI-16, UI-24 | Oui | Mesures en quatre messages | — | Réussi |
| E. Cas incertains | UI-02, UI-03 | Oui | — | — | Réussi |
| F. Opérations | UI-08, UI-12, UI-13, UI-25 | Oui | Stock | — | Réussi |
| G. Pannes | UI-21, UI-22 | Oui | Relue après arrêt brutal | — | Réussi, voir ci-dessous |
| H. Rôles et sécurité | UI-07, UI-10, UI-17 | 41 attaques | Intégrité | Noms masqués | Réussi |
| Inspection visuelle | UI-06 | 8 photos jamais vues | — | — | Réussi |

| Campagne | Réussis | Échecs | Preuve |
|---|---:|---:|---|
| Scénarios A à H | 50 | 0 | [scenarios.json](preuves/audit_final/scenarios.json) |
| Interface | 28 | 0 | [interface.json](preuves/audit_final/interface.json) |
| Attaques | 41 | 0 | [securite_apres.json](preuves/audit_final/securite_apres.json) |
| Situations dégradées | 14 | 0 | [robustesse_apres.json](preuves/audit_final/robustesse_apres.json) |
| Science | 38 | 0 | [science.json](preuves/audit_final/science.json) |
| Tests automatiques | 1 159 | 0 | [tests.json](preuves/audit_final/tests.json), 1 sauté |

Le test sauté demande une attestation gardée par la propriétaire du modèle historique.

## Réel ou simulé

| Situation | Vérifiée avec |
|---|---|
| Modèles, manuels, base, navigateur | Le vrai composant |
| Réponses de Groq | Le vrai service, 10 demandes |
| Panne de Groq, quota épuisé | Un service simulé |
| Groq absent, base occupée, sauvegarde abîmée, arrêt brutal | La vraie application |
| Modèle ou index absent | Les tests automatiques |
| Docker | Pas dans cet audit. Dernière preuve : 23 décembre |

## Performance

Intel i7-1255U, 16 Go, Windows 11, autres programmes ouverts. Médianes.

| Opération | Avant | Après |
|---|---:|---:|
| Diagnostic complet | 908 ms | 51 ms |
| Simulation avec courbe | 2 519 ms | 80 ms |
| Huit personnes en même temps | 1,0 diagnostic par seconde | 10,4 par seconde |
| Question à l'agent | 64 ms | 42 ms |
| Recherche dans les manuels | 21 ms | 23 ms |
| Analyse d'un véhicule | 29 ms | 33 ms |
| Mémoire | 588 Mo | 590 Mo |

Démarrage : 17,6 s puis 7,5 s, mais ce temps dépend surtout du cache du disque. Aucune mesure sur plusieurs jours.
