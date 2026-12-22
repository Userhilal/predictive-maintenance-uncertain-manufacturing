# Dataset usage and lineage

## Usage matrix

| Dataset | Industrial context | Source | Integrity | Actual usage | Model or module | Training or inference role | Evaluation restrictions | Evidence | Scientific limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AI4I 2020 | Manufacturing, simulated milling | [Mendeley 10.17632/5ww3zv87y7.1](https://data.mendeley.com/datasets/5ww3zv87y7/1) | CSV SHA-256 `dc6630cd9b1f…8a8e`, pinned split files | Failure-mode prediction, example rows | `src/manufacturing` | Train 6,981 rows, Validation 1,497 | Protected Test never opened | Package `6d1af42c…9051`, [acceptance](../acceptance/README.md) | Simulated. Three label types are formulas of the inputs. RNF has 1 Train and 0 Validation positives |
| Industrial machinery fault images | Manufacturing, web pictures | [Kaggle zara2099](https://www.kaggle.com/datasets/zara2099/industrial-machinery-fault-image-dataset) | Archive SHA-256 `d30ffdcdcda1…9b28` | Optional picture inspection, local catalog | `src/prediction/vision/defects.py` | 153 development pictures, 66 held out | Near-duplicates kept in one part | Package `3bde9320…181e`, [model record](../modeling/vision_defects.md) | Labels are folder names. Individual rights unverified. No link to AI4I |
| Manufacturing manuals | Drill bits, motors, maintenance practice | [NIST](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir77-1423.pdf), US DOE O&M Guide 3.0 chapters [5](https://www1.eere.energy.gov/femp/pdfs/OM_5.pdf), [6](https://www1.eere.energy.gov/femp/pdfs/OM_6.pdf), [9](https://www1.eere.energy.gov/femp/pdfs/OM_9.pdf) | SHA-256 per file in `configs/manufacturing_rag_sources.json` | Guidance and search | `src/rag/manufacturing.py` | Retrieval only | None | 592 passages, 25 quotations checked at startup | General equipment, not the AI4I machine. Published 1978 and 2010 |
| SCANIA Component X, version 2 | Real truck fleet, anonymized | [Researchdata.se 10.5878/jvb5-d390](https://researchdata.se/en/catalogue/dataset/2024-34/2) | SHA-256 per file, below | C1 risk, survival, fleet replay | `src/fleet.py`, `src/prediction/scania` | Fit on 18,869 vehicles, holdout 4,681 | Official Test not used for evaluation | Packages `a2af707b…3d37` and `b25a7e57…f669` | Target is a recorded repair. Sensors and time are anonymized |
| SCANIA papers | Method of the SCANIA dataset | Two official version 2 PDFs | SHA-256 in `configs/scania_rag_sources.json` | Document assistant | `src/rag/scania.py` | Retrieval only | None | [RAG protocol](../rag/multimodal-rag-protocol.md) | Describes the dataset, not repair instructions |

## Lineage

| What the user sees | Model | Training data | Evaluation data | Threshold set on |
| --- | --- | --- | --- | --- |
| Failure modes TWF, HDF, PWF, OSF | Five random forests per mode | AI4I Train | AI4I Validation | Train folds |
| RNF "Not supported" | None | None | None | None |
| Picture result | CLIP image tower (pretrained) with logistic regression | 153 Kaggle pictures | 66 Kaggle pictures | Development folds |
| Evidence state | Fixed rules | None | Unit tests | None |
| Guidance | Reviewed quotations | None | Quotation check at startup | None |
| SCANIA risk score | C1 boosting | `train_fit` vehicles | `internal_holdout` vehicles | 2,383 holdout vehicles, without labels |
| Review rule precision and recall | Same | Same | The other 2,298 holdout vehicles | Same |
| Survival and remaining time | Cox PH, Weibull AFT | `train_fit` vehicles, one readout each | `internal_holdout` vehicles | None |

The 2,298 vehicles shown in the application are the ones used to measure the review rule. They took no part in fitting or in setting its threshold.

## SCANIA nine files

**Checked against the publisher on 2026-12-22.** The [dataset page](https://researchdata.se/en/catalogue/dataset/2024-34/2) now lists a SHA-256 for each file. All nine local CSV files and both PDFs have the published value. Earlier notes that call the publisher's checksums unverified are superseded by this check.

All nine files are present in the owner's local copy. The project specification lists `test_tte.csv`. The published version 2 delivery holds `test_labels.csv` instead.

"In this release" means the fleet replay, C1 and survival models. Label files marked "hashed only" were not read during this work.

| File | Bytes | Columns | SHA-256 | Use in this release | Restriction |
| --- | ---: | ---: | --- | --- | --- |
| `train_operational_readouts.csv` | 1,219,209,878 | 107 | `e01cb0bd87dfab4c9dbad215d51d81282fc0d413be96d6f819ea872fb7a3c715` | C1, survival, fleet history | Split by vehicle |
| `train_tte.csv` | 345,412 | 3 | `d8c2379ed7c95a575dd869730b2b3b96d660317f49e57de300518ff3b08d53a5` | Outcomes for C1 and survival, through the original manifest | Never shown in the application |
| `train_specifications.csv` | 1,081,118 | 9 | `47cc9a67aee19d5e2ee8620fe8e467490b2125bacc7787ce781ce9f3c1f0c38f` | Displayed with the vehicle | Not a model input |
| `validation_operational_readouts.csv` | 215,593,159 | 107 | `1e1597eec866588c2ad95eb923555ad719c64b3697d9140f9cec6809349809af` | None. Used by the earlier [calibration study](../modeling/scania_one_shot_release_gates.md) | No further tuning |
| `validation_specifications.csv` | 231,765 | 9 | `a31e832846538dd7a1829108b69420d9377dcd05d6446d8ac1270a974fc58ae2` | None | None |
| `validation_labels.csv` | 38,742 | Not read | `ad876c95c3696f4cfca2d76212ad6bb3cac6b2d2950a4aeaf218ee8b1548d08c` | None. Hashed only. Used by the earlier calibration study | No further tuning |
| `test_operational_readouts.csv` | 214,897,259 | 107 | `81f2709cd339e0ff561f5fd3188d7f431680e32400bd788814880d7759615ba1` | None. Header read | Locked until release approval |
| `test_specifications.csv` | 231,658 | 9 | `40ac8a111f6d5b416107ec1786f639766ecf1293a1c9c0c0dbf24f14c1c5d0e7` | None. Header read | Locked until release approval |
| `test_labels.csv` | 38,682 | Not read | `60f923051d4ba1bef4c81166cf9e8ca01daf3b7a29c73016c6f48a23dcfa0223` | None. Hashed only | Locked until release approval |

## Matwi exclusion

Matwi is outside the retained scope. No model, page or report uses it. Adding it would increase the number of datasets without a link to AI4I machines or SCANIA vehicles. Earlier exploratory files that mention it are kept as history. Reopening this needs a written scientific justification.
