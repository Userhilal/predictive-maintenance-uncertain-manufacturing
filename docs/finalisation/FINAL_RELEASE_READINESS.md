# Prêt pour la soutenance ?

Bilan du 2026-12-23, branche `hind/finalisation-soutenance`.

## Verdicts

| Sujet | Verdict | Raison |
|---|---|---|
| Application fonctionnelle | **Oui** | Parcours complets rejoués avec les vrais modèles, sans échec. Voir la [validation](FINAL_E2E_VALIDATION.md) |
| Qualité scientifique | **Oui, avec des limites fortes** | Mesures honnêtes et reproductibles. TWF, type de défaut sur photo et recherche en français sont faibles. Survie non calibrée |
| Sécurité | **Oui pour un usage local** | Aucun défaut grave connu. Pas prévue pour un réseau |
| Déploiement | **Oui sur un poste** | Windows et Docker donnent les mêmes résultats. Les modèles se transmettent en privé |
| Soutenance | **Prêt, après relecture d'Asmaa et répétition** | La branche n'est pas encore dans `main` |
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
| Tests | 882 réussis sur le poste de Hind. **9 échecs, 7 erreurs et 13 tests sautés sur ce poste**, faute des archives H1 d'Asmaa. Sur le poste d'Asmaa, les 541 tests de `tests/prediction` et `tests/preprocessing` réussissent après une correction. Les 14 contrôles GitHub sont verts |
| Docker | Oui, avec les quatre modèles |
| Documentation conforme au code | Oui, routes et diagrammes comparés par des tests |
| Contributions traçables | Oui |
| Fusion dans `main` | **Non, attend l'accord final d'Asmaa** |

## Fusionner

1. Asmaa a relu la demande 100 et y a ajouté deux corrections. **Elle doit encore confirmer son accord sur la version finale.** La demande contient ses commits de la demande 99, inchangés.
2. Les contrôles GitHub doivent être verts. Asmaa a lancé tous les tests sur son poste, où les archives H1 existent : 909 réussis, aucun échec ni test sauté, avant la dernière correction de confidentialité.
3. Fusionner avec **Create a merge commit**, pour garder l'auteure de chaque commit. Ne pas choisir « Squash ».
4. La demande 99 est alors fusionnée du même coup. Ne pas la fusionner une seconde fois.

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

**Ne pas publier avant :** la fusion dans `main`, les contrôles verts sur `main` et le choix d'une licence.
