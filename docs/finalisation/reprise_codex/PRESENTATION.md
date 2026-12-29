# Support réel de soutenance

Statut : **COMPLETED**, fichier PowerPoint local de 12 diapositives, en français.

## Livrable

Fichier hors Git : `data/processed/reprise_codex/defense/output/Maintenance_Lab_Soutenance_v2.pptx`.

SHA-256 : `51b27ef345078c4f950912eb35dbf61bad1ddb3ddf212f592f6806af48bd90ef`.

La présentation contient des textes, quatre tableaux et des diagrammes éditables. Le masque partage les styles du corps et la numérotation native. Les notes orateur donnent les sources et les précautions de chaque diapositive. Auteurs : Hind HILAL et Asmaa El Rherari. Aucun encadrant ni date institutionnelle n'a été inventé.

## Routage et incident

La compétence `presentations:Presentations`, ses guides Style, Writing, Finalization, Artifact Sessions, Implementation et les références API nécessaires ont été lus. Le choix par défaut Spaces a été tenté : création et connexion réussies, mais les deux appels d'édition échouent immédiatement avec `This Node REPL service requires MXC in its execution environment`. La page `page_749b632f44a48191af86f167b40b2bbb` reste vide et **ne constitue pas le livrable**.

Le fallback PPTX local autorisé par la compétence a utilisé uniquement le moteur fourni `@oai/artifact-tool` 2.8.268. Aucune dépendance ajoutée, aucun service payant, aucune musique, aucune image privée ou Kaggle incluse ou téléversée. La couverture typographique sobre convient au contexte académique.

## Contenu et traçabilité

| Diapositive | Sujet | Preuve principale |
|---|---|---|
| 1 | Maintenance Lab et auteurs | Rapport scientifique existant et brief |
| 2 | Question de recherche et validation humaine | `docs/modeling/evaluation_report.md`, `decision_acceptance.json` |
| 3 | Trois sources indépendantes, AI4I simulé par ses auteurs | `docs/modeling/evaluation_report.md`, `model_cards.md` |
| 4 | Architecture locale et services | `artifact_inventory.json`, `windows_validation.json` |
| 5 | Performances documentées et limites | Rapport scientifique et fiches modèles existants |
| 6 | Explications, simulation, abstention et incertitude | Rapport scientifique, sections Abstention et Explanations |
| 7 | RAG exploratoire FR et EN | `rag_exploratory_v2.json` |
| 8 | Agent LangGraph et outils, LLM absent | `agent_tests.txt`, `decision_acceptance.json` |
| 9 | Parcours décisionnel et planning | `decision_acceptance.json` |
| 10 | Tests et recettes réels | `final_root_tests.txt`, `agent_tests.txt`, `mlops_tests.txt`, `browser_protocol_tests.txt`, recettes et interface |
| 11 | Démonstration et blocages du poste | `windows_validation.json`, inventaire, `interface_check_final.json` |
| 12 | Contributions et prochaines validations | Rapport scientifique et preuves de reprise |

Sauf chemins explicites, les preuves du tableau se trouvent dans le présent dossier. Le rapport interface source est `data/processed/reprise_codex/interface_final/interface_check.json`.

La diapositive 10 conserve le périmètre vérifié de **917 tests Python** : 829 racine + 78 agent + 10 MLflow. Les six nouveaux tests ciblés du lanceur, ajoutés ensuite, ne figurent pas dans ce total. Les dix tests Node sont séparés. Interface 26/26, décisions 17/17, acceptation 30/31 avec M5 non observé. Les notes précisent les cinq contrôles Windows délégués aux recettes.

Le RAG exploratoire conserve FR 1/6 et EN 6/6, MRR 0,1667 et 0,9167, huit refus corrects sur huit, douze citations exactes sur douze. Jeu rédigé par le développeur seul, sans indépendance externe ni annotation exhaustive. Aucun gain ML ni qualité RAG n'est revendiqué.

## Vérification du fichier final

Le finaliseur a vérifié structure, dimensions 16:9, 12 diapositives, quatre tableaux natifs, police Arial et tailles entières ou demi-points, titres et notes. Résultat : zéro erreur et zéro avertissement. Le moteur Artifact Tool a réimporté le fichier final et rendu les douze diapositives, toutes inspectées visuellement. Les notes réimportées conservent les indications et sources. Les titres en gras et listes natives des notes sont aussi contrôlés dans les parties XML.

Preuves locales hors Git : `.build/validation-v2.json`, `.build/reopen.log`, `.build/notes_checks.json`, `.build/final-preview/slide-1.png` à `slide-12.png`. L'ancienne révision locale reste conservée et ne doit pas être présentée comme version finale.

La présentation n'a pas été ouverte dans Microsoft PowerPoint : rendu natif et modification dans cette application restent à vérifier avant la soutenance. Les limites scientifiques demeurent visibles : calibration non validée, TWF faible, RNF sans modèle, vérité terrain des images non résolue, Test protégé fermé. Docker et Groq restent indisponibles sur ce poste. La release attend le choix de licence.
