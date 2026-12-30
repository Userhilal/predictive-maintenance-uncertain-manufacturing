# Guide de démonstration

Le déroulé détaillé, avec les phrases à dire, est dans le [scénario de soutenance](../scenario_soutenance.md) : 20 minutes, 19 étapes. Cette page donne la préparation, une version courte et le plan de secours.

## La veille

1. Lancez l'application, puis vérifiez **Administration**, onglet **Modèles** : quatre fois « Chargé, empreinte vérifiée ».
2. Créez un compte opérateur et un compte approbateur. Notez les mots de passe hors du dépôt.
3. Lancez le contrôle automatique, environ deux minutes, sur une base jetable :

```powershell
uv run --locked --python 3.11.9 --group plots python -m scripts.run_interface_check --vision-archive "$HOME\Downloads\archive.zip" --output "$HOME\Desktop\controle"
```

4. Faites une sauvegarde : `python -m src.backup create`, voir le [guide de déploiement](FINAL_DEPLOYMENT_GUIDE.md).
5. Enregistrez un rapport en PDF depuis l'application.

## Une heure avant

- Fermez les autres programmes. Il faut environ 2 Go de mémoire libre.
- Analysez une première photo : elle charge les poids, les suivantes sont plus rapides.
- Ouvrez l'application dans deux navigateurs, un par compte.

## Version courte, 8 minutes

| Minute | À montrer | Message |
|---|---|---|
| 0 | Vue d'ensemble | Deux activités séparées, aucune machine commune |
| 1 | **Diagnostic industriel**, exemple « Surcharge mécanique » | Le modèle trouve la panne parmi cinq |
| 2 | Contributions, puis simulation d'un couple de 40 Nm | La surcharge passe de 0,74 à 0,002 et l'usure devient « Incertain ». C'est le modèle, pas une preuve physique |
| 3 | Couple de 500 Nm | Le modèle refuse de répondre |
| 4 | Impact, puis proposition | Valeurs déclarées hypothétiques |
| 5 | Approbation avec l'autre compte, puis **Planning** | L'auteure ne peut pas s'approuver. Conflits et stocks signalés |
| 6 | **Surveillance de flotte** | Score de classement, survie non calibrée |
| 7 | **Administration**, onglet **Évaluation** | Les échecs sont affichés : TWF, 44 %, 0 sur 4 |

## Plan de secours

| Si… | Alors |
|---|---|
| L'application s'arrête | Relancez la commande. Les données sont dans la base |
| Le port est occupé | `-Port 8790` |
| Un modèle manque | L'application le dit. Montrez les autres parties, voir « Démonstration sans les quatre modèles » dans le scénario |
| La photo est lente ou refusée | Passez cette étape. Le diagnostic reste complet |
| Une question en français reste sans réponse | C'est une limite connue. Posez-la en anglais : « What causes motor overheating? » |
| Pas d'internet | Rien ne change, tout est local |
| L'ordinateur tombe en panne | Ouvrez le rapport PDF et les [captures](captures/) |

## Captures

Prises par le contrôle automatique, sur une base jetable. Les comptes `operator.test` et `approver.test`, la machine et les coûts sont des valeurs de test. Les scores viennent des vrais modèles.

| Capture | Contenu |
|---|---|
| [diagnostic.jpg](captures/diagnostic.jpg) | Panne prédite et contributions |
| [simulation.jpg](captures/simulation.jpg) | Simulation « et si » |
| [impact.jpg](captures/impact.jpg) | Impact et orientation |
| [decision.jpg](captures/decision.jpg) | Décision d'une autre personne |
| [planning.jpg](captures/planning.jpg) | Conflit et stock insuffisant |
| [ressources.jpg](captures/ressources.jpg) | Ressources déclarées |
| [agent.jpg](captures/agent.jpg) | Agent en mode règles |
| [suivi.jpg](captures/suivi.jpg) | Qualité et dérive |
| [importance.jpg](captures/importance.jpg) | Importance globale des mesures |
