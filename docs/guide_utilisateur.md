# Guide utilisateur

Maintenance Lab est un prototype de recherche. Une personne qualifiée doit confirmer chaque action.

Pour installer et lancer l'application, suivez le [guide Windows](../dashboard/README.md).

## Diagnostiquer une machine

1. Ouvrez **Diagnostic industriel**. La page présente les cinq défaillances étudiées.
2. Saisissez les six mesures, ou choisissez un exemple du banc d'essai. Vous n'avez pas à choisir le type de panne.
3. Cliquez sur **Lancer le diagnostic**.
4. Lisez le résultat de chaque défaillance. Plusieurs peuvent être prédites ensemble.
5. Répondez à la question « Disposez-vous d'une image du composant ou du problème détecté ? ».
   - **Oui** : choisissez le composant, puis une image JPEG, PNG ou WebP de 4 Mio maximum. Elle reste sur votre ordinateur, et vous pouvez la remplacer ou la retirer.
   - **Non** : continuez, le rapport reste complet.
6. Lisez les recommandations. Chacune cite son document et sa page.
7. Cliquez sur **Créer le rapport**. Depuis le rapport, vous pouvez l'enregistrer en PDF ou télécharger ses données.

| Résultat | Ce qu'il signifie |
| --- | --- |
| Prédit | Le score atteint le seuil. Ce n'est pas une probabilité |
| Non prédit | Le score est sous le seuil. Une panne reste possible |
| Incertain | Les modèles ne sont pas d'accord entre eux |
| Mesures insuffisantes | Une mesure manque. L'application ne le devine pas |
| Hors du domaine du modèle | Une mesure sort des valeurs vues à l'entraînement. Aucune prédiction n'est faite |
| Non pris en charge | Aucun modèle n'existe, comme pour la défaillance aléatoire |

Méfiez-vous des alertes « Usure de l'outil » : en validation, neuf sur dix étaient fausses.

## Suivre un véhicule

1. Ouvrez **Surveillance de flotte**. Cherchez un numéro, ou parcourez la liste triée par score de risque.
2. Choisissez un relevé, dans la liste ou en cliquant sur la courbe de risque.
3. Cliquez sur **Analyser ce relevé**.
4. Lisez le score de risque, les courbes de survie et le temps restant.

Il s'agit d'une relecture de données passées, sans véhicule connecté. Le temps est en pas anonymisés, pas en jours. Si l'application indique « Estimation extrapolée », n'utilisez pas le temps restant.

Si le score atteint le seuil de revue, l'application crée une proposition d'inspection. Rien n'est approuvé automatiquement.

## Décider

1. Ouvrez **Centre de décisions** et connectez-vous.
2. Lisez la proposition et saisissez un motif, qui est obligatoire.
3. Cliquez sur **Approuver et ouvrir un ordre de travail**, ou sur **Refuser**.

Seul un approbateur peut décider. Une proposition ne peut être décidée qu'une fois. L'ordre de travail passe ensuite de « ouvert » à « en cours », puis « terminé » ou « annulé ».

## Comparer des coûts

Dans **Centre de décisions**, ouvrez **Comparer des coûts** et saisissez vos propres valeurs, avec leur unité et leur source. L'application ne propose aucun coût par défaut et signale ce qui manque. Le résultat compare des scénarios : ce n'est pas une recommandation.

## Interroger les documents

Ouvrez **Assistant documentaire** et choisissez un fonds : équipements industriels ou données de flotte. Chaque extrait renvoie à la page exacte. Si les documents ne répondent pas, l'application le dit.

## Demander à l'agent de maintenance

L'agent est facultatif. Il apparaît si l'application a été lancée avec `-Agent`.

1. Ouvrez **Assistant documentaire**, onglet **Agent de maintenance**.
2. Écrivez votre demande. Ajoutez des mesures, un véhicule ou une image si vous en avez.
3. Lisez l'étiquette de la réponse, puis ce qui reste incertain et les sources.

| Étiquette | Ce qu'elle signifie |
| --- | --- |
| Information manquante | L'agent dit quelle donnée fournir. Il n'en invente aucune |
| Réponse partielle | Un outil n'a pas pu répondre. Le détail est affiché |
| Demande refusée | L'agent ne peut pas approuver, fermer un ordre de travail ni agir sur une machine |
| Règles seules | Aucun modèle de langage n'a servi |
| Mode dégradé | Le modèle de langage a échoué. Les règles ont pris le relais |

« Étapes du traitement » montre chaque outil appelé. Une proposition d'inspection n'est créée que si vous la demandez, et elle attend toujours un approbateur dans **Centre de décisions**.

## Retrouver un enregistrement

Ouvrez **Rapports**. Filtrez par type, véhicule, personne ou date, puis créez ou ouvrez le rapport. Un rapport garde les données du moment de sa création.

## Vérifier les modèles

Ouvrez **Administration** :

- **État du système** : les services disponibles et le suivi technique (requêtes, erreurs, temps de réponse).
- **Gestion des modèles** : les versions, les empreintes et les limites mesurées.
- **Expériences** : les résultats suivis dans MLflow et le statut de chaque modèle.
- **Évaluation scientifique** : les résultats mesurés, avec leurs intervalles et leurs échecs.
- **Qualité des données** : les jeux d'origine, dont AI4I et SCANIA, et leurs restrictions.
- **Journal d'audit** : chaque action, visible après connexion.
- **Outils de recherche** : le catalogue d'images et les premières versions des modèles.

## En cas de problème

| Message | Que faire |
| --- | --- |
| Le service local ne répond pas | Relancez l'application, puis cliquez sur **Réessayer** |
| Modèle non installé | Le fichier du modèle manque. Suivez le [guide Windows](../dashboard/README.md#local-models-and-accounts) |
| L'agent de maintenance n'est pas installé | Relancez l'application avec l'option `-Agent` |
| Image de qualité insuffisante | Prenez une photo plus nette, plus grande ou mieux éclairée |
| Aucune recommandation vérifiée | Les documents approuvés ne répondent pas. Consultez le manuel du constructeur |
| Trop de tentatives de connexion | Attendez 15 minutes |
