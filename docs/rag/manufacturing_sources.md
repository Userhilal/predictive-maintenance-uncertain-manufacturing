# Manuels industriels : provenance, droits et citations

Vérifié le 2026-12-22 sur le poste d'Asmaa, avec son accord pour le téléchargement. Les PDF et leur index restent dans `data/`,
hors de Git. Liste contrôlée par le code : [`manufacturing_rag_sources.json`](../../configs/manufacturing_rag_sources.json).

## Provenance

| Fichier | Document | Éditeur | Pages | Octets | SHA-256 |
|---|---|---|---:|---:|---|
| [`nbsir77-1423.pdf`](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir77-1423.pdf) | Étude expérimentale de l'usure d'un foret, février 1978 | National Bureau of Standards, aujourd'hui NIST | 28 | 1 457 737 | ccf4460ec0f5b6e0dddbad270fec96b9724c4ac52187edda3f437b42b2ac1779 |
| [`OM_5.pdf`](https://www1.eere.energy.gov/femp/pdfs/OM_5.pdf) | O&M Best Practices Guide 3.0, chapitre 5, août 2010 | US Department of Energy, FEMP | 9 | 485 426 | 9d4c3c2675e0613b64f9774e460166c5fcf71db5634b4539d0238041e750fc68 |
| [`OM_6.pdf`](https://www1.eere.energy.gov/femp/pdfs/OM_6.pdf) | Même guide, chapitre 6 | US Department of Energy, FEMP | 35 | 1 368 176 | a89e14238312418f88b8c478811958e216f5181c294b7d0751f2799be0dabaf8 |
| [`OM_9.pdf`](https://www1.eere.energy.gov/femp/pdfs/OM_9.pdf) | Même guide, chapitre 9 | US Department of Energy, FEMP | 161 | 3 241 558 | a05f87c37eff07623b6f1bb05b9936c5ec8795fcfaeefa0ee97217f24afc98fc |

Les quatre fichiers viennent des sites officiels et correspondent aux tailles et empreintes fixées par Hind. Le nom du premier
dit 77-1423, sa couverture dit 78-1423 : c'est le même document.

## Droits

| Source | Ce qui est établi | Ce qui reste limité |
|---|---|---|
| NIST | La page 3 du rapport le déclare hors droit d'auteur. La [politique du NIST](https://www.nist.gov/open/copyright-fair-use-and-licensing-statements-srd-data-software-and-technical-series-publications) autorise la réimpression avec la mention « Republished courtesy of the National Institute of Standards and Technology. » | Droits réservés hors des États-Unis, d'où la mention à garder |
| Department of Energy | Sa [politique web](https://www.energy.gov/web-policies) place l'information publique dans le domaine public et demande de citer la source | Les chapitres 5 et 9 contiennent des figures de tiers, reproduites avec leur permission. **Ne jamais republier ces figures** |

Non confirmé : les pages de présentation du guide ne répondent plus (erreur 404), donc aucune licence propre au guide n'a été
trouvée. Ceci est une lecture des textes publiés, pas un avis juridique.

Usage retenu, le plus prudent : index local, citations courtes avec titre et page, aucun PDF dans Git, aucun envoi à un service
externe (`remote_processing_allowed: false`).

## Citations

| Contrôle | Résultat |
|---|---|
| Phrases de recommandation retrouvées mot pour mot sur leur page | 25 sur 25, revérifié à chaque démarrage |
| Longueur maximale d'une citation | 23 mots |
| Pages citées par les recommandations | 10 pages, sans mention de figure ou de texte d'un tiers |
| Extraits de recherche retrouvés sur la page annoncée | 225 sur 225, sur les quatre jeux de questions |

Les résultats de recherche, dont deux questions françaises sans réponse, sont dans le
[rapport d'évaluation](../modeling/evaluation_report.md#5-manufacturing-documents). Les manuels parlent de forets et de moteurs
électriques, AI4I d'un fraisage simulé : **le manuel du constructeur reste prioritaire**.

## Reconstruire l'index

```powershell
rag_env\.venv\Scripts\python.exe -B -m scripts.build_manufacturing_rag --download
```

Le site du NIST peut refuser ce programme (erreur 403). La commande donne alors l'adresse à ouvrir dans un navigateur et le
dossier où ranger le PDF. Le fichier est contrôlé par son SHA-256 avant usage.
