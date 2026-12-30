# Scientific evaluation report

Every number comes from a committed evidence file, produced by code in this repository on real data. The same tables appear in the application, in Administration, tab « Évaluation ».

| Evidence | Produced by |
| --- | --- |
| [ai4i_modes_summary.json](ai4i_modes_summary.json) | `python -m src.manufacturing.compare_modes` |
| [scania_holdout_evaluation.json](scania_holdout_evaluation.json) | `python -m src.prediction.scania.holdout_evaluation` |
| [manufacturing_rag_evaluation.json](manufacturing_rag_evaluation.json) | `python -m scripts.evaluate_manufacturing_rag` |
| [platform_acceptance.json](../acceptance/platform_acceptance.json) | `python -m scripts.run_acceptance` |
| [ai4i_importance.json](ai4i_importance.json) | `python -m scripts.describe_ai4i_model` |
| [ai4i_twf_audit.json](ai4i_twf_audit.json) | `python -m scripts.audit_ai4i_wear_failure` |
| Validation and picture metrics | Stored in the SHA-256-pinned model packages, see [model cards](model_cards.md) |

## What the results support

- **AI4I.** The model recovers three failure types that the dataset defines by formula. It does not predict tool wear failures reliably, and it has no model for random failures.
- **Pictures.** The model separates damaged from normal parts moderately well. It cannot name the defect type reliably.
- **SCANIA risk score.** It ranks vehicles clearly better than age alone. At the review threshold, two flags in three are still false.
- **SCANIA survival.** Ranking is useful. Probabilities are not calibrated, and the gain in likelihood over a curve without sensors is not established.
- **Nothing here proves industrial performance.**

The AI4I machines, the Kaggle pictures and the SCANIA trucks share no identifier, date or equipment. The three evaluations are therefore separate, and no combined accuracy exists.

## 1. AI4I failure modes

### Data

The source has 10,000 rows. The Stage 4 policy excluded 27 rows whose general failure flag disagrees with their mode flags, which leaves 9,973: Train 6,981, Validation 1,497 and a protected Test of 1,495 that was never opened. No value is missing in Train or Validation.

| Mode | Train failures | Validation failures |
| --- | ---: | ---: |
| TWF, tool wear | 32 | 6 |
| HDF, heat dissipation | 75 | 23 |
| PWF, power | 75 | 11 |
| OSF, overstrain | 68 | 15 |
| RNF, random | 1 | 0 |

In Train, 212 rows have one failure mode, 18 have two and 1 has three. In Validation, 45 have one and 5 have two.

### Model comparison

Sixteen settings were listed before the run and scored on 5 Train folds. The rule was to replace the served model only for a gain whose 95% interval stays above zero. The served model came first, so it was kept.

| Model | Mean AP | TWF | HDF | PWF | OSF |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Random forest, physical features (served)** | **0.762** | 0.073 | 0.982 | 0.993 | 0.999 |
| Balanced boosting, physical | 0.758 | 0.079 | 0.993 | 0.964 | 0.998 |
| Boosting, physical | 0.757 | 0.058 | 1.000 | 0.979 | 0.993 |
| Balanced random forest, physical | 0.750 | 0.065 | 0.944 | 0.996 | 0.993 |
| Balanced boosting, raw readings | 0.714 | 0.066 | 0.954 | 0.905 | 0.930 |
| Extra trees, physical | 0.705 | 0.050 | 0.852 | 0.935 | 0.983 |
| Logistic regression, physical | 0.665 | 0.138 | 0.696 | 0.848 | 0.976 |
| Random forest, raw readings | 0.651 | 0.056 | 0.814 | 0.803 | 0.930 |
| Balanced logistic regression, raw readings | 0.641 | **0.150** | 0.720 | 0.743 | 0.949 |

The other seven settings scored between 0.570 and 0.703 and are in the evidence file. The first three are close, and no test shows that the served model beats the second. For TWF, every setting is weak.

