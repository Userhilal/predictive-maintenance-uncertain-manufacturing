# Audit de la logique métier

## Le processus

| Étape | Terminée quand | Prochaine action proposée |
|---|---|---|
| 1. Surveiller | Les mesures sont enregistrées | — |
| 2. Diagnostiquer | Le modèle a répondu | Reprendre les mesures si elles manquent ou sortent du domaine |
| 3. Comprendre | Les facteurs sont disponibles | — |
| 4. Décider | Une proposition est approuvée ou refusée | Évaluer l'impact, proposer, faire valider |
| 5. Agir et suivre | L'ordre de travail est terminé ou annulé | Planifier, régler un conflit, commencer, terminer, créer le rapport |

[`src/dossier.py`](../../src/dossier.py) calcule ces étapes à partir des enregistrements. Les pages, l'agent et le centre de contrôle
l'utilisent tous : ils ne peuvent pas se contredire. Il ne calcule aucun score et n'écrit rien.

## Règles contrôlées

| Règle | Constat |
|---|---|
| L'incertitude atteint la décision | Un résultat hors du domaine ou incomplet bloque l'étape « Décider ». La carte de décision liste ce qui reste incertain |
| Une panne sans modèle | Affichée « non pris en charge », jamais « absente » |
| Validation humaine | L'auteur d'une proposition industrielle ne peut pas l'approuver. L'agent n'a aucun outil pour approuver ou clôturer |
| Doublons | Une proposition active par analyse. Une autre demande ouverte sur le même équipement est signalée |
| Conflit de planning | Refusé, sauf confirmation écrite dans le journal |
| Pièce manquante | Ajoutée au planning : refusée. Demandée dès la proposition : acceptée, mais signalée jusqu'à la clôture, impossible sans stock |
| Stock | Une clôture retire une pièce, une seule fois, même avec huit demandes simultanées. Une annulation ne retire rien |
| Coûts | Calculés sur les valeurs saisies. Aucune valeur par défaut |
| Rapport | Même score, même seuil, même décision et même date que la base |
| Trois sources de données | Jamais réunies. L'agent le dit quand une question les mélange |

## Ordre de « À traiter »

Règle écrite, pas un score : retards, conflits, stocks insuffisants, propositions à valider, ordres sans date, impacts à évaluer. La priorité
choisie par une personne départage les lignes d'un même groupe.

## Remarques sans changement

- Sur la flotte, la même personne peut analyser un véhicule puis approuver la proposition, si elle est approbatrice. Seules les propositions
  industrielles exigent deux personnes. Étendre cette règle est un choix d'Asmaa et de Hind.
- Une date passée reste possible pour une intervention déjà commencée.

Preuves : `scenarios.json` et `securite_apres.json` dans [preuves/audit_final](preuves/audit_final/), `tests/integration/test_dossier.py`,
`test_planning.py`.
