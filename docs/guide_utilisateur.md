# Guide utilisateur

Maintenance Lab est un prototype de recherche. Une personne qualifiée doit confirmer chaque action.

Pour installer et lancer l'application, suivez le [guide Windows](../dashboard/README.md).

## Suivre un dossier

La **Vue d'ensemble** liste ce qui attend quelqu'un : retards, conflits, stocks insuffisants, propositions à valider, dates à fixer, impacts à
évaluer. Cliquez sur une ligne pour ouvrir l'enregistrement.

Quand vous ouvrez un diagnostic ou un véhicule, une barre reste en haut des pages. Elle montre le résultat, les cinq étapes et un bouton vers la
prochaine action. **Demander à l'agent** reprend ce dossier. **Fermer le dossier** retire la barre et ne supprime rien.

## Diagnostiquer une machine

1. Ouvrez **Diagnostic industriel**. La page présente les cinq défaillances étudiées.
2. Saisissez les six mesures, ou choisissez un exemple du banc d'essai. Vous n'avez pas à choisir le type de panne.
3. Cliquez sur **Lancer le diagnostic**.
4. Lisez le résultat de chaque défaillance. Plusieurs peuvent être prédites ensemble.
5. À l'étape **Image**, ajoutez une photo du composant si vous en avez une.
   - **Oui** : choisissez le composant, puis une image JPEG, PNG ou WebP de 4 Mio maximum. Elle reste sur votre ordinateur, et vous pouvez la remplacer ou la retirer.
   - **Non** : continuez, le rapport reste complet.
6. Évaluez l'impact, si vous avez des valeurs. Cette étape est facultative et décrite ci-dessous.
7. Lisez la synthèse et les recommandations. Chacune cite son document et sa page.
8. Cliquez sur **Créer le rapport**. Depuis le rapport, vous pouvez l'enregistrer en PDF ou télécharger ses données.

| Résultat | Ce qu'il signifie |
| --- | --- |
| Prédit | Le score atteint le seuil. Ce n'est pas une probabilité |
| Non prédit | Le score est sous le seuil. Une panne reste possible |
| Incertain | Les modèles ne sont pas d'accord entre eux |
| Mesures insuffisantes | Une mesure manque. L'application ne le devine pas |
| Hors du domaine du modèle | Une mesure sort des valeurs vues à l'entraînement. Aucune prédiction n'est faite |
| Non pris en charge | Aucun modèle n'existe, comme pour la défaillance aléatoire |

Méfiez-vous des alertes « Usure de l'outil » : en validation, neuf sur dix étaient fausses.

## Comprendre et simuler un résultat

Sous chaque panne, un graphique montre ce que chaque mesure ajoute au score ou lui retire, par rapport à une machine aux valeurs médianes. **Cela décrit le modèle, pas la cause de la panne.**

1. Dans **Et si une mesure changeait ?**, modifiez une ou plusieurs mesures.
2. Cliquez sur le bouton de simulation. Les scores mesurés et simulés sont comparés, et une courbe montre l'effet d'une seule mesure.

Rien n'est enregistré et le diagnostic ne change pas. Hors de la plage connue, le modèle ne répond pas. Un score plus bas ne prouve pas qu'un réglage évite la panne.

## Évaluer l'impact et choisir une orientation

L'étape 4 du diagnostic calcule ce que la panne coûterait. **Toutes les valeurs viennent de vous.** Un champ vide reste une valeur
manquante, jamais devinée.

1. Donnez le nom de l'équipement et la source de vos valeurs. Dites s'il s'agit de valeurs réelles ou d'un scénario hypothétique.
2. Saisissez la durée d'arrêt et le coût de chaque panne signalée. Écrivez `8`, ou `6 à 10` si vous hésitez.
3. Ajoutez si possible la production par heure, le coût d'une heure d'arrêt, les coûts indirects et le budget.
4. Si d'autres machines dépendent de celle-ci, ajoutez un lien par machine alimentée. Sans lien, aucune propagation n'est calculée.
5. Pour comparer les deux options, remplissez **Comparer réparer et remplacer**.
6. Cliquez sur **Évaluer l'impact**.

| Orientation | Quand elle apparaît |
| --- | --- |
| Maintenance | L'impact est limité, ou aucune panne n'est prédite |
| Réparer ou acheter | L'impact est élevé, même avec vos valeurs les plus basses |
| Revue humaine | La preuve est incertaine, la photo contredit les mesures, ou il manque des valeurs |

La page affiche la raison de chaque critère, même sans effet. Les seuils sont une proposition académique : ils sont dans
`configs/decision_routing.json` et votre responsable doit les valider.

## Proposer une intervention

1. Connectez-vous. Dans l'étape 4, choisissez l'action, la priorité et le motif.
2. Ajoutez si possible la date, la durée, le responsable et les ressources.
3. Envoyez la proposition. Une **autre** personne, avec un compte approbateur, doit la valider.

Vous pouvez choisir une action différente de l'orientation. Elle est alors signalée à l'approbateur.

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

Seul un approbateur peut décider, et jamais sur sa propre proposition industrielle. Une proposition ne peut être décidée qu'une fois. L'ordre de travail passe ensuite de « ouvert » à « en cours », puis « terminé » ou « annulé ». Il peut aussi être mis en pause.

**Terminer une intervention.** Cliquez sur **Terminer l'intervention**, écrivez le compte rendu, puis cochez les pièces vraiment utilisées. Chaque pièce cochée sort du stock déclaré. Pour annuler un ordre, le motif est obligatoire. Le compte rendu ou le motif apparaît dans le rapport.

## Suivre le planning

Dans **Centre de décisions**, l'onglet du planning liste les interventions approuvées. Deux interventions qui demandent la même personne ou la même ressource au même moment sont signalées. L'application ne déplace rien : changez vous-même la date, la durée ou les ressources.