Two baselines matter more than the comparison. The published dataset formulas reach F1 1.00 on HDF, PWF and OSF. Predicting "no failure" everywhere reaches F1 0 but still gets 96.7% of Validation rows exactly right.

### Validation, 1,497 rows

| Mode | Precision | Recall | F1 | AP | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| TWF | 0.10 (0.03 to 0.30) | 0.33 (0.10 to 0.70) | 0.15 | 0.11 | 0.967 |
| HDF | 0.88 (0.71 to 0.96) | 1.00 (0.86 to 1.00) | 0.94 | 0.99 | 1.00 |
| PWF | 1.00 (0.74 to 1.00) | 1.00 (0.74 to 1.00) | 1.00 | 1.00 | 1.00 |
| OSF | 1.00 (0.80 to 1.00) | 1.00 (0.80 to 1.00) | 1.00 | 1.00 | 1.00 |

| Global measure | Result |
| --- | ---: |
| Macro F1, four modes | 0.773 |
| Micro F1 | 0.803 |
| Hamming loss | 0.0042 |
| Rows exactly right | 98.3%, against 96.7% for "no failure" |
| Failed rows exactly right | 86%, of 50 |

TWF shows why ROC-AUC alone misleads: 0.967, with nine false alarms out of ten.

**Why TWF fails.** In Train, every TWF row has a wear of 198 minutes or more, but only 5.1% of the 623 rows in that range fail. There, no other reading separates the failed tools: their ROC-AUC is between 0.45 and 0.53 in Train. In Validation, ordering the rows by wear alone gives an average precision of 0.112, against 0.105 for the served model. The limit is in the data, not in the threshold.

### Abstention

These metrics use the plain threshold. The application adds a second check: a mode is Uncertain when the five fold models disagree about the threshold. In Validation this concerns 34 rows for TWF, one for HDF, one for PWF and none for OSF. This is why the application gets 3 of the 5 multi-failure rows exactly right, and the plain threshold 2.

Outside the Train range of any reading, every mode abstains.

### Explanations

**One result.** The application shows the exact Shapley value of each of the five readings, against a machine at the Train medians with the same product type. Five readings make only 32 combinations, so they are all computed: no sampling and no SHAP package. The five values add up to the difference between the two scores.

**The whole model.** Loss of average precision when one reading is shuffled in Validation, 20 repetitions, mean and standard deviation:

| Reading | TWF | HDF | PWF | OSF |
| --- | ---: | ---: | ---: | ---: |
| Air temperature | −0.01 ± 0.04 | **0.91 ± 0.03** | 0 | 0 |
| Process temperature | −0.03 ± 0.05 | **0.59 ± 0.08** | 0 | 0 |
| Rotational speed | 0.00 ± 0.02 | **0.70 ± 0.06** | **0.54 ± 0.02** | 0 |
| Torque | 0.00 ± 0.05 | 0.00 ± 0.01 | **0.99 ± 0.01** | **0.93 ± 0.05** |
| Tool wear | 0.10 ± 0.01 | 0.00 ± 0.00 | 0 | **0.89 ± 0.06** |

Each failure uses the readings of its published formula, as expected. These figures describe the model, not the cause of a failure.

**What-if.** The simulation page calls the same model twice and shows both results. It abstains outside the training range, records nothing, and does not prove that a setting avoids a failure.

## 2. Pictures

66 held-out pictures, never used for training. Labels are Kaggle folder names, and no expert has checked them.

| Class | Pictures | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: |
| Crack | 14 | 0.41 | 0.64 | 0.50 |
| Misalignment | 14 | 0.63 | 0.36 | 0.45 |
| Normal | 13 | 0.69 | 0.69 | 0.69 |
| Surface defects | 13 | 0.33 | 0.31 | 0.32 |
| Wear | 12 | 0.18 | 0.17 | 0.17 |

