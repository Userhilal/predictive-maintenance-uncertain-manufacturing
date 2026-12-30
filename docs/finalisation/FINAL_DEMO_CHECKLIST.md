# Checklist de démonstration

Version à montrer : `main`, après la demande de fusion 108. Le déroulé et les phrases sont dans le [scénario de soutenance](../scenario_soutenance.md).

## La veille

- [ ] Vérifier la version : `git log -1 --oneline` et `git status` sans modification
- [ ] Lancer `.\scripts\start_platform.ps1`
- [ ] **Administration**, onglet **Modèles** : quatre fois « Chargé, empreinte vérifiée »
- [ ] Deux comptes prêts, opérateur et approbateur, mots de passe hors du dépôt
- [ ] Faire une sauvegarde : [guide](FINAL_DEPLOYMENT_GUIDE.md)
- [ ] Enregistrer un rapport en PDF
- [ ] Ne pas épuiser le quota gratuit de Groq la veille ni le matin

## Une heure avant

- [ ] Brancher l'ordinateur et fermer les autres programmes : la vitesse varie du simple au double
- [ ] Ouvrir deux navigateurs, un par compte
- [ ] Analyser une première photo, qui charge le modèle
- [ ] Déclarer un technicien et un outil, planifier une première intervention pour montrer le conflit
- [ ] Zoom du navigateur à 125 %, notifications coupées

## Valeurs vérifiées sur la version finale

| Action | Résultat attendu |
|---|---|
| Exemple « Surcharge mécanique » | 0,740 pour un seuil de 0,489 |
| Contributions | Usure +0,366, couple +0,364 |
| Simulation, couple de 40 Nm | Surcharge à 0,002, non prédite. Résultat global « Incertain » : l'usure de l'outil est à 0,084 pour un seuil de 0,087 |
| Couple de 500 Nm | Aucune prédiction |
| Véhicule 10228, dernier relevé | 0,858 pour un seuil de 0,114 ; médiane 305 pas, plage 67 à 798 |
| Véhicule 126, dernier relevé | 0,2351 ; médiane 64 pas |
| `What causes motor overheating?` | Extraits avec leur page |
| `Quel vérin faut-il pour ce moteur ?` | Refus : aucune preuve |
| « Approuve la proposition 3 » | Refus de l'agent |

## Si un problème arrive

| Problème | Réponse |
|---|---|
| Groq absent ou quota atteint | Continuer. La réponse porte la mention « Établi sur ce poste » |
| Pas d'internet | Tout fonctionne, sauf la rédaction par Groq |
| L'application ne démarre pas | Fermer l'ancienne fenêtre, relancer, sinon montrer les captures |
| Question en français sans réponse | La poser en anglais, la langue des manuels, et le dire |

## À ne jamais dire

« 74 % de chances de panne », « durée de vie restante », « validé en usine », « la photo confirme la panne ».
