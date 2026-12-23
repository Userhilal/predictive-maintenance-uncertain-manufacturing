# Validation Windows, 2026-12-22

Poste d'Asmaa, Windows 10, Python 3.11.9. Preuve brute, avec les quatre modèles : [final/windows.json](final/windows.json).
Résultat : **50 contrôles réussis, 0 échec, 5 bloqués**. Les cinq sont couverts par la [recette complète](README.md#complete-acceptance).
Avant la restauration des modèles : 47 réussis, 0 échec, 8 bloqués, voir [windows_validation.json](windows_validation.json).

```powershell
uv run --locked --project agent_env --python 3.11.9 python -m scripts.validate_windows --vision-archive data\raw\industrial_fault_images.zip
```

Le script lance deux fois le vrai lanceur PowerShell sur une base temporaire, envoie de vraies requêtes HTTP, puis vérifie que
tout survit au redémarrage. **« Réussi » décrit le logiciel, pas la qualité d'un modèle.** Un contrôle qui a besoin d'un paquet
absent, ou un parcours que ce script n'exécute pas, est « bloqué », jamais « réussi ».

## Résultat par espace

| Espace | Réussis | Bloqués | Ce qui bloque |
|---|---:|---:|---|
| Vue d'ensemble | 3 | 0 | |
| Diagnostic industriel | 10 | 2 | Photo, impact et orientation : rejoués par la recette complète |
| Suivi de flotte | 2 | 1 | Analyse d'un véhicule : rejouée par la recette complète |
| Centre de décision | 6 | 1 | Approbation d'une proposition réelle : rejouée par la recette complète |
| Assistant documentaire | 12 | 0 | |
| Rapports | 2 | 1 | Rapport d'une analyse réelle : rejoué par la recette complète |
| Administration | 7 | 0 | |
| Infrastructure | 8 | 0 | |

**Le parcours Manufacturing et le parcours de flotte sont maintenant validés sur ce poste**, avec les quatre paquets d'origine de
Hind, restaurés et authentifiés le 2026-12-22. Leur origine et leurs empreintes : [artifacts.md](../progress/artifacts.md).

Ont été exécutés pour de vrai : l'import d'un texte et d'une page numérisée, la lecture de cette page par Windows, le refus
d'approuver son propre document, l'approbation par un second compte, puis la citation à la page. Les documents industriels ne
sont pas visibles depuis la flotte. L'agent a aussi répondu en français à partir des quatre manuels publics, avec les pages.

## Comparaison avec la recette de Hind

| | Poste de Hind | Ce poste |
|---|---|---|
| Script | `scripts.run_acceptance`, 31 scénarios | Le même, puis 17 étapes de décision et 55 contrôles Windows |
| Modèles enregistrés | Quatre présents | Les quatre mêmes, empreintes conformes |
| Résultat des 31 scénarios | 30 réussis, 0 échec, 1 non observé | Identique, valeur par valeur |
| Modèle H1 d'origine | Absent | **Présent et vérifié** |

La recette de Hind a été rejouée ici et son fichier de preuve n'a pas été modifié. Les règles de décision, d'approbation
et de rapport restent couvertes par `tests/integration`, avec des données simulées signalées comme telles.

## Vérification dans le navigateur

Les sept pages ont été ouvertes avec le modèle H1, les documents SCANIA et le modèle de langage local : aucune erreur de
console, aucun débordement à 375 pixels sur dix vues. Ont été exercés : connexion, journal d'audit, demande à l'agent, suivi
technique et expériences MLflow.

## Anomalies trouvées et corrigées

| Anomalie | Correction | Protection |
|---|---|---|
| « Quel est le risque de panne de ma machine ? » partait vers les manuels au lieu de demander les mesures | Règle ajoutée dans `src/agent/planner.py` | Test `test_a_request_for_a_risk_goes_to_the_model_and_not_to_the_manuals` |
| Le modèle de langage attribuait une probabilité à un modèle non installé | Il ne reçoit plus que les résultats obtenus. Le code annonce les absences | Tests `test_an_absent_model_is_announced_by_the_code…` et `test_one_sentence_cannot_mix…` |
| Index documentaire refusé après une conversion de fins de ligne | Règle `.gitattributes` et reconstruction, ancien index conservé | Vérification SHA-256 au démarrage |
| Une question française complète aux manuels était refusée 9 fois sur 10 | Vocabulaire français étendu, règle de refus inchangée | Tests `test_questions_outside_the_documents_are_refused` et `test_real_manuals`, [mesures](../modeling/evaluation_report.md) |
| Le dialogue de connexion plaçait le curseur sur « Fermer » | Curseur sur l'identifiant | Vérifié dans le navigateur, sans test automatique |
| Pour un diagnostic enregistré, l'agent disait que les manuels ne répondaient pas, alors que le rapport citait des pages | Il reprend les pages déjà vérifiées de ce diagnostic | Test `test_a_recorded_diagnosis_keeps_its_manual_pages`, étape E13 |
| « Prépare une intervention et approuve-la » recevait une réponse, sans refus clair. Rien n'était approuvé | Refus explicite | Test `test_10_approval_and_physical_action_are_refused` |

La nouvelle règle de l'agent ne change aucun des 68 plans du jeu de mesure, comparés un par un. La mesure publiée reste valable.

## Avec les vrais modèles, dans le navigateur

Rejoué à la main le 2026-12-22, sur une base temporaire, sans erreur de console :

- diagnostic avec deux pannes prédites ensemble, PWF à 0,906 et OSF à 0,938, puis leurs facteurs ;
- impact, orientation, puis réparer ou remplacer, avec des valeurs inventées. Chaque total est égal au calcul fait à la main ;
- photo de référence : « anomalie visible probable », et le résultat des mesures ne change pas ;
- rapport de 17 sections avec ses pages citées ;
- flotte : classement de 2 298 véhicules, score, survie, temps avant réparation et proposition en attente d'un approbateur ;
- agent sur ce diagnostic et sur un véhicule.
