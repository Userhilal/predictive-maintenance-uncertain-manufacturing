# Audit de l'interface

Contrôlée dans un vrai navigateur : 28 étapes réussies sur 28 ([interface.json](preuves/audit_final/interface.json)). Le contrôle ajoute
d'abord cinq défauts exprès et les trouve tous. Il ouvre 23 vues en largeur 1440, 768 et 390.

| Constat | Gravité | Correction |
|---|---|---|
| Aucune vue d'ensemble d'un dossier | P1 | Barre du dossier : résultat, cinq étapes, prochaine action, sur toutes les pages |
| Un rechargement perdait l'étape et la conversation | P1 | Adresse propre à chaque étape, conversation gardée dans l'onglet |
| Première page sans rien à faire | P2 | File « À traiter ». Chaque ligne ouvre son enregistrement |
| « Nouveau diagnostic » rouvrait l'ancien | P2 | Repart d'un formulaire vide |
| Une proposition ne pouvait pas être ouverte directement | P2 | Adresse par proposition, carte mise en évidence |
| Coût et incertitude absents de la carte de décision | P2 | Ajoutés, détail à la demande |
| Libellés coupés à 390 px | P3 | Seule l'étape en cours garde son libellé. Les autres restent lus par un lecteur d'écran |
| Cinq chiffres sur quatre colonnes dans la flotte | P3 | Cinq colonnes |

Le style validé, les couleurs et le menu sont conservés. Les informations techniques restent dans **Administration**.

## Captures réelles

Base de démonstration, comptes de démonstration. L'équipement « Fraiseuse de démonstration » est un nom saisi pour l'essai.

| | |
|---|---|
| ![Centre de contrôle](preuves/audit_final/captures/centre_de_controle.jpg) | ![Dossier ouvert](preuves/audit_final/captures/dossier_ouvert.jpg) |
| ![Flotte](preuves/audit_final/captures/flotte.jpg) | ![Décision](preuves/audit_final/captures/decision.jpg) |
| ![Agent](preuves/audit_final/captures/agent.jpg) | ![Téléphone](preuves/audit_final/captures/mobile.jpg) |

## Non vérifié

Aucun essai avec un technicien, ni avec un lecteur d'écran réel, ni avec Firefox ou Safari.
