# Prêt pour la soutenance ?

Bilan du 2026-12-23. La version finale est dans `main` depuis la demande de fusion 100.

## Verdicts

| Sujet | Verdict | Raison |
|---|---|---|
| Application fonctionnelle | **Oui** | Parcours complets rejoués avec les vrais modèles, sans échec. Voir la [validation](FINAL_E2E_VALIDATION.md) |
| Qualité scientifique | **Oui, avec des limites fortes** | Mesures honnêtes et reproductibles. TWF, type de défaut sur photo et recherche en français sont faibles. Survie non calibrée |
| Sécurité | **Oui pour un usage local** | Aucun défaut grave connu. Pas prévue pour un réseau |
| Déploiement | **Oui sur un poste** | Windows et Docker donnent les mêmes résultats. Les modèles se transmettent en privé |
| Soutenance | **Prêt, après une répétition** | La démonstration n'a pas encore été répétée sur l'ordinateur de la soutenance |
| Production industrielle | **Non** | Ni données réelles de l'usine, ni étiquettes d'experts, ni validation sur site |

## Critères d'acceptation

| Critère | État |
|---|---|
| Aucun défaut critique connu | Oui |
| Parcours principaux | Oui. M5 non observé |
| Défauts de sécurité critiques corrigés | Oui, avec un test chacun |
| Modèles authentiques chargés | Oui, 4 sur 4 par empreinte |
| Prédictions reproductibles | Oui, identiques sous Windows et Docker |
| Limites visibles | Oui, dans l'application et dans [FINAL_LIMITATIONS.md](FINAL_LIMITATIONS.md) |
| Citations vérifiées | Oui, contrôle au démarrage |
| Décisions protégées | Oui, sur le serveur |
| Tests | 882 réussis sur le poste de Hind. **9 échecs, 7 erreurs et 13 tests sautés sur ce poste**, faute des archives H1 d'Asmaa. Sur le poste d'Asmaa, les 541 tests de `tests/prediction` et `tests/preprocessing` réussissent après une correction. Les contrôles GitHub sont verts |
| Docker | Oui, avec les quatre modèles |
| Documentation conforme au code | Oui, routes et diagrammes comparés par des tests |
| Contributions traçables | Oui |
| Fusion dans `main` | Oui, le 2026-12-23, commit `016da22` |

## Fusion

- La demande 100 a été fusionnée avec un commit de fusion : l'auteure de chaque commit est conservée. La demande 99 a été fusionnée en même temps.
- Le contenu de `main` est identique au commit `0dfbec2`, dont les 13 contrôles GitHub étaient verts. Ces contrôles tournent sur les demandes de fusion, pas sur `main`.
- Asmaa a relu la demande 100 et y a ajouté deux corrections. La dernière correction de confidentialité, `ff9577a`, est venue après sa relecture : **GitHub n'enregistre pas d'approbation de sa part, son accord reste à confirmer.**
- Asmaa a lancé tous les tests sur son poste, où les archives H1 existent : 909 réussis, aucun échec ni test sauté, avant la dernière correction de confidentialité.

## Notes de version `v1.0.0`, préparées et non publiées

> **Maintenance Lab 1.0.0, prototype académique**
>
> - Diagnostic de quatre types de panne sur données simulées, avec explication exacte et simulation
> - Photo facultative, toujours séparée des mesures
> - Relecture d'une flotte de véhicules réels : score de classement et survie non calibrée
> - Impact, orientation, stocks, planning et approbation par une autre personne
> - Recherche dans quatre manuels publics avec page citée, agent sans pouvoir de décision
> - Suivi de la dérive, journal chaîné, sauvegarde vérifiée, Windows et Docker
>
> **Non validé pour un usage industriel.** Les modèles et les données ne sont pas publiés.

**Ne pas publier avant** le choix d'une licence.
