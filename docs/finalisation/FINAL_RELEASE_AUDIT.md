# Audit de la version finale

Recette du 30 décembre 2026. Code validé : branche `hind/recette-finale`, commit `bf351e9`, issue de `main` après la demande de fusion 107.
Elle est fusionnée dans `main` par la demande 108, commit `963838c`.
Les commits suivants ne changent que des documents, des preuves et le masquage d'un mot de passe d'essai dans un script de contrôle.

**Verdict : prêt pour une soutenance académique. Aucune qualification industrielle.**

## Pourquoi « prêt »

- Les dix parcours demandés ont été exécutés dans l'application réelle : [rapport de bout en bout](FINAL_END_TO_END_REPORT.md).
- Aucun défaut critique ou majeur connu ne reste ouvert.
- Les quatre modèles portent l'empreinte du registre. Aucun modèle, seuil, calibration ou fichier Test n'a été touché.
- Chaque chiffre annoncé dans les deux scénarios de démonstration a été retrouvé : 15 sur 15.

## Inventaire et couverture

Le détail, avec un identifiant, une preuve et un statut par ligne, est dans [FINAL_TEST_MATRIX.json](FINAL_TEST_MATRIX.json).

| Éléments | Inventoriés | Dans la matrice |
|---|---:|---:|
| Fonctionnalités | 35 | 35 |
| Routes de l'interface | 34 | 34 |
| Adresses de l'API | 57 | 57 |
| Modèles | 4 | 4 |
| Outils de l'agent | 26 | 26 |
| Parcours demandés | 10 | 10 |
| Anomalies de cette recette | 22 | 22 |
| Contrôles | 15 | 15 |

| Statut | Lignes |
|---|---:|
| Validé | 162 |
| Corrigé et validé | 32 |
| Non applicable | 4 |
| Non validé | 3 |
| Bloqué par une dépendance externe | 2 |

## Résultats

| Contrôle | Nature | Résultat |
|---|---|---|
| Tests automatiques | Unitaires, avec doubles, intégration | 1 217 réussis, 0 échec, 1 ignoré |
| Interface | Vrai navigateur | 28 sur 28 |
| Toutes les pages, de 320 à 1 920 px | Vrai navigateur | 238 affichages sans défaut |
| Navigation, session, actualisation | Vrai navigateur | 24 sur 24 |
| Scénarios | Application réelle | 50 sur 50 |
| Attaques | Application réelle | 41 sur 41 sans effet |
| Adresses de l'API | Application réelle | 57 sur 57, 139 demandes |
| Pannes | Application réelle | 14 sur 14 |
| Science recalculée | Modèles réels, Train et Validation | 38 sur 38 |
| Groq | Vrai service | 15 sur 16 |
| CI GitHub, demande 108 | Sans modèles privés, Windows et Linux | 9 sur 9 |

Le test ignoré demande une attestation gardée par la propriétaire du modèle historique. L'écart de Groq est un refus prudent sur une question
dont la réponse existait. Le quota gratuit du jour est ensuite atteint : l'application l'a dit et a répondu en local.

## Anomalies

22 anomalies trouvées et corrigées : 3 majeures, 16 modérées, 3 mineures. Les trois majeures concernaient l'assistant :

| Défaut | Correction |
|---|---|
| « Et si le couple passait à 40 Nm ? » enregistrait un diagnostic ou redemandait tout | Simulation, rien n'est enregistré |
| Une vitesse de -5 était lue 5 | Le signe est lu, la valeur est refusée |
| Deux valeurs pour une même mesure : une seule était gardée, sans le dire | L'agent demande laquelle garder |

Les 19 autres sont dans la matrice, avec leur cause et leur test. Aucun test n'a été supprimé, affaibli ou désactivé.

## Ce qui n'est pas validé

| Sujet | Cause |
|---|---|
| Recherche en français | 8 bonnes pages sur 14 au dernier jeu, écrit à l'aveugle. Les manuels sont en anglais |
| Calibration de survie, AI4I G2 | 0 candidat sur 4, G2 bloqué. Accord écrit des deux auteures nécessaire |
| Essai par un technicien, usage de plusieurs jours | Hors de portée d'une recette sur un poste |

| Bloqué | Qui peut le lever |
|---|---|
| Docker avec les modèles : moteur arrêté, dernière preuve du 23 décembre. La CI a construit et démarré l'image sans modèle | Hind, en démarrant Docker Desktop |
| Recherche multilingue expérimentale : fichiers absents | Asmaa, par transfert privé |

## Limites scientifiques

- Données machines simulées. Usure de l'outil : F1 de 0,15. Défaillance aléatoire : aucun modèle.
- Type de défaut visuel juste à 44 %. Étiquettes et droits des photos non vérifiés.
- Scores non calibrés : jamais des probabilités. Temps restant : avant une réparation enregistrée, pas une durée de vie.
- Les trois sources n'ont aucune machine en commun.
- Les deux derniers jeux de questions ont été écrits pendant cette recette, sans annotateur indépendant.

## Vitesse

Un diagnostic prend 73 ms en médiane, une simulation avec sa courbe 151 ms. Démarrage en 8,0 s, 588 Mo de mémoire.

Plus tôt dans la journée, les mêmes opérations prenaient 51 et 80 ms. La page d'accueil avec 5 000 dossiers a suivi la même pente. L'ancien
code, relancé au même instant sur cette page, n'était pas plus rapide (1,4 s contre 0,9 s) : l'ordinateur avait ralenti, pas le programme.
