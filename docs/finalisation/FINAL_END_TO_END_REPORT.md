# Rapport de bout en bout

Exécuté le 30 décembre 2026 sur le commit `bf351e9`, sous Windows 11, avec les vrais modèles. Chaque campagne utilise une base jetable : la base
de Hind n'a reçu aucune donnée d'essai. Les équipements, coûts et stocks de ces bases sont des valeurs de test.

Preuves : [preuves/recette_finale](preuves/recette_finale/).

## Les dix parcours

| # | Parcours | Ce qui a été observé | Anomalies | Statut |
|---|---|---|---|---|
| 1 | Diagnostic industriel : mesures, prédiction, explication, image, agent, proposition, validation, intervention, rapport | Même score dans l'API, la base, l'agent et le rapport. La photo ne change pas le résultat des mesures. Une autre personne approuve | Coûts en anglais, état du rapport : corrigés | Validé |
| 2 | Flotte : véhicule, observation, score, survie, explication, agent, décision | Véhicule 10228 : score 0,858 pour un seuil de 0,114, temps médian de 305 pas, plage de 67 à 798 | Second véhicule oublié par l'agent : corrigé | Validé |
| 3 | Assistant : question, informations manquantes, outils, réponse, suite, changement de sujet | Mesures données en quatre messages, puis diagnostic avec ces valeurs exactes. 25 outils sur 26 appelés par de vraies questions | 13 défauts de compréhension : corrigés | Corrigé et validé |
| 4 | Documents : import, indexation, question en français, réponse, citation, source | Page citée relue dans le fichier. Document non approuvé jamais cité, consigne cachée ignorée | Glossaire incomplet : corrigé | Validé. Rappel en français limité |
| 5 | Opérations : proposition, approbation, planning, ressources, stock, exécution, clôture | Conflit signalé, stock retiré une seule fois, jamais négatif | Second clic sans effet : corrigé | Validé |
| 6 | Incertitude : données insuffisantes, interprétation prudente, demande, proposition | Aucun score sans les six mesures. Hors du domaine : aucune panne annoncée, décision bloquée | Phrase trop affirmative : corrigée | Validé |
| 7 | Persistance : dossier, redémarrage, réouverture, intégrité | Arrêt brutal, puis même dossier, même stock, session conservée, journal intact | Aucune | Validé |
| 8 | Comptes : connexion, actions permises, tentatives interdites, déconnexion | Aucune approbation par un opérateur, un visiteur ou l'auteur. Noms cachés après la déconnexion | Aucune | Validé |
| 9 | Interface : toutes les vues | 34 routes sur 7 largeurs, 28 contrôles, 24 parcours de navigation | Page Rapports étroite, liens trop petits : corrigés | Corrigé et validé |
| 10 | Pannes : services absents, reprise | Groq absent, base occupée ou illisible, sauvegarde abîmée, coupure : message clair et reprise | Deux lancements simultanés : corrigé | Validé |

## Réel ou simulé

| Élément | Vérifié avec |
|---|---|
| Modèles, manuels, base, navigateur, arrêt brutal | Le vrai composant |
| Rédaction, plan et image par Groq | Le vrai service, avant l'épuisement du quota |
| Quota atteint | Le vrai service, constaté pendant la recette |
| Clé refusée, réponse invalide de Groq | Des doubles dans les tests, et une réponse invalide réelle observée |
| Modèles historiques absents de la version servie | Tests automatiques seulement |
| Docker | Construit et démarré sans modèle par la CI. Non rejoué avec les modèles |

## Agent et recherche

| Jeu de questions | Bonne page dans les cinq premières | Hors sujet refusées |
|---|---:|---:|
| Audit, utilisé pour corriger | 24 sur 26 | 12 sur 12 |
| Contrôle, déjà connu | 14 sur 18 | 12 sur 12 |
| Recette, utilisé pour corriger | 15 sur 16 | 10 sur 10 |
| **Recette, écrit à l'aveugle** | **9 sur 16** | **8 sur 8** |

Seule la dernière ligne mesure des questions nouvelles. L'écart avec les autres montre que le glossaire s'est ajusté aux questions connues.

Formulations que l'agent ne comprend pas encore en mode local : « Quels diagnostics récents ? », « Quelles sont les performances des modèles ? ».
Il le dit et propose ses sujets. Les pages **Rapports** et **Administration** donnent ces réponses.

## Méthode

Reproduire, trouver la cause, corriger, ajouter un test, rejouer, puis second passage complet. Le second passage a encore trouvé trois défauts :
la question proposée sur un véhicule inexistant, le libellé anglais des coûts et la phrase sur les relevés atypiques.
