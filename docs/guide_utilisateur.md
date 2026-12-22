# Guide utilisateur

Maintenance Lab est un prototype de recherche. Une personne qualifiée doit confirmer chaque action.

Pour installer et lancer l'application, suivez le [guide Windows](../dashboard/README.md).

## Diagnostiquer une machine

1. Ouvrez **Diagnostic**. Les cinq catégories de panne sont présentées avec la fiabilité de leur modèle.
2. Saisissez les six relevés, ou chargez une ligne réelle du jeu AI4I. Vous n'avez pas à choisir le type de panne.
3. Cliquez sur **Lancer le diagnostic**.
4. Lisez le résultat de chaque mode. Plusieurs pannes peuvent être prédites ensemble.
5. Répondez à la question « Disposez-vous d'une image du composant ou du problème détecté ? ».
   - **Oui** : choisissez le composant, puis une image JPEG, PNG ou WebP de 4 Mio maximum. Elle reste sur votre ordinateur.
   - **Non** : continuez, le rapport reste complet.
6. Lisez les recommandations. Chacune cite son document et sa page.
7. Cliquez sur **Créer le rapport**. Depuis le rapport, vous pouvez l'enregistrer en PDF ou télécharger ses données.

| Résultat | Ce qu'il signifie |
| --- | --- |
| Prédit | Le score atteint le seuil du mode. Ce n'est pas une probabilité |
| Non prédit | Le score est sous le seuil. Une panne reste possible |
| Incertain | Les modèles ne sont pas d'accord entre eux |
| Informations insuffisantes | Un relevé manque. L'application ne le devine pas |
| Hors de la plage du modèle | Un relevé sort des valeurs vues à l'entraînement. Aucun mode n'est évalué |
| Non pris en charge | Aucun modèle n'existe, comme pour RNF |

Méfiez-vous des alertes TWF : en validation, neuf sur dix étaient fausses.

## Suivre un véhicule SCANIA

1. Ouvrez **Véhicules** et cherchez un numéro.
2. Choisissez un pas d'observation, dans la liste ou en cliquant sur la courbe de risque.
3. Cliquez sur **Évaluer ce pas**.
4. Lisez le score de risque, les courbes de survie et le temps restant.

Il s'agit d'une relecture de données passées, sans véhicule connecté. Le temps est en pas anonymisés, pas en jours. Si l'application indique « Estimation extrapolée », n'utilisez pas le temps restant.

Si le score atteint le seuil de revue, l'application crée une proposition d'inspection. Rien n'est approuvé automatiquement.

## Décider

1. Ouvrez **Centre de décision** et connectez-vous.
2. Lisez la proposition et saisissez un motif, qui est obligatoire.
3. Cliquez sur **Approuver et ouvrir un ordre de travail**, ou sur **Refuser**.

Seul un approbateur peut décider. Une proposition ne peut être décidée qu'une fois. L'ordre de travail passe ensuite de « ouvert » à « en cours », puis « terminé » ou « annulé ».

## Comparer des coûts

Ouvrez **Comparaison des coûts** et saisissez vos propres valeurs, avec leur unité et leur source. L'application ne propose aucun coût par défaut et signale ce qui manque. Le résultat compare des scénarios : ce n'est pas une recommandation.

## Vérifier les modèles

- **Évaluation scientifique** : les résultats mesurés, avec leurs intervalles et leurs échecs.
- **Modèles et suivi** : les empreintes des modèles, l'activité et le journal d'audit.
- **Provenance des données** : les sources et leurs restrictions.

## En cas de problème

| Message | Que faire |
| --- | --- |
| Le service local ne répond pas | Relancez l'application, puis cliquez sur **Réessayer** |
| Modèle non installé | Le fichier du modèle manque. Suivez le [guide Windows](../dashboard/README.md#local-models-and-accounts) |
| Image de qualité insuffisante | Prenez une photo plus nette, plus grande ou mieux éclairée |
| Aucune recommandation vérifiée | Les documents approuvés ne répondent pas. Consultez le manuel du constructeur |
| Trop de tentatives de connexion | Attendez 15 minutes |
