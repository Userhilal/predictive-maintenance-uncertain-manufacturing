# Suivi des tâches

Ce fichier permet de reprendre le travail. Mise à jour : 2026-12-23, après la fusion de la demande 100 dans `main`.

## Reprendre

```powershell
git switch main
```

```powershell
git pull
```

```powershell
uv run --locked --python 3.11.9 python -m scripts.local_packages inventory
```

Les commandes de test sont dans [tests/README.md](../../tests/README.md).

## Avancement

| Phase | État | Résultat |
|---|---|---|
| 0. Audit | Fait | [FINAL_AUDIT.md](FINAL_AUDIT.md) |
| 1. Défauts prioritaires | Fait | Documents confidentiels, décisions et planning corrigés, avec tests |
| 2. Pages et parcours | Fait | 23 vues sur 3 tailles d'écran, 26 contrôles dans un vrai navigateur |
| 3. Modèles | Fait, sans entraînement | [FINAL_MODEL_EVALUATION.md](FINAL_MODEL_EVALUATION.md) |
| 4. Explications et simulation | Fait | Contributions exactes, importance, « et si » |
| 5. Recherche documentaire | Partiel | Anglais fiable. Français : 2 sur 10 sur des questions nouvelles |
| 6. Agent | Fait | Stocks ajoutés, injection refusée. Aucun modèle de langage sur ce poste |
| 7. Parcours métier | Fait | Stocks, pénuries, conflits, approbation par une autre personne |
| 8. MLOps et Docker | Fait | Dérive, sauvegarde, conteneur identique à Windows |
| 9. Interface et rapport | Fait | Contrastes, noms des commandes, téléphone, impression |
| 10. Sécurité | Fait | [FINAL_SECURITY_AUDIT.md](FINAL_SECURITY_AUDIT.md) |
| 11. Validation réelle | Fait | [FINAL_E2E_VALIDATION.md](FINAL_E2E_VALIDATION.md). M5 non observé |
| 12. Documentation | Fait | Ce dossier et le [guide utilisateur](../guide_utilisateur.md) |
| 13. Contributions | Fait | [HIND_HILAL_CONTRIBUTIONS.md](HIND_HILAL_CONTRIBUTIONS.md) |
| 14. Quotas gratuits | Fait | Aucun appel payant, aucun modèle génératif local |
| 15. Publication | Fusionné dans `main`. Version `v1.0.0` non publiée, faute de licence | [FINAL_RELEASE_READINESS.md](FINAL_RELEASE_READINESS.md) |

## Reste à faire, par une personne

| # | Action | Qui |
|---|---|---|
| 1 | Relire la dernière correction de confidentialité, `ff9577a`, et confirmer son accord | Asmaa |
| 2 | Répéter la démonstration sur l'ordinateur de la soutenance | Asmaa et Hind |
| 3 | Valider les seuils d'orientation | Encadrante |
| 4 | Décider de la recherche multilingue | Asmaa et Hind |
| 5 | Choisir une licence, puis publier `v1.0.0` | Asmaa et Hind |

## À ne pas refaire

- Ne pas régler le vocabulaire français sur les cinq jeux de questions : ils ont tous été lus.
- Ne pas réentraîner TWF : la limite est dans les données.
- Ne pas ouvrir les fichiers Test protégés.
