# Picture anomaly model

Package `vision_defects_v1/20261222T154905Z`, SHA-256 `3bde93202cbcfb7e52527dcb10387716b42e3f69e210831a682f60a66711181e`. Research use only.

## Scope change to review

[The earlier vision record](vision_v1_v8.md) kept the Kaggle pictures out of CLIP because label truth and individual reuse rights are unresolved. The project specification later asked for a visual model on this collection. This model therefore uses the pictures locally. The two problems remain: labels are still folder names, and rights are still unverified. Pictures, embeddings and weights are not committed or sent anywhere. The project owner should confirm this use.

## Method

- 234 files, 225 distinct, 219 used. Pictures found in contradictory folders are excluded.
- 153 development and 66 held-out pictures. Six near-duplicate groups each stay in one part.
- Pretrained CLIP ViT-B/32 image tower run in NumPy, then logistic regression. On six pictures the NumPy tower matched PyTorch with a largest difference of 1.24e-6. A later speed change moved embeddings by at most 4e-7 on 12 pictures, and all 66 held-out results stayed the same.
- Two cuts on the anomaly score, set on development folds: at most 10% of normal pictures flagged and 10% of anomalies cleared. Between them the result is inconclusive.

## Results on the 66 held-out pictures

| Measure | Result | Reference |
| --- | --- | --- |
| Five-class accuracy | 0.439 | 0.212 for the majority class |
| Five-class macro F1 | 0.428 | |
| Anomalies flagged | 49 of 53 (95% CI 82% to 97%) | |
| Normal pictures cleared | 10 of 13 (95% CI 42% to 87%) | |
| Defect type shown | 4 of 66, 3 of them right | |

These rows measure the classifier before the quality gate. In the full application, three of the 66 pictures are refused for poor quality, one is inconclusive and 62 get an answer, of which 56 are right. A type is shown for 3, and 2 match the folder. Per-class results are in [the evaluation report](evaluation_report.md#2-pictures). The exact counts by folder are in [the acceptance record](../acceptance/platform_acceptance.json).

## Limits

- The two-cut anomaly rule replaced a single rule after a first look at the held-out part. The classifier, split and regularization did not change, but the anomaly results are not a fully untouched test.
- With 13 normal held-out pictures, the false alarm rate is very uncertain.
- The type is too unreliable to support a failure mode. No held-out picture was labelled Crack with enough confidence, so acceptance scenario M5 was not observed.
- The sensitivity grid hides 16 areas in turn. It is not a localization.
