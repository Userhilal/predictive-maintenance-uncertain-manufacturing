# Vision V1–V8 — Recherche visuelle locale et écart aux références

**vision-clip-reference-v0.1.0 · TECHNICAL_DEMO_ONLY**

Le composant compare une image à des rendus de contrôle. Il ne détermine ni l’état de santé d’un équipement ni sa durée de vie restante. La référence d’architecture est la description des deux workflows validés transmise par le responsable du PFA. Les associations TWF, HDF, PWF, OSF et RNF restent complémentaires et ne pilotent aucune décision visuelle.

## V1 — Provenance et périmètre

L’audit en lecture seule a vérifié les empreintes S1.2, les 20 index, les correspondances des 234 fichiers et les 55 décisions sémantiques antérieures. Archive [zara2099, Kaggle](https://www.kaggle.com/datasets/zara2099/industrial-machinery-fault-image-dataset), SHA-256 d30ffdcdcda1258ac95d89dd90539fe7ffd7b398e693ada652b4f63c073c9b28. Inventaire 9bb0d028888b9f0426350bc72824d1c9937792c7dc2d2c158dd7614fbb9c200f.

Les dossiers comptent 47 Crack, 53 Misalignment, 48 Normal condition, 43 Surface defects et 43 Wear. Les 234 images se décodent. Il reste 225 contenus distincts, neuf copies supplémentaires, deux groupes en contradiction entre dossiers et une paire candidate à la quasi-duplication après dédoublonnage exact (pHash DCT 64 bits, distance de Hamming ≤ 6). Le filtre perceptuel peut manquer des copies ou rapprocher deux scènes différentes.

La revue antérieure indique 135 apparences photographiques, 41 photos annotées ou composites, 37 supports incertains et 12 rendus ou illustrations. Sept fichiers ont un signalement de filigrane. Deux rapprochements de provenance sont visuels uniquement et 232 cas restent sans revue externe. Aucun droit individuel ni diagnostic n’est déduit de ces descriptions. Les 234 fichiers sont exclus de CLIP, du cache et du ZIP. La déclaration CC0 rapportée pour la collection ne résout pas la chaîne de droits. **BLOCKED_LABEL_TRUTH_AND_REUSE_RIGHTS** demeure en vigueur, y compris pour le dossier Normal.

[MVTec AD](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) fournit des images normales d’apprentissage, un jeu d’évaluation séparé et des annotations. Le téléchargement passe par un formulaire. La [licence CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) permet la recherche non commerciale avec attribution, indication des changements et partage des adaptations sous les mêmes conditions. Une utilisation commerciale nécessite une autorisation distincte. Aucun formulaire soumis, aucune donnée MVTec obtenue. Les fixtures originales du sprint sont limitées au contrôle logiciel et ne remplacent aucun fichier historique.

## V2–V3 — Modèle et embeddings

[OpenCLIP ViT-B/32 LAION](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K/tree/1a25a446712ba5ee05982a381eed697ef9b435cf), révision 1a25a446712ba5ee05982a381eed697ef9b435cf. La [fiche](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K) déclare MIT. Cette [licence](https://opensource.org/license/mit) permet notamment l’usage commercial des éléments couverts sous réserve de conserver les notices requises. Elle n’accorde pas de droits sur les images d’entrée. Les poids ne sont pas redistribués. La conversion Sentence Transformers présente en cache ne précisait pas sa propre licence. Une variante mobile aurait nécessité une seconde vérification de licence et de compatibilité sans nécessité après le pilote CPU.

Le fichier model.safetensors pèse 605 157 884 octets. SHA-256 74813fbcdc750f235c9784c367ca1394d2a5c25eb0aac92761752ac239db7cff. L’encodeur authentifie les octets et les deux configurations avant chargement strict de la tour visuelle et de la projection. Aucun code distant, entraînement, modèle texte ou appel à une API d’images. Les poids des autres tours ne sont pas utilisés. La recherche image-texte reste hors de cette version.

PNG/JPEG RGB ou gris, une seule image, 12 Mo et 12 mégapixels au maximum, côtés de 32 à 6 000 pixels, correction EXIF et conversion RGB. CLIPImageProcessor applique le redimensionnement bicubique, petit côté 224, recadrage central 224 × 224, mise à l’échelle et normalisation de la configuration authentifiée. Le recadrage peut masquer une zone périphérique. Sortie float32 de 512 composantes normalisées L2, sans métadonnées injectées. Lots de huit au plus. Le cache réutilisable identifie chaque rendu par son empreinte, son origine, son groupe, la révision du modèle, le processeur et son statut.

## V4–V6 — Protocole et résultats

Le protocole local est écrit avant l’encodage. Le générateur dessine des brides schématiques avec géométries, positions, contrastes et nombre de trous variables. Douze références à partir de la graine 0 et huit requêtes à partir de 1000, sans chevauchement exact ou perceptuel détecté. Une origine logicielle commune exclut toute prétention d’indépendance industrielle. Aucun jeu de réglage, aucune recherche de seuil et aucune classe d’anomalie. Les requêtes perturbées restent rattachées au même cas.

Le classement utilise le produit scalaire des vecteurs unitaires, départage stable par rang de banque et exclusion par SHA-256, groupe connu ou proximité perceptuelle. Le score vaut 1 moins le meilleur cosinus admissible. Il mesure l’écart au prototype le plus proche, entre 0 et 2. La meilleure similarité, la marge entre les deux premiers et la dispersion des trois premiers constituent des heuristiques sensibles à la diversité de la banque. Luminosité, contraste et variations verticales de gris décrivent l’image. Une faible résolution, un faible contraste ou une exposition extrême ajoutent un avertissement exploratoire. Fond, orientation, cadrage et distance peuvent changer le classement.

Le périmètre synthétique doit être déclaré explicitement par l’appelant. Il ne faut jamais l’attribuer à une photographie réelle. Sans ce périmètre ou sans référence admissible, la réponse est OUT_OF_REFERENCE_SCOPE et le score est nul au sens JSON (null). Toute comparaison admissible renvoie REVIEW_REQUIRED. NORMAL_LIKE et ANOMALY_SUSPECTED restent désactivés. Aucun softmax ni diagnostic causal. Sur les huit requêtes, score moyen 0,022271, marge moyenne 0,006004, revue 8/8, couverture automatique 0/8. Risque sélectif indéfini. AUROC, AP, métriques binaires et pertinence à K non estimables sans étiquettes ou jugements fiables.

| Scénario sur les huit requêtes | Variation absolue moyenne du meilleur cosinus | Premier voisin changé | Liste ordonnée des trois modifiée | Décisions modifiées |
|---|---:|---:|---:|---:|
| Luminosité × 1,2 | 0,002548 | 1 | 4 | 0 |
| Flou gaussien de rayon 2 px | 0,066333 | 7 | 8 | 0 |
| JPEG qualité 45 | 0,060483 | 2 | 8 | 0 |
| Masque gris 80 × 80 px | 0,064630 | 5 | 8 | 0 |

L’absence de changement de décision résulte de l’abstention systématique. Le flou déstabilise le classement. Sur la première requête, 16 inférences avec masques successifs sur grille 4 × 4 donnent une baisse de similarité de 0,01614 à 0,09167 à référence fixe. La carte indique une sensibilité à l’occlusion, sans localisation certifiée de défaut. Aucun scénario ne constitue une tolérance instrumentale.

Windows, Python 3.11.9, i5-6300U, deux threads PyTorch. Audit 4,98 s. Premier pilote de chargement 48,83 s. Exécution V2–V6 mesurée 60,31 s dont chargement 33,06 s, banque 3,35 s, encodage individuel 0,716 s. Pic de mémoire de travail 1 900 343 296 octets. Erreur maximale sur la norme 1,19 × 10⁻⁷, répétition individuelle identique et écart individuel/lot de 2,24 × 10⁻⁷ pour la première référence. Chronométrages descriptifs sur cette machine.

## V7–V8 — Reproduction locale et interface

Depuis la racine, installer uniquement l’environnement isolé. Le profil public comprend 16 tests logiciels sur fixtures. Le test local supplémentaire charge les poids réels. Les deux profils sont séparés. Les tests publics n’ont besoin ni du cache ni de PyTorch.

```powershell
uv run --locked --project vision_env --python 3.11.9 python -B -m pytest -q vision_env/public_checks.py
uv sync --locked --project vision_env --python 3.11.9 --group clip
$py = '.\vision_env\.venv\Scripts\python.exe'
$stamp = '20261215T173847Z'
$base = "data/processed/vision/$stamp"
$env:VISION_RUN = "$base/run_20261215T203032Z"
$env:VISION_PIN = 'f342777fc9e46eaad3a645c626843f4ad4a2c5437bb3bcafd3659b2830ff3fa3'
& $py -B -m pytest -q vision_env/integration_checks.py
& $py -B -m src.prediction.vision --demo --model "$base/model" --bank $env:VISION_RUN --pin $env:VISION_PIN
```

Pour un nouveau run propriétaire, choisir un identifiant UTC alphanumérique neuf. Récupérer par HTTPS les trois fichiers config.json, preprocessor_config.json et model.safetensors sous [la révision épinglée](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K/tree/1a25a446712ba5ee05982a381eed697ef9b435cf) dans data/processed/vision/IDENTIFIANT/model. Comparer les empreintes à PINS dans encoder.py. Exécuter successivement avec Python Vision les modules src.prediction.vision.audit et src.prediction.vision.experiment avec cet identifiant. L’audit suppose la présence locale des preuves historiques aux chemins S1.2. Conserver séparément le nom du run et le SHA du manifeste d’embeddings affiché. Le module src.prediction.vision.packaging prend l’identifiant, le nom du run et cette empreinte. Le ZIP local inclut les vecteurs des rendus et le verrou dédié, sans poids ni images. Vérifier le SHA externe avant toute extraction ou exécution. Le test du ZIP extrait en processus isolé sur cette machine a pris 42,39 s, écart de score nul et mêmes voisins pour la première requête.

Le constructeur Predictor(model_folder, bank_folder, bank_sha256, scope=None) se charge une fois. predict(image, top_k=3, explain=True) attend des octets et batch accepte une liste de un à huit éléments. Seules les fixtures peuvent utiliser scope="synthetic-flange-v1". La CLI lit un flux binaire en entrée standard hors démonstration. Les sorties JSON incluent modèle, contrat, score, voisins, différences de luminosité et contraste, incertitude, motifs de revue et durée. Respecter les droits et la confidentialité des métadonnées renvoyées.

Le bloc visual-evidence-v1 réserve empreinte, modalité, page, région, lien à un équipement, provenance, droits, statut OCR, texte, confiance et références. Le statut OCR est NOT_RUN. Page, région, équipement et texte restent inconnus. Indexation RAG et transmission interdites par défaut. Une intégration future devra vérifier droits et provenance, traiter les plaques et documents confidentiels, conserver les coordonnées OCR et citer les preuves. Aucune jointure automatique avec AI4I ou SCANIA. Le routage futur doit conserver la nature distincte de chaque sortie.

Les 16 tests publics et le test réel ont réussi localement en 44,11 s. Les 429 tests historiques ont réussi en une seule exécution avec trois avertissements SHAP. Les vérificateurs ont confirmé les 50 références AI4I, les 24 contrôles de portabilité SCANIA et les packages existants. Archive locale de 50 914 octets, SHA-256 86262b6597ca318c14d7380faf79c92f3bf87c0d8ef73b5513c090322e3095e3.

## Matrice de conformité aux deux workflows officiels

État des preuves techniques disponibles, sans attestation de conformité académique externe.

### PROJECT DEVELOPMENT WORKFLOW

| Étape officielle | Couverture et écart |
|---|---|
| 1. Benchmarking | Partiel. Comparaisons internes prédictives, contrôle technique Vision sans benchmark industriel. |
| 2. Planning | Partiel. Lots et protocoles définis, planning global à confirmer. |
| 3. Data Collection | Partiel. Sources historiques et inventaires disponibles, droits des photos et données d’entreprise à établir. |
| 4. Requirements & Architecture | Partiel. Contrats logiciels et périmètres décrits, validation de bout en bout à réaliser. |
| 5. AI Development | Partiel. AI4I et SCANIA internes, Vision technique. RUL et validations finales en attente. |
| 6. Multimodal RAG | À réaliser. Format de preuve réservé uniquement. |
| 7. Decision Support | À réaliser. Aucune politique de décision opérationnelle livrée. |
| 8. Integration & Testing | Partiel. Tests par composant et packages. Intégration système à réaliser. |

### System Functional Workflow

| Bloc officiel | Éléments disponibles et reste à traiter |
|---|---|
| A. Machine Operational Data | Séries et réparations SCANIA, benchmark AI4I. Historique complet de maintenance métier à intégrer. |
| B. Technical & Company Documents | Audit des images et documents de référence. OCR des images, plaques et PDF, coûts, contrats, politiques et inventaire à traiter. |
| C. Predictive AI | Prédiction et indicateurs d’incertitude internes, score visuel expérimental. **Remaining Useful Life estimation reste à traiter.** Le score SCANIA estime un risque de première réparation enregistrée sous 48 unités, sans estimation de durée restante. |
| D. Multimodal RAG | Aucun moteur lancé. OCR, LLM, guides techniques, alternatives de réparation/remplacement, informations d’entreprise et enrichissement par prédiction à réaliser. |
| E. Failure Impact Assessment | Perturbation de production, indisponibilité, criticité, conséquences économiques et propagation à réaliser. |
| F. Decision Routing | Routage selon impact, incertitude et contraintes opérationnelles à réaliser. La revue Vision est une abstention technique. |
| G. Maintenance Decision Support | Inspection, diagnostic, prévention et planification à réaliser. |
| H. Repair-or-Purchase Decision Support | Faisabilité, coût total, capacité d’achat, disponibilité, fiabilité attendue et risques à réaliser. |
| I. Explainable Decision Support Dashboard | Recommandations, preuves RAG, incertitude et synthèse d’impact à intégrer ultérieurement. |

Les statuts AI4I G2 BLOCKED_PENDING_REQUIRED_APPROVAL, SCANIA Test LOCKED, INTERNAL_SNAPSHOT_TEST_LOCKED et BLOCKED_TASK_TARGET_MISMATCH restent inchangés.
