# Audit scientifique, 2026-12-22

Cet audit relit les preuves du projet et recalcule ce qui peut l'être sans modèle ni entraînement. Aucun modèle, seuil ou
calibration n'a été modifié. Aucun fichier Test protégé n'a été ouvert.

```powershell
.venv\Scripts\python -m scripts.scientific_audit --archive data\raw\industrial_fault_images.zip --output data\processed\scientific_audit.json
```

Résultats bruts : [scientific_audit.json](scientific_audit.json). Résultats antérieurs : [evaluation_report.md](evaluation_report.md).

Un second script mesure les limites que chaque modèle ne peut pas dépasser, toujours sans entraînement :

```powershell
.venv\Scripts\python -m scripts.scientific_limits --archive data\raw\industrial_fault_images.zip
```

Résultats bruts : [scientific_limits.json](scientific_limits.json).

## Conclusions

1. **Les chiffres publiés sont cohérents.** Les comptes de Validation redonnent F1 macro 0,773, F1 micro 0,803 et perte de
   Hamming 0,0042, avec les mêmes intervalles.
2. **HDF, PWF et OSF ne prouvent pas une compétence industrielle.** Trois formules publiées par les auteurs du jeu atteignent
   F1 = 1 sur Train et sur Validation. Le modèle retrouve ces formules.
3. **TWF est limité par les données, pas par le réglage.** Un modèle parfait, qui connaîtrait la règle exacte du jeu,
   n'atteindrait qu'une AP de 0,147 et un F1 de 0,215 en simulation. Avec six cas, le modèle installé (F1 de 0,15) ne s'en distingue pas.
4. **La Validation AI4I est optimiste pour un usage réel.** 91 % de ses lignes ont une ligne voisine dans Train.
5. **Vision reste expérimentale** : étiquettes et droits non vérifiés, 13 pièces normales réservées seulement.
6. **SCANIA classe les véhicules mais n'annonce aucune probabilité utilisable** : 0 calibration acceptée sur 4.

Aucun statut n'a changé : G2 bloqué, Test officiel SCANIA verrouillé, calibration non validée, RNF non pris en charge.

## Ce qui a pu être vérifié sur ce poste

| Élément | Vérification | Résultat |
|---|---|---|
| Comptes, règles publiées, doublons AI4I | Recalcul depuis le CSV authentifié | Conforme |
| F1 macro et micro, Hamming | Recalcul arithmétique depuis les comptes publiés | Conforme |
| HGB et LSTM historiques | Lecture des `metrics.json` et `comparison.json` locaux | Conforme aux documents |
| Doublons et contradictions Kaggle | Recalcul depuis l'archive | 9 groupes identiques, dont 2 entre dossiers : conforme |
| Part de véhicules censurés | Recalcul depuis `train_tte.csv` | 90,4 %, 2 272 réparations |
| Prédictions des quatre modèles enregistrés | Paquets d'origine, inférence seule, sur Validation et exemples déjà ouverts | Diagnostic industriel : valeurs publiées retrouvées sur les 1 497 lignes, écart nul. Photo et flotte : [31 scénarios identiques](../acceptance/final/scenarios.json) |

## 1. AI4I multilabel

### Déséquilibre et taille des échantillons

| Mode | Positifs Train | Positifs Validation | Précision (IC 95 %) | Rappel (IC 95 %) | F1 |
|---|---:|---:|---|---|---:|
| TWF | 32 | 6 | 0,10 (0,03 à 0,30) | 0,33 (0,10 à 0,70) | 0,15 |
| HDF | 75 | 23 | 0,88 (0,71 à 0,96) | 1,00 (0,86 à 1,00) | 0,94 |
| PWF | 75 | 11 | 1,00 (0,74 à 1,00) | 1,00 (0,74 à 1,00) | 1,00 |
| OSF | 68 | 15 | 1,00 (0,80 à 1,00) | 1,00 (0,80 à 1,00) | 1,00 |
| RNF | 1 | 0 | — | — | — |

« 1,00 » sur 11 cas reste compatible avec un rappel réel de 74 %. Le F1 macro donne le même poids à 6 et à 23 cas.

La correspondance exacte de 98,3 % impressionne à tort : prédire « aucune panne » partout donne déjà 96,7 %. Sur les 50
lignes en panne, 86 % sont entièrement justes. L'AP et le F1 par mode sont les mesures à lire. La ROC-AUC de TWF, 0,967,
masque neuf fausses alertes sur dix.

### Fuite de données

Aucun identifiant ni vecteur de mesures n'est commun à Train et Validation. En revanche, le jeu est une séquence simulée et la
séparation est aléatoire par ligne. Deux lignes consécutives de Train ont une corrélation de 0,999 pour la température de
l'air et de 0,90 pour l'usure. 1 364 des 1 497 lignes de Validation ont une voisine directe dans Train. La Validation mesure
donc une interpolation dans une même simulation. Elle ne mesure ni une autre machine, ni une période future.

