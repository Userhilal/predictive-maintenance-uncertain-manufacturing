# SCANIA — Random actual-landmark training sensitivity

**Status:** IMPLEMENTED IN FOLLOW-UP BRANCH; OWNER-LOCAL RUN PENDING

## Why this sensitivity exists

The current terminal-landmark models use the final actual sensor readout per training vehicle. The official validation protocol instead provides observations only up to a randomly selected readout. The paper explicitly describes this as a simulated as-of snapshot. This difference is a material deployment-sampling shift, not a minor reporting detail.

This follow-up trains a separate candidate from one deterministic pseudo-random existing readout per training vehicle. It retains the original vehicle-grouped train_fit/internal_holdout split and derives the remaining time from the original train_tte.csv endpoint.

## Selection and target

For each vehicle, every actual readout receives a deterministic SHA-256 key based on the seed, anonymized vehicle ID, and one-based observation ordinal. The row with the minimum key is selected. This is uniform over that vehicle's observed rows under the hash-as-random-key assumption, independent of repair labels and without materializing all sensor rows.

The target is:
- duration = length_of_study_time_step minus selected_readout_time_step;
- event = original in_study_repair;
- right-censored vehicles remain right-censored.

Only original sensor rows are used. No synthetic sensor observations, validation labels, or test files are used in training.

## Run

From the repository root:

    uv run --locked --python 3.11.9 --group dev python -m py_compile src/prediction/scania/train_survival_random_landmark.py
    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_random_landmark_training.py
    uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.train_survival_random_landmark

The output is written under the Git-ignored path:

    data/processed/scania_rul_random_landmark_v1/<UTC-run-id>/

## Validate against the same official validation cohort

Select the new run directory and pass it explicitly to the existing validation commands:

    $run = Get-ChildItem .\data\processed\scania_rul_random_landmark_v1 -Directory | Sort-Object Name -Descending | Select-Object -First 1
    if (-not $run) { throw "Random-landmark training run not found" }

    uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.power_calibration_validation --run-dir $run.FullName

The paired power-calibration validator already evaluates both intercept-only and power-sensitivity candidates. Run interval_calibration separately only if its standalone report is also needed.

Compare these results with the terminal-landmark model run 20261215T234934677787Z. Keep the same validation labels, cross-fitting folds, and bootstrap seed. Do not open the official test partition.

## Interpretation limits

- This is a sensitivity candidate, not an automatic replacement for the terminal-landmark model.
- Uniform sampling among observed readout rows approximates the paper's random last-as-of readout protocol; the exact provider sampling mechanism is not fully specified.
- The validation windows' exact endpoint inclusivity is not specified in the paper. The current right-closed convention remains an explicit assumption.
- The validation class distribution is severely imbalanced. Bootstrap intervals remain conditional on observed class counts and fixed OOF predictions.
- The endpoint is time to recorded repair or censoring, not physical remaining useful life.