Five-class accuracy is 0.439 (0.326 to 0.559), against 0.212 for the most frequent class. Macro F1 is 0.428.

Rows are the folder, columns the prediction:

| | Crack | Misalignment | Normal | Surface defects | Wear |
| --- | ---: | ---: | ---: | ---: | ---: |
| Crack | 9 | 0 | 0 | 3 | 2 |
| Misalignment | 2 | 5 | 2 | 0 | 5 |
| Normal | 1 | 3 | 9 | 0 | 0 |
| Surface defects | 6 | 0 | 1 | 4 | 2 |
| Wear | 4 | 0 | 1 | 5 | 2 |

### In the application, with its refusals

| Step | Result |
| --- | --- |
| Refused for poor quality | 3 of 66 |
| Refused as unrelated | 0 of 66 |
| Inconclusive | 1 of 66 |
| Answered "anomaly" or "no anomaly" | 62 of 66 (94%) |
| Right among those answers | 56 of 62 (90%): 47 anomalies and 9 normal parts |
| Defect type shown | 3 of 66, 2 matching the folder |

Most of these pictures show damage, so 90% must be read with the 3 false alarms on 12 normal parts.

### Repeated validation

The training procedure was repeated on all 219 pictures, ten times five parts, with near-duplicates kept together. Five-class accuracy is 0.457 (0.399 to 0.514). Anomalies are flagged in 87% of cases (81% to 91%) and normal parts cleared in 81% (70% to 90%).

- **File properties alone reach 0.326**, so part of the signal comes from how the collection was built. The model adds 0.13 (0.07 to 0.19).
- **Unrelated pictures are not always refused.** Six of 53 got an answer, all of them desktop wallpapers. 31 of the 47 refusals were for poor quality only.
- **Mild edits rarely reverse an answer**: at most 2 of 66 pictures for each edit.