L'effet probable est faible pour HDF, PWF et OSF, qui dépendent de la ligne seule. Le mesurer demande une séparation par
blocs temporels, donc un nouvel entraînement.

### Pourquoi TWF échoue

La documentation du jeu tire au hasard le moment de la panne d'usure entre 200 et 240 minutes. Elle annonce 51 pannes TWF et
5 pannes RNF, alors que le fichier publié en contient 46 et 19. Le projet se fie au fichier et signale l'écart.

| Usure (min) | Lignes Train | Pannes TWF | Part |
|---|---:|---:|---:|
| Moins de 200 | 6 427 | 1 | 0,02 % |
| 200 à 210 | 283 | 14 | 4,9 % |
| 210 à 220 | 179 | 6 | 3,4 % |
| 220 à 230 | 64 | 5 | 7,8 % |
| 230 à 240 | 16 | 4 | 25 % |
| 240 et plus | 12 | 2 | 17 % |

- Au-delà de 200 minutes, seulement 31 outils sur 554 tombent en panne (5,6 %).
- Les autres mesures ne séparent pas ces 31 cas : l'écart ne dépasse pas 0,16 écart-type.
- La meilleure règle « alerte à partir d'une usure donnée » atteint F1 = 0,23 sur Train et 0,18 sur Validation. Le modèle
  installé atteint 0,15. Avec 6 cas, cette différence ne prouve rien, mais le modèle n'apporte pas de gain visible.
- Les 16 réglages comparés donnent une AP de 0,045 à 0,150.

**Le plafond est calculable.** Dans les lignes Train et Validation, 93 changements d'outil sont visibles. Les pannes TWF tombent
toutes sur la dernière ligne d'un outil : 36 fois sur 93 (39 %, IC 29 à 49 %), et jamais sur les 7 121 lignes intermédiaires. La
documentation du jeu l'explique : l'outil est changé à une usure tirée au hasard entre 200 et 240 minutes, et la panne est tirée
au sort (51 fois sur 120). Une simulation de cette règle sur 2 millions de lignes donne le score du meilleur modèle possible :

| | AP | F1 |
|---|---:|---:|
| Oracle qui connaît l'usure, l'usure précédente et la règle (simulation) | 0,147 | 0,215 |
| Meilleure règle d'usure, Train puis Validation | — | 0,23 puis 0,18 |
| Modèle installé, Validation | — | 0,15 |
| 16 réglages comparés | 0,045 à 0,150 | — |

Trois pannes sur 38 sortent de l'intervalle documenté (198, 246 et 253 minutes) : la simulation est donc proche des données, pas
identique. Sur un échantillon de la taille de la Validation, l'AP de cet oracle varie de 0,05 à 0,50. La Validation ne peut donc pas
départager deux modèles TWF. **Aucun réentraînement sur ce jeu ne rendra TWF fiable.**

Un F1 élevé sur TWF serait donc suspect : il indiquerait plutôt une fuite, par exemple la remise à zéro de l'usure à la ligne
suivante.

### RNF

Un seul cas dans Train, aucun dans Validation, et une cause indépendante des mesures par construction. Aucun modèle n'est
possible. L'interface et l'agent affichent « non pris en charge ».

- **Pourquoi un seul cas.** Le fichier publié contient 19 cas RNF. Pour 18 d'entre eux, l'indicateur général de panne vaut 0, ce
  qui contredit l'étiquette. Le projet les a mis en quarantaine avec 9 autres lignes incohérentes. Ils n'appartiennent à aucune partition.
- **Les réintégrer ne servirait à rien.** Comparées aux lignes sans RNF, les mesures des 19 cas ne s'écartent pas plus que le
  hasard : écart maximal de 0,51 écart-type, p = 0,11. Avec 19 cas, ce test ne détecterait qu'un effet fort.
- **Le plafond est le hasard.** La règle publiée est une chance de 0,1 % par pièce, sans lien avec les mesures. Un modèle parfait
  aurait donc une AP d'environ 0,001. Réunir 30 cas demanderait environ 30 000 lignes, sans créer de signal.
- **Ce qui aurait un sens** : des arrêts réels, avec leur cause écrite par un technicien. « Aléatoire » veut dire ici « tiré au
  sort par la simulation ». En usine, une panne sans cause connue demande une enquête, pas une classe.

### Abstention et stabilité

Cinq forêts par mode votent. Leur désaccord produit « Incertain » pour 34 lignes TWF, 1 HDF et 1 PWF en Validation. Hors du
domaine de Train, tous les modes s'abstiennent. L'abstention est bien placée : elle touche surtout le mode le plus faible.

