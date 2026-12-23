# Model cards

Four local packages. `configs/model_registry.json` pins each SHA-256, and the application refuses a file that differs. Results are in the [evaluation report](evaluation_report.md).

## AI4I failure modes

| | |
| --- | --- |
| Package | `ai4i_modes_v1/20261222T154032Z`, `6d1af42c7a746a3a71ddd7885603ac215ac7ddcd3b7a7648ca1b8d77fe229051` |
| Model | Five random forests per mode, on six readings and derived physical features |
| Training data | AI4I 2020 Train, 6,981 rows |
| Output | A score per mode, a threshold, and Predicted, Not predicted or Uncertain |
| Use | Teaching and research on simulated data |
| Do not use for | A real machine, a probability, a cause, or RNF |
| Explanation | Exact Shapley values over the five readings, and permutation importance in Validation. They describe the model, not a cause |
| Limits | HDF, PWF and OSF labels are formulas of the inputs. TWF F1 is 0.15. Validation has 6 to 23 failures per mode. Scores are not calibrated |

## Picture inspection

| | |
| --- | --- |
| Package | `vision_defects_v1/20261222T154905Z`, `3bde93202cbcfb7e52527dcb10387716b42e3f69e210831a682f60a66711181e` |
| Model | Pretrained CLIP ViT-B/32 image tower, then logistic regression |
| Training data | 153 Kaggle pictures, labelled by folder name |
| Output | Visible anomaly, no visible anomaly, inconclusive, poor quality or unrelated |
| Use | Optional visual hint beside the readings |
| Do not use for | Locating a defect, judging severity, or confirming a predicted failure mode |
| Limits | Picture rights and labels are unverified. Type accuracy is 44% to 46%. Part of the signal comes from how the collection was built, and some unrelated pictures get an answer. See [the model record](vision_defects.md) |

## SCANIA C1 risk score

| | |
| --- | --- |
| Package | `scania_c1_v1/20261222T153633Z`, `a2af707b36480f1f578df2a9508c1ce948b34e99460017559f51af3e63b13d37` |
| Model | Gradient boosting on the current and three previous readouts |
| Training data | 18,869 SCANIA vehicles |
| Output | A ranking score for a recorded repair within 48 anonymized steps |
| Use | Choosing which vehicles to review first, in a historical replay |
| Do not use for | A probability, a live vehicle, or a physical failure date |
| Limits | One flag in three is right at the threshold. 43 of 61 repairs are missed. The threshold has no operational approval |

## SCANIA survival, Cox PH and Weibull AFT

| | |
| --- | --- |
| Package | `scania_rul_random_landmark_v1/20261216T110204006015Z`, report `b25a7e5714287d06c18d66a39b257ca0315206d5211eb78acea26648fb7bf669` |
| Models | Two linear survival models, shown side by side |
| Training data | The same 18,869 vehicles, one readout each |
| Output | Repair estimates at 6, 12, 24 and 48 steps, survival curves, remaining-time quantiles |
| Use | Comparing vehicles and studying uncertainty |
| Do not use for | Setting a maintenance date |
| Limits | Not calibrated, 0 of 4 candidates accepted. Extreme sensor values make the estimates meaningless, and the application warns about them. Quantiles beyond 496 steps exceed any observed follow-up |

## What is not a model

- **The evidence comparison** uses fixed rules. It never averages the reading score and the picture score.
- **The recommendations** are reviewed sentences with a quotation and a page. No language model writes them.
- **Groq** is optional, needs an account and explicit consent, and is off by default.
