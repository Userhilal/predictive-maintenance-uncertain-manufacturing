# Planning du projet

## Ce qui a été réalisé

Les dates viennent de l'historique Git, des demandes de fusion et des rapports datés du dépôt. Aucune date n'est estimée. Une barre couvre
les jours où des contributions existent, pas des heures de travail.

```mermaid
gantt
  title Planning réel, du 21 novembre au 22 décembre 2026
  dateFormat YYYY-MM-DD
  axisFormat %d/%m
  section Données
  Acquisition, audit, nettoyage, séparation      :done, d1, 2026-11-21, 2026-11-26
  Entrées du modèle AI4I (Asmaa)                 :done, d2, 2026-11-25, 1d
  section AI4I
  Protocole et contrôles d'empreinte (Asmaa)     :done, a1, 2026-12-08, 2d
  Références, calibration (Asmaa)                :done, a2, 2026-12-09, 1d
  Explicabilité, gel v1 et paquet H1 (Asmaa)     :done, a3, 2026-12-15, 1d
  section SCANIA
  Étapes S3 à S11, HGB et LSTM (Asmaa)           :done, s1, 2026-12-15, 1d
  Survie, bootstrap, calibration (Hind)          :done, s2, 2026-12-15, 2d
  section Vision et documents
  CLIP, qualité et abstention (Asmaa)            :done, v1, 2026-12-15, 1d
  Recherche documentaire et OCR (Hind)           :done, v2, 2026-12-15, 1d
  section Application
  Plateforme, décisions, recette (Hind)          :done, p1, 2026-12-22, 1d
  Agent, MLflow, audit (Asmaa)                   :done, p2, 2026-12-22, 1d
  Impact, orientation, planning, OCR (Asmaa)     :done, p3, 2026-12-22, 1d
```

## Ce qui reste, dans l'ordre

Aucune date n'est fixée : la date de soutenance n'est pas dans le dépôt. Asmaa et Hind la fixent ensemble.

| Ordre | Tâche | Qui | Dépend de |
|---:|---|---|---|
| 1 | Transmettre en privé les quatre paquets de modèles, voir [artifacts.md](artifacts.md) | Hind | — |
| 2 | Demander la relecture de la [demande de fusion](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/99), ouverte en brouillon | Asmaa | — |
| 3 | Restaurer les paquets, puis lancer la [recette complète](../acceptance/README.md#complete-acceptance) | Asmaa | 1 |
| 4 | Valider les seuils de `configs/decision_routing.json` | Les deux, avec l'encadrante | — |
| 5 | Relire et fusionner | Hind | 2, 3 |
| 6 | Répéter la soutenance avec les vrais modèles | Les deux | 3, 5 |

## Risques

| Risque | Effet | Réponse prévue |
|---|---|---|
| Les paquets de Hind n'arrivent pas | Diagnostic, image et flotte non démontrables en réel | Démonstration de secours décrite dans le [scénario](../scenario_soutenance.md) |
| Un seuil de décision est contesté | L'orientation change | Le fichier de règles est modifiable et chaque dossier garde la version utilisée |
| Une question porte sur la fiabilité en usine | Attente non couverte | Répondre « aucune preuve en usine » et montrer l'[audit](../modeling/scientific_audit.md) |