## 2. Proposition de protocole pour TWF

**Statut : proposition. Rien n'a été lancé.** Tout entraînement exige l'accord écrit d'Asmaa et de Hind.

**Recommandation : ne pas réentraîner, et afficher une règle d'usure.** À partir de 200 minutes, 31 des 32 pannes Train sont
couvertes, pour 554 outils signalés sur 6 981 lignes. Le message utile est « outil dans la zone de remplacement », pas
« panne prédite ». C'est un choix d'affichage à valider ensemble, car il change ce que l'utilisateur voit.

Si une expérience est demandée pour des raisons académiques, elle doit suivre ce plan, fixé avant de commencer :

| Point | Règle |
|---|---|
| Question | Un modèle fait-il mieux que la seule usure pour TWF ? |
| Données | Train seulement. Validation lue une fois, à la fin. Test fermé |
| Unité | La vie d'un outil : lignes consécutives entre deux remises à zéro de l'usure |
| Séparation | Validation croisée répétée par vies d'outil, 10 × 5, plus une variante par blocs de temps |
| Variables interdites | Toute information sur la ligne suivante, l'identifiant ou l'étiquette générale de panne |
| Candidats, listés d'avance | Règle d'usure ; logistique sur l'usure ; logistique monotone sur usure et couple ; risque discret par vie d'outil |
| Mesure principale | AP, avec intervalle à 95 % par rééchantillonnage des vies d'outil |
| Critère de succès | Borne basse du gain d'AP sur la règle d'usure supérieure à 0 |
| Critère d'arrêt | Gain non démontré : garder le modèle actuel et publier le résultat négatif |
| Taille | 32 cas : un gain d'AP inférieur à environ 0,1 ne sera pas détectable. L'écrire avant de lancer |

Le résultat attendu est négatif, car l'étiquette est un tirage au hasard.

## 3. Vision

- **OpenCLIP d'origine** : banc de référence technique sur des images procédurales, sans vérité terrain. Aucun score de défaut.
- **Modèle de défauts** : 66 images réservées, exactitude à cinq classes 0,439 (0,326 à 0,559) contre 0,212 pour la classe
  majoritaire. Il sépare assez bien une pièce abîmée d'une pièce normale, mais ne nomme pas le défaut de façon fiable.
- **Validation répétée** : 0,457 (0,399 à 0,514), avec les quasi-doublons gardés dans le même groupe. Le protocole est correct.
- **Biais de collecte** : taille, format, netteté et lumière suffisent à atteindre 0,326 au lieu de 0,215. Le modèle ajoute
  0,13 (0,07 à 0,19). Une partie du signal vient donc de la constitution de la collection.
- **Doublons** : 234 fichiers, 225 distincts. Deux images identiques sont rangées dans deux dossiers différents, ce qui montre que les
  étiquettes contiennent des erreurs. Aucun quasi-doublon au niveau des pixels. Les six groupes déjà exclus par Hind viennent
  de la similarité CLIP, un critère différent et plus large.
- **Précision par classe** : le rappel des fissures est compris entre 24 et 46 %, celui de l'usure entre 14 et 35 %. Avec 40 à 47
  images par classe, ces intervalles ne peuvent pas se resserrer. Une marge de 10 points demande environ 97 images vérifiées par
  classe, une marge de 5 points environ 385.
- **Origine** : les 234 fichiers portent un simple numéro. Trois ont encore des métadonnées d'origine, dont une cite une agence
  d'images. L'absence de marque sur les autres ne prouve aucun droit.
- **Droits** : la page Kaggle déclare CC0, sur la seule foi de l'auteur du dépôt. Une image au moins porte une marque d'agence.

L'image reste une observation facultative. Une similarité visuelle ne prouve pas la cause d'une panne.

## 4. SCANIA

| Modèle | AP par véhicule | ROC-AUC | Brier |
|---|---:|---:|---:|
| Sans information | 0,026 | 0,500 | 0,0250 |
| HGB, relevé courant (S4) | 0,113 | 0,840 | 0,0265 |
| LSTM, 16 unités (S5) | 0,119 | 0,818 | 0,0238 |
| HGB, quatre relevés (S5), repris par C1 | 0,157 | 0,845 | 0,0232 |

- **C1 classe utilement.** Son AP dépasse celle de l'âge seul de 0,077 à 0,130. En revoyant 5 % des véhicules, on trouve 31
  réparations connues sur 120.
- **C1 n'est pas une probabilité.** Le HGB S4 a même un Brier moins bon que la prédiction constante, malgré une ROC-AUC de 0,84.
  Classer et chiffrer un risque sont deux compétences différentes.
