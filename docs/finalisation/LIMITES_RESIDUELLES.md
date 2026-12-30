# Limites résiduelles

À dire devant le jury. Le détail historique reste dans [FINAL_LIMITATIONS.md](FINAL_LIMITATIONS.md).

## Scientifiques, assumées

| Sujet | Limite |
|---|---|
| Données machines | Simulées. Un bon résultat montre que le modèle retrouve une formule |
| TWF | 2 pannes trouvées sur 6, 18 fausses alertes |
| RNF | Aucun modèle |
| Score de flotte | Classement. À ce seuil, une alerte sur trois est juste et 18 réparations sur 61 sont trouvées |
| Survie | Calibration refusée, 0 candidat sur 4. Test officiel verrouillé |
| Temps restant | Avant une réparation enregistrée, en pas anonymisés |
| Photos | Type juste à 44 %. Étiquettes et droits non vérifiés |
| Sources | AI4I, photos et SCANIA n'ont aucune machine en commun |

## Logicielles

- Recherche : 7 questions sur 16 sans bonne page au dernier jeu, écrit à l'aveugle. Une question hors sujet acceptée à tort sur les anciens jeux.
- Agent : 5 mauvais choix d'outil sur 28 questions indépendantes, en mode local.
- Groq : quota gratuit. Une réponse peut revenir au texte local.
- Un poste, une base SQLite, HTTP simple. Stocks et plannings déclarés à la main, une unité par pièce.
- Aucun essai par un technicien, aucun essai sur plusieurs jours.

## Bloqué, et par qui

| Blocage | Contrôle empêché | Solution autorisée |
|---|---|---|
| Moteur Docker arrêté | Comparaison Windows et Docker sur cette version | Hind démarre Docker Desktop, puis `docker compose up` selon le [guide](FINAL_DEPLOYMENT_GUIDE.md) |
| Encodeur et index multilingues absents | Recherche multilingue expérimentale | Transfert privé par Asmaa : [liste et empreintes](../progress/artefacts_manquants_hind.md) |
| Recette finale, branche `hind/recette-finale` | Relecture par une seconde personne, CI | Hind envoie la branche, Asmaa la relit |
| AI4I G2, nouvelle calibration | Mise en service | Accord écrit d'Asmaa et de Hind |
| Licence | Version 1.0.0 | Choix d'Asmaa et de Hind |
| Droits et étiquettes des photos | Vérité terrain | Auteurs de la collection, expert |
