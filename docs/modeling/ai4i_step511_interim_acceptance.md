# Step 5.1.1 — Interim acceptance report (9 December 2026)

**Status: NOT YET ACCEPTED — no model training authorized.**

## Completed and independently observed

- The previous A–D implementation is present on `main` and is preserved unchanged by this branch. Earlier owner-local evidence recorded **167/167 tests passed** for Tasks B–D. This is historical, not a rerun of the expanded suite.
- The new Task E evaluation contract and source-independent validation module are committed.
- The Task F preflight, three new tests for preflight behavior, and GitHub Actions protocol-only workflow are committed.
- **GitHub Actions workflow run #9** on branch `feat/ai4i-evaluation-reproducibility-protocol` completed successfully: **21/21 new protocol and preflight tests passed**. Run: https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/actions/runs/48187746658 .
- The CI preflight verifies declared policy and historical report status and leaves all original-data checks explicitly pending.

## Issue detected (blocking complete reproducibility)

The baseline configuration module on `main` enforces `EXPECTED_BASELINE_CONFIG_SHA256` in `src/prediction/ai4i/baseline_config.py`. The corresponding committed configuration on the GitHub Ubuntu runner has a different byte-level SHA-256:

- Committed config SHA-256 (CI): `ca56ba2e72e40e90e17e9510f15a568004e44312f8006847e60ef755f3d7a274`.
- Expected code SHA-256: `e974bb972168347a436b8b9f1ff6f61735a650e753d04e9452a3679732a4786e`.

Possible line-ending/working-copy differences are a hypothesis, **not a confirmed cause**. Historical strict SHA-256 checks remain in place and have **not** been disabled or overwritten. The new preflight is explicitly marked `PASS_PROTOCOL_ONLY_LOCAL_AUDIT_AND_FINGERPRINT_PENDING`, checks metadata separately, and surfaces `strict_baseline_fingerprint: PENDING_RECONCILIATION`. Consequently, the protocol smoke checks passing **does not mean** that historical baseline configuration has been fingerprint-validated in CI.

## Not executed yet / remaining gate checks

1. **Owner-local full test suite**, including the new checks, must be rerun with the actual Stage 5 and Stage 6 files.
2. **Original-data audit** (read-only, includes protected Test integrity) must be rerun on the owner computer.
3. **Baseline JSON fingerprint discrepancy** must be investigated and corrected in an authorized, traceable manner, without altering approved configuration semantics.
4. **Tasks F and G:** document OS portability, reproducibility and final evidence with actual outputs.
5. **Formal Stage 5/6 approvals and Step 5.1.2 training authorization are still absent.**

## Windows PowerShell commands

```powershell
cd C:\PFA\predictive-maintenance-uncertain-manufacturing
git fetch origin
git switch feat/ai4i-evaluation-reproducibility-protocol
uv sync --locked
uv run --locked python -m pytest tests/prediction/ -q
uv run --locked python -m scripts.check_ai4i_step511_readiness
uv run --locked python -m scripts.check_ai4i_step511_readiness --full-audit
```

If the script prints `status: FAIL`, inspect the `failed_checks` field rather than assuming success. The `--full-audit` option audits Test **integrity only**; it does not release Test for modeling.

**Stop here.** Do not train, evaluate, calibrate or tune models; do not merge a change without review or mark Step 5.1.1 complete until all gates are satisfied.