- **Le LSTM n'est pas inférieur en général.** Il a été entraîné une seule époque sur ce poste. La comparaison vaut pour ce budget.
- **Une partie du score vient de l'âge.** La ROC-AUC est de 0,845 en général, mais de 0,747 (0,720 à 0,776) dans le tiers des relevés
  les plus âgés. L'âge seul donne 0,756. Le classement est stable entre les deux catégories de véhicules les plus fréquentes : 0,845 et 0,851.
- **Le score sous-estime les cas les plus à risque.** Dans le dixième le plus élevé, il vaut 0,123 en moyenne pour 0,151 (0,133 à
  0,172) réparations observées. Les relevés au devenir inconnu sont exclus, ce qui augmente la part observée. C'est un constat, pas une recalibration.
- **Une alerte rare par relevé devient fréquente par véhicule.** Un seuil qui signale 5 % des relevés touche au moins une fois 20 %
  des véhicules sans réparation connue. Il signale 53 % (48 à 58 %) des véhicules réparés dans leurs 48 derniers pas, avec une première
  alerte utile 42 pas avant la réparation en médiane. Pour 32 % des véhicules réparés, une alerte était aussi apparue plus tôt.
- **Censure** : 90,4 % des 23 550 véhicules n'ont aucune réparation enregistrée. Ils ne sont pas sains, leur suivi s'arrête.
  Les ignorer ou les compter comme négatifs fausserait les résultats. Les scripts les traitent à part.
- **Cox PH et Weibull AFT** : indice C de 0,747 et 0,748. Le gain de vraisemblance sur Kaplan-Meier a un intervalle qui contient zéro.
- **Calibration non validée.** En moyenne, Cox prédit 3,4 % à 48 pas pour 3,1 % observés. Pour le cinquième des véhicules les plus
  à risque, il prédit 7,2 % contre 10,3 % observés. **Quatre candidats comparés, aucun accepté.** Ce résultat reste visible dans
  l'application.
- **Extrapolation** : sur un véhicule aux capteurs extrêmes, la vraisemblance Weibull explose à 2,2 × 10²⁶. L'application signale
  ces cas et l'agent refuse alors d'annoncer une durée.
- **Interprétation** : la cible est une réparation enregistrée, en pas de temps anonymes. Ce n'est ni une panne physique, ni une
  durée de vie restante.

Chercher d'autres calibrateurs sur la même Validation, déjà lue plusieurs fois, ne serait pas une preuve. La suite exige un
protocole nouveau ou des données nouvelles.

## 5. Les incertitudes à ne pas confondre

| Notion | Ce qu'elle dit | Où elle apparaît | Ce qu'elle ne dit pas |
|---|---|---|---|
| Score | Un ordre entre des cas | Modes AI4I, C1, anomalie visuelle | Une fréquence attendue |
| Probabilité calibrée | Une fréquence observée sur des cas comparables | Modèle binaire H1, sur banc d'essai simulé seulement | Une fréquence en usine |
| Calibration | L'accord entre fréquence prédite et observée | Évaluation SCANIA, non validée | La qualité du classement |
| Incertitude prédictive | Le désaccord entre versions du modèle | « Incertain » pour les modes AI4I | Une erreur commune à toutes les versions |
| Hors distribution | Une entrée différente de l'entraînement | Abstention AI4I, avertissements SCANIA, images hors sujet | Que les autres entrées sont fiables |
| Intervalle de confiance | La précision d'une mesure sur un échantillon | Rapport d'évaluation | L'incertitude d'une prédiction isolée |
| Confiance documentaire | Des passages existent et sont exacts | Assistant, sources de l'agent | Que le conseil s'applique à l'équipement |
| Ambiguïté visuelle | L'image ne permet pas de trancher | « Image non concluante » | L'absence de défaut |

L'agent garde ces notions séparées. Chaque doute porte un type, et son niveau global suit une règle fixe, pas un calcul de
moyenne. Aucune probabilité combinée n'existe, car les trois jeux de données n'ont ni équipement, ni date, ni identifiant commun.

## 6. Améliorations possibles, par priorité

| Priorité | Action | Accord nécessaire |
|---|---|---|
| 1 | Restaurer les quatre paquets de Hind et rejouer l'acceptation | **Fait le 2026-12-22**, résultats identiques |
| 2 | Afficher la zone d'usure de 200 minutes à la place d'une « panne prédite » TWF | Asmaa et Hind |
| 3 | Mesurer AI4I avec une séparation par blocs de temps | Nouvel entraînement |
| 4 | Faire vérifier environ 100 images par classe (marge de 10 points) par une personne du métier, avec des droits clairs | Expert et ayants droit |
| 5 | Protocole SCANIA unique, tenant compte de la censure, sur Train seulement | Revue indépendante |
