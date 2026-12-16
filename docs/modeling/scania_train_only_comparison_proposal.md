# SCANIA 48-step train-only comparison proposal

**Review pending. No fitting or calibration change authorized.**

## Evidence and question

Use Researchdata.se Version 2 original training readouts and first-recorded-repair or censoring times. The [authenticated feasibility audit](scania_train_only_interval_feasibility.md) reconciled the original source hashes and vehicle-disjoint partitions. At 48 anonymized steps it observed 548 repairs and 4,007 early-censored outcomes in train fit, and 130 repairs and 1,000 early-censored outcomes in internal holdout. The smallest complete interval has 17 holdout events. The endpoint is recorded repair of the anonymized component.

Terminal training landmarks differ from the provider's random last readout. The original-row random-landmark sensitivity increased retrospective top-253 captures from 11 to 15 of 136 official validation events, while all four candidates failed the paired probability-quality gate. The existing evidence is compatible with a landmark distribution shift, sparse intervals or limited calibration skill. It does not isolate their effects. The proposed binary comparison asks whether a simple censor-aware risk model can outperform a no-feature reference at step 48 on original training vehicles.

## Proposed analysis to register before fitting

1. Reuse the authenticated landmark loader, fixed selection seed and disjoint train-fit/internal-holdout vehicle IDs. Keep the selected original row and remaining duration measured from the landmark. Use only information observed at or before the landmark. Fit preprocessing and missingness indicators on train fit. Freeze the feature contract and one regularization setting during review.
2. Use repair by horizon as the event, continued observation beyond the horizon as known event-free, and censoring at or before the horizon as unknown. Estimate the censoring survival function from original train fit, treating recorded repairs as right-censored observations of censoring time. Predeclare strata from observable landmark/history characteristics only if their risk sets support the strata. Report number at risk, minimum survival, weight quantiles, effective sample size and support by partition. Prespecify positivity and stability criteria with the reviewer. A marginal censoring model is a sensitivity analysis if conditional independence cannot be justified.
3. Compare one ridge logistic candidate with a constant-risk no-feature model, fitting both on the same train-fit sample and inverse censoring weights. Use weights based on censoring survival just before a recorded repair and at the 48-step horizon for known event-free vehicles. Unknown early-censored outcomes contribute to censoring estimation. They carry no binary event label.
4. Transfer the frozen preprocessing, candidate, comparator and censoring weights to internal holdout once. Report paired inverse-probability-weighted binary log loss and Brier score with vehicle-bootstrap confidence intervals, conditional on the frozen fits. Report calibration summaries and discrimination separately. Predeclare a weight-sensitivity analysis and show how much effective sample size changes. Treat discordant losses, insufficient support, and unstable weights as inconclusive.
5. Log software version, candidate specification, date, random seeds, source hashes and partition hashes. Publish aggregate estimates and limitations only. Keep the official validation and Official Test files unopened in this comparison.

This research comparison would address binary risk at a single published horizon. It would not replace the existing five-interval joint loss gate or establish transport to the publisher's validation sampling. Review the protocol and censoring assumptions before fitting. The prior release decision and independent approval requirements remain in force. [One-shot release policy](scania_one_shot_release_gates.md)

## Reproduction gate

The [runner](../../scripts/scania_train_only_comparison.py) implements the original-landmark, 48-step ridge versus no-feature comparison. It uses a marginal train-fit Kaplan–Meier censoring curve with left-limit weights for repairs and horizon weights for known event-free observations. Unknown early-censored outcomes contribute to censoring fit only. The runner reports Hájek-normalized proper losses, paired vehicle bootstrap intervals conditional on the fitted models, calibration summaries, discrimination, positivity and effective sample size. A cap sensitivity applies to the internal-holdout weights only.

The draft implementation fixes the seed to 20261217, ridge C to 1 and paired replicates to 2,000. An independent reviewer must approve those choices and the proposed marginal censoring assumption. The separate approval JSON requires schema `scania-train-only-comparison-approval-v1`, scope `ORIGINAL_TRAIN_INTERNAL_HOLDOUT_ONLY`, decision `INDEPENDENT_SCIENTIFIC_APPROVAL`, a review reference, exact runner and proposal hashes, the exact `SPEC` object, `official_test_authorized: false`, and reviewed `g_floor`, `effective_fraction_floor` and `weight_cap_sensitivity`. Obtain its SHA-256 through the trusted review channel.

```powershell
uv run --locked --python 3.11.9 python -m scripts.scania_train_only_comparison --approval $approvedJson --approval-sha256 $trustedApprovalSha --train-dir "$HOME\Documents\2024-34-2\data" --report data/processed/scania_train_only_comparison/approved-run.json
```

An exclusive local ledger entry reserves the approval before fitting. Report creation is exclusive. A failed or already used reservation requires review before a fresh approval. No Official Test path is accepted by the runner.