## Déclarer les ressources

Dans **Centre de décisions**, l'onglet des ressources liste les personnes, outils et pièces que vous déclarez, avec leur quantité. Il faut être connecté. Le planning propose ces noms.

Une quantité insuffisante ou une double réservation est signalée. Pour enregistrer malgré tout, il faut le confirmer. **L'application n'est reliée à aucun magasin :** elle ne connaît que vos déclarations.

## Comparer des coûts

Dans **Centre de décisions**, ouvrez **Comparer des coûts** et saisissez vos propres valeurs, avec leur unité et leur source. L'application ne propose aucun coût par défaut et signale ce qui manque. Le résultat compare des scénarios : ce n'est pas une recommandation.

## Interroger les documents

Ouvrez **Assistant documentaire** et choisissez un fonds : équipements industriels ou données de flotte. Chaque extrait renvoie à la page exacte. Si les documents ne répondent pas, l'application le dit.

Les manuels industriels sont en anglais. Une question en français passe par un vocabulaire écrit à la main, qui échoue souvent : 2 bonnes réponses sur 10 questions nouvelles. La page nomme alors les mots inconnus. **Posez la question en anglais pour de meilleurs résultats.**

## Importer un document

1. Connectez-vous, puis ouvrez **Assistant documentaire**, onglet de la bibliothèque.
2. Choisissez un PDF, une image PNG ou JPEG, ou un texte de 20 Mio maximum.
3. Donnez le titre, la version, l'auteur et ce qui autorise son utilisation. Sans droits connus, l'import est refusé.
4. Choisissez la collection (maintenance générale, documents de l'entreprise ou flotte) et la confidentialité.
5. Cliquez sur **Importer**. Une page numérisée est lue par reconnaissance de texte, sur votre ordinateur.
6. Une autre personne approuve le document. Il devient alors cherchable et peut être cité dans un diagnostic.

Le texte reconnu sur une image peut contenir des erreurs : l'application le signale. Ouvrez toujours la page d'origine avant d'agir.

## Demander à l'agent de maintenance

L'agent démarre avec la commande principale du projet.

1. Ouvrez **Assistant documentaire**, onglet **Agent de maintenance**.
2. Écrivez votre demande. Vous pouvez donner les mesures en plusieurs messages : l'agent garde celles qu'il connaît et demande les autres.
3. Lisez l'étiquette de la réponse, puis ce qui reste incertain et les sources.

| Étiquette | Ce qu'elle signifie |
| --- | --- |
| Information manquante | L'agent dit quelle donnée fournir. Il n'en invente aucune |
| Réponse partielle | Un outil n'a pas pu répondre. Le détail est affiché |
| Demande refusée | L'agent ne peut pas approuver, fermer un ordre de travail ni agir sur une machine |
| Règles seules | Aucun modèle de langage n'a servi |
| Mode dégradé | Le modèle de langage a échoué. Les règles ont pris le relais |

L'agent peut aussi évaluer l'impact, expliquer l'orientation, lire le planning et le stock, classer les véhicules par risque et chercher dans les documents importés. Avec un diagnostic ouvert, il commence par rappeler son résultat.

« Fiabilité et étapes de l'analyse » montre chaque outil appelé. Pour une rédaction par Groq, cochez l'accord : il vaut pour la conversation ouverte. Une proposition n'est créée que si vous la demandez, et elle attend toujours un approbateur dans **Centre de décisions**.

## Suivre la qualité et la dérive

Dans **Administration**, l'onglet **Suivi et dérive** compare vos diagnostics aux données d'entraînement : mesures manquantes, valeurs hors du domaine, dérive et répartition des scores. La dérive demande au moins 100 relevés différents. En dessous, la page le dit et n'affiche aucun chiffre. La justesse réelle ne peut pas être suivie, car aucune panne constatée n'est enregistrée.

## Sauvegarder

La commande est dans le [guide Windows](../dashboard/README.md#local-models-and-accounts). La sauvegarde contient les comptes et les documents privés : ne la partagez pas.

## Retrouver un enregistrement

Ouvrez **Rapports**. Filtrez par type, véhicule, personne ou date, puis créez ou ouvrez le rapport. Un rapport garde les données du moment de sa création.

## Vérifier les modèles

Ouvrez **Administration** :

- **État du système** : les services disponibles et le suivi technique (requêtes, erreurs, temps de réponse).
- **Modèles** : les versions, les empreintes et les limites mesurées.
- **Expériences** : les résultats suivis dans MLflow et le statut de chaque modèle.
- **Évaluation des modèles** : la fiabilité de chaque catégorie de défaillance, les résultats mesurés, leurs intervalles et leurs échecs.
- **Données** : les jeux d'origine, dont AI4I et SCANIA, et leurs restrictions.
- **Journal d'audit** : chaque action, visible après connexion.
- **Outils** : le catalogue d'images et les premières versions des modèles.

## En cas de problème

| Message | Que faire |
| --- | --- |
| Le service local ne répond pas | Relancez l'application, puis cliquez sur **Réessayer** |
| Modèle non installé | Le fichier du modèle manque. Suivez le [guide Windows](../dashboard/README.md#local-models-and-accounts) |
| L'agent de maintenance n'est pas installé | Relancez l'application avec la [commande principale](../README.md#lancer-lapplication) |
| La base de données est occupée | Un autre programme l'utilise. Attendez un instant, puis recommencez |
| Image de qualité insuffisante | Prenez une photo plus nette, plus grande ou mieux éclairée |
| Aucune recommandation vérifiée | Les documents approuvés ne répondent pas. Consultez le manuel du constructeur |
| Trop de tentatives de connexion | Attendez 15 minutes |