Method and full table: [the picture model record](vision_defects.md#repeated-validation).

## 3. SCANIA risk score, C1

4,681 vehicles held out of training. The score targets a recorded repair within 48 anonymized steps. Each vehicle counts once, and intervals come from resampling vehicles.

| Score | Average precision | ROC-AUC |
| --- | ---: | ---: |
| C1 | 0.157 (0.132 to 0.190) | 0.846 (0.822 to 0.868) |
| Vehicle age only | 0.058 (0.052 to 0.065) | 0.756 (0.735 to 0.777) |
| No information | 0.026 | 0.5 |

The gain in average precision over age alone is between 0.077 and 0.130.

### Review workload

One readout per vehicle, 120 known repairs.

| Share reviewed | Vehicles | Outcome unknown | Repairs found | Precision | Found by age alone |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 47 | 21 | 14 (11.7%) | 0.54 | 1 |
| 2% | 94 | 42 | 21 (17.5%) | 0.40 | 1 |
| 5% | 235 | 107 | 31 (25.8%) | 0.24 | 4 |
| 10% | 469 | 201 | 47 (39.2%) | 0.18 | 18 |
| 20% | 937 | 352 | 71 (59.2%) | 0.12 | 41 |

Some vehicles left the study before 48 steps, so their outcome is unknown. They count as workload and are left out of precision.

The application uses a fixed threshold of 0.1140, set without labels on 2,383 of these vehicles. On the other 2,298 vehicles, 18 of 54 flags with a known outcome were right, and 18 of 61 repairs were found. This threshold is an academic proposal, not an approved operating rule.

## 4. SCANIA survival models

Same 4,681 vehicles, 441 recorded repairs, one readout each.

| Model | C-index | Integrated Brier | Grouped negative log likelihood |
| --- | ---: | ---: | ---: |
| Cox PH | 0.747 (0.723 to 0.771) | 0.0588 | 0.4509 |
| Weibull AFT | 0.748 (0.725 to 0.773) | 0.0588 | 0.4513 |
| Kaplan-Meier, no sensors | 0.5 | 0.0627 | 0.4643 |

The likelihood gain over Kaplan-Meier has an interval of −0.002 to 0.023. It contains zero, so the gain is not established.

Cox PH by horizon:

| Steps | Dynamic AUC | Mean predicted | Observed | Highest-risk fifth, predicted | Observed |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 24 | 0.836 | 1.6% | 1.5% | 3.5% | 5.6% |
| 48 | 0.808 | 3.4% | 3.1% | 7.2% | 10.3% |
| 96 | 0.793 | 7.4% | 5.9% | 15.4% | 17.5% |
| 150 | 0.752 | 12.8% | 10.4% | 25.5% | 26.5% |

Averages look close, but the highest-risk vehicles are underestimated at short horizons. The earlier [calibration study](scania_one_shot_release_gates.md) accepted **0 of 4** candidates. That result stands, and the official Test stays locked.

**Known failure.** Both models are linear in the sensors, so extreme readings push them far outside anything seen. One held-out vehicle makes the exact Weibull likelihood explode to 2.2e26. Without the 125 vehicles that have an input beyond 10 standard deviations, it is 0.748. The application marks such estimates as extrapolated and does not headline them.

## 5. Manufacturing documents

The search was first tested on 35 development questions. It answered five of ten unrelated questions, so the refusal rule was tightened. A second set of 22 questions was then written before its only use for measurement.

| Set | Expected page first | In the first five | Unrelated questions refused | Excerpts found on the cited page |
| --- | ---: | ---: | ---: | ---: |
| Development, 25 + 10 | 88% | 96% | 9 of 10 | 94 of 94 |
| Fresh, 12 + 10 | 83% | 100% | 10 of 10 | 48 of 48 |

All 25 guidance quotations are on their cited page, which startup checks each time. The questions were written by the developer, not by maintenance experts, and the sets are small.

**French questions.** The manuals are in English and no translation model is installed. At the time of this measure, the search used a vocabulary written by hand (since extended to 73 expressions and 547 words, see the [final audit](../finalisation/AUDIT_AGENT_RAG_GROQ.md)): 39 expressions and 317 words, each with its English equivalents. A French word that it does not know counts twice in the refusal rule, and the page names it.

Each set was committed before it was measured. The first four then helped to correct the vocabulary, so their figures are flattering.

| French set | Expected page first, before | After | In the first five, before | After | Off-topic refused, after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 10 of 10 | 8 of 10 | 10 of 10 | 10 of 10 | 6 of 6 |
| Second, seen later | 9 of 12 | 10 of 12 | 10 of 12 | 12 of 12 | 7 of 8 |
| Third, seen later | 1 of 13 | 11 of 13 | 1 of 13 | 13 of 13 | 6 of 8 |
| Fourth, seen later | 2 of 10 | 7 of 10 | 2 of 10 | 9 of 10 | 6 of 6 |
| **Last, never seen** | **2 of 10** | **2 of 10** | **2 of 10** | **2 of 10** | **6 of 6** |

**The last line is the one to quote.** On new questions the work brought no gain: a vocabulary written by hand does not generalise. In eight of ten cases the page gives no answer, names the unknown words and suggests English. Two remedies exist and both need an agreement: a multilingual embedding model, or a translation step with a free remote language model. Evidence: [English sets](manufacturing_rag_evaluation.json), [French sets](manufacturing_rag_evaluation_fr.json).

## 6. Negative results kept

- TWF prediction is weak with every model tried.
- RNF has one Train example and cannot be modelled.
- Five-class picture accuracy is 44%, and Wear is close to chance.
- No survival candidate passed the calibration gate.
- The likelihood gain of the survival models is not established.
- The stricter document search still answers one unrelated development question and refuses one valid one.
- The French vocabulary gives no gain on questions it has never seen.
- No held-out picture was labelled Crack with enough confidence, so acceptance scenario M5 was not observed.
