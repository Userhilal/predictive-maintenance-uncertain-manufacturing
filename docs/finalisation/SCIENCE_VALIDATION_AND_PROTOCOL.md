# Qualification scientifique de la branche d’ingénierie

La commande ci-dessous rejoue la politique déployée sans entraînement, sans modifier les seuils et sans accéder aux partitions Test protégées. La preuve locale agrégée est `data/processed/app/sprint-scientific-audit.json`, schéma `scientific-audit-v3`.

```powershell
$env:OPENBLAS_NUM_THREADS = '2'
$env:OMP_NUM_THREADS = '2'
& .\.venv\Scripts\python.exe -B -m scripts.scientific_audit `
    --archive data/raw/industrial_fault_images.zip `
    --scania-train-dir '<dossier source contenant train_tte.csv>' `
    --output data/processed/app/nouvelle-preuve-scientifique.json
```

## AI4I 2020, benchmark simulé par ses auteurs

Sur 1 497 observations de Validation, l’audit compare les alertes de la moyenne de l’ensemble aux décisions réellement servies. La politique déployée écarte d’abord les mesures hors du support de Train, puis s’abstient mode par mode sur un désaccord entre membres. Les rappels sur les lignes acceptées et sur tous les positifs répondent à des questions différentes.

| Mode | Positifs Train / Validation | Moyenne au seuil, VP / FP / FN | Règle servie, VP / FP / FN acceptés | Abstentions positives / négatives | Rappel automatique, sur tous les positifs |
| --- | ---: | ---: | ---: | ---: | ---: |
| TWF | 32 / 6 | 2 / 18 / 4 | 1 / 6 / 4 | 1 / 33 | 1/6 |
| HDF | 75 / 23 | 23 / 3 / 0 | 23 / 3 / 0 | 0 / 1 | 23/23 |
| PWF | 75 / 11 | 11 / 0 / 0 | 11 / 0 / 0 | 0 / 1 | 11/11 |
| OSF | 68 / 15 | 15 / 0 / 0 | 15 / 0 / 0 | 0 / 0 | 15/15 |
| RNF | 1 / 0 | Non pris en charge | Non pris en charge | — | Indéterminé |

Pour TWF, 1 463 lignes sur 1 497 sont acceptées, dont cinq des six positives. Les alertes sont justes une fois sur sept. Rendre visibles les abstentions réduit les fausses alertes automatiques et laisse aussi un vrai cas à examiner. Une perturbation diagnostique de ±10 % des seuils change entre quatre et sept fausses alertes TWF, sans changer la détection d’une instance sur six. À +10 %, OSF envoie deux positifs en revue. Cette sensibilité ne sert à sélectionner aucun seuil.

Aucun identifiant ou vecteur complet de Validation n'est dupliqué dans Train. 1 364 lignes de Validation sur 1 497 ont au moins un voisin immédiat dans Train. La corrélation d’une ligne Train avec sa voisine atteint 0,999 pour la température de l’air et 0,902 pour l’usure. Les scores de HDF, PWF et OSF reflètent notamment des règles de construction du benchmark à partir des variables présentes. Les intervalles de Wilson décrivent les effectifs binomiaux et n’établissent pas une généralisation avec observations dépendantes. Pour TWF, le mécanisme combine une mesure de temps d’usure et un seuil aléatoire non observé. RNF ne possède aucun positif Validation et reste sans estimation de performance ni probabilité.

### Protocole d’amélioration soumis à approbation

1. Geler le registre actuel, le classement des modes et les preuves. Comparer, dans Train uniquement, la fréquence par mode, les règles physiques documentées et un classifieur pondéré simple. Pour TWF, comparer aussi à l’usure seule. Maintenir RNF hors prédiction tant qu’un nombre suffisant de cas indépendants n’est pas établi.
2. Créer cinq blocs chronologiques à partir de l’UDI dans Train. Écarter du fit les lignes à moins de 500 UDI des bordures du bloc évalué. Ce regroupement mesure la sensibilité à la dépendance par séquence simulée. Il ne représente pas des machines distinctes. Documenter par bloc le nombre de positifs et les folds inexploitables. Ajuster transformations, pondérations et seuils uniquement dans les folds internes, avec l’embargo appliqué à chaque séparation.
3. Rapporter AP, rappel automatique, précision, couverture des positifs, charge de revue et matrices par mode, en conservant les abstentions dans le dénominateur du rappel automatique. Comparer les écarts par bloc et publier les effectifs. Si un choix est possible, retenir la meilleure AP macro hors RNF dans les folds internes, puis privilégier le modèle le plus simple en cas d’égalité. Le candidat doit ensuite battre le meilleur comparateur en AP macro et préserver le rappel automatique des positifs à charge de revue comparable. Fixer la capacité de revue avec le métier avant toute utilisation opérationnelle.
4. Employer les anciennes preuves de Validation comme comparaison descriptive seulement. Sans jeu indépendant approuvé ni stabilité publique des résultats, garder le candidat expérimental. Aucun seuil, calibrateur, Test ou modèle gelé n’est modifié dans ce sprint.

## SCANIA Component X

Le `train_tte.csv` authentifié confirme 23 550 véhicules, dont 2 272 avec réparation enregistrée et 21 278 censurés à droite. Ce résultat concerne le suivi d’un composant anonymisé, en pas anonymisés. Le score de classement n’est pas une probabilité ni une date de panne.

La [preuve scientifique existante sur le holdout interne](../modeling/scania_holdout_evaluation.json) rapporte AP 0,1569 et ROC-AUC 0,8455 pour C1. Avec un point d’observation sélectionné par véhicule et une capacité de revue de 5 %, 235 véhicules sont triés. 107 résultats restent inconnus à l’horizon, 31 réparations sur 120 sont captées, 97 sorties négatives connues sont envoyées en revue et 89 réparations connues ne sont pas captées. La précision de 24,22 % s’applique seulement aux 128 résultats connus dans la file. Le même budget capture 4 réparations sur 120 avec l’âge seul. Le journal sépare les cas censurés des fausses alertes. La [sélection historique de calibration](../modeling/scania_one_shot_release_gates.md) n’a trouvé aucun des quatre candidats améliorant les deux pertes conjointement, ce qui maintient le verrou.

Pour une nouvelle étude, conserver les horizons 6, 12, 24 et 48 et utiliser des prédictions calculées avec l’historique antérieur à la date d’index. Séparer par véhicule. Réserver un fold interne au calibrateur, avec estimation de la censure sur les observations de fit seulement. Comparer une référence sans variables à estimation de survie et les candidats Cox ou Weibull sur le Brier pondéré par la censure, l’erreur de calibration par horizon et la perte logarithmique groupée, selon le [protocole existant](../modeling/scania_one_shot_release_gates.md). Rapporter les poids tronqués, les résultats inconnus et la taille effective par horizon. Valider les écarts par rééchantillonnage apparié au niveau véhicule. Interrompre l’estimation lorsque le support de censure est insuffisant. La règle de sélection, avant un nouveau fit, exige une amélioration conjointe de la perte et du Brier face à la référence et un contrôle des courbes de calibration. Un gain de classement seul n’autorise aucun changement du statut.

## Vision industrielle

Le nouvel audit a authentifié l’archive Kaggle et décodé 234 fichiers, dont 225 contenus distincts. Deux contenus exacts apparaissent sous plusieurs libellés. La comparaison par hachage différentiel de 64 bits au seuil de six bits n’a retrouvé aucune paire additionnelle. Ce contrôle pixel ne remplace pas le regroupement par similarité de scènes qui identifie six groupes, sans groupe partagé selon le manifeste du modèle. Les classes viennent des dossiers, sans expertise des étiquettes. Aucune image n’est appariée à AI4I ou SCANIA.

La [validation vision existante](../modeling/vision_defects.md) donne 0,439 d’exactitude à cinq classes avant le filtre qualité. Dans l’application, trois images historiques portent un type de défaut et deux correspondent au dossier. La même étude signale des décisions sur des images hors domaine. Les modèles et critères de M5 sont inchangés. Un type visuel sert d’indice avec sa provenance et ses limites, sans inférer la cause physique.

Pour un prochain candidat, figer les groupes de scène et retirer les contradictions avant d’assigner les plis. Comparer une référence majoritaire, les propriétés de fichiers, les embeddings CLIP avec un classifieur linéaire régularisé et une règle d’anomalie avec abstention. Utiliser les plis internes pour fixer les seuils et mesurer les détections, faux positifs, décisions incertaines, taux de classement par classe, couverture par groupe et erreurs parmi les décisions couvertes. La comparaison doit améliorer l’AP et le compromis couverture/erreur à budget inchangé sur les mêmes groupes. Ne réutiliser la partition historique à des fins de sélection. Aucun nouvel entraînement, aucune image ajoutée ou requalifiée, et aucun transfert cloud n’a été effectué dans ce lot.
