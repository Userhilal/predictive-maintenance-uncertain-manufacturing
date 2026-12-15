# AI4I Task F — Internal freeze verification, 15 December 2026

**FROZEN_ACADEMIC_CANDIDATE_TEST_LOCKED** · ai4i-rf-sigmoid-v1.0.0

[Official JSON](../../freezes/ai4i/ai4i-rf-sigmoid-v1.0.0.json) ·
[Freeze protocol](ai4i_step513_task_f_protocol.md) ·
[Predeclared G protocol](ai4i_step513_task_g_protocol.md)

The owner authorized this internal scientific and technical freeze only.
There is no formal supervisor signoff, final evaluation or industrial release.
No Task G runner, Test access, refit, calibration or packaging was performed.
The original B joblib remains a development artifact. The JSON is a distinct
versioned binding of the verified bytes and decisions. It is hash-pinned,
not digitally signed or physically write-protected.

## Trust record

Execution code d899cb32baf96bd62a4f6a81034829dc04857453, starting from the
B–E branch through d6b6886. Local aggregate attestation under ignored
reports/ai4i/step513_local/task_f_20261215T040334798915Z/verification.json.

| Artifact | SHA-256 |
|---|---|
| Official JSON | `8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46` |
| Local verification | `64cd5715548b806f6fe0db5c867ca177a30abc839683102ade92fab6f74c72c8` |
| Original binary | `d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a` |
| B manifest | `46dd06c28f4ea3c59c4d5ea74c7ae25ae97811ccc0592c43e066b5885c14eb02` |
| C/D manifest | `d82940eba031da2b92512cd941249a52cedbdf386c06bea2d2318cc1fea9373e` |
| E manifest | `1962cd28da226caff5054baea6ed224a173ae043a6d881a05dd9b4b3665aa9de` |
| Stage 6 feature contract | `679b2922a5ac9fcc0c55d263201cfb7755c9bca83b5aaa78d89d8a2a3bf0bbba` |
| uv.lock | `3978311d31146595fadc1e9d448c44a531a3e272bd01784c39c6ff520503c57f` |
| F protocol | `0ec91179fa2b5a09eb01d5d297b896ba7a12c2475b17761fd1bdee464367dc12` |
| G protocol | `03402a94708fa4919476d0697ceb76ca32525dede2d9267d6bf1c496c21fc6ac` |
| Test access policy | `9b4b30dd40abf084bd7ded167e4284a9c24f8f779c32066e3293b201b09836ab` |

Before and after verification the chain matched the two baseline files,
three Task A files, 13 B, 42 C/D and 15 E outputs plus historical inputs.
The official JSON records raw file hashes, all 19 estimator parameters,
ordered feature types and exact numeric transformations, locked package
variants and the active 29 installed distributions. Preserve original byte
representations including line endings. Historical raw digest guards can
reject a checkout that rewrites line endings. Investigate rather than re-pin.

## Behavioral parity

All 1,497 original Validation identities and labels aligned. No support flags.
All raw RF, mean-of-200, sigmoid and three diagnostic comparisons had maximum
absolute error zero (atol 1e-12, rtol 0). No binary or review disagreement.
The fixed boundary reproduces the exact 149-row B membership. The batch budget
cannot replace the fixed rule. Binary64 subtraction can round nearby values
to the same distance at the lower boundary. Tests cover the nominal endpoints,
their adjacent representable floats and the actual transition. Use the exact
absolute-distance expression without endpoint rounding or a tolerance.

| Assessment | TN | FP | FN | TP | Pending normal | Pending failure |
|---|---:|---:|---:|---:|---:|---:|
| Primary, all 1497 | 1406 | 41 | 9 | 41 | 0 | 0 |
| Complementary, 1348 automatic | 1291 | 23 | 0 | 34 | 133 | 16 |

Primary recall 82%, precision 50%. Complementary coverage 90.05%, selective
risk 1.71%, retained recall 100% on 34 retained failures, automatic detection
68% of all 50 failures. The remaining 16 are unresolved. Reference
0.500459819510099, maximum signed contribution discrepancy zero over all
11,976 class-one raw RF contributions, maximum additivity error
3.2751579226442118e-15 (atol 1e-8, rtol 0).

Validation was reused. The synthetic benchmark does not establish industrial
performance. Keep the stress findings, especially the 105–218 review load,
up to 15 automatic misses under fixed review and the five baseline high FP
outside review. Do not suppress high alerts. A future technical confirmation
before costly action remains distinct and unevaluated.

## Regression checks

Prediction suite 270 passed in 46.67 s. Repository-root pytest 270 passed
in 31.85 s. Both include the 254 prior tests plus 16 freeze cases, with
three existing SHAP palette pending-deprecation warnings per run. The three
standalone photo/integration CLI programs are not pytest test functions
and were not run. Their required original image ZIP was absent under C:/PFA.

## Read-only candidate verification with a fresh local attestation

On the owner machine use the trusted Git revision, the historical local
artifacts and locked environment. Reverification creates a new ignored
UTC folder without modifying v1 or historical files.

```powershell
uv sync --locked --group plots --group explain --check
uv run --locked --group plots --group explain python -m src.prediction.ai4i.academic_freeze --verify-sha256 8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46
uv run --locked --group plots --group explain python -m pytest tests/prediction/ -q
uv run --locked --group plots --group explain python -m pytest -q
```

Review this record, complete formal release checks and obtain a separate
explicit authorization before any protected assessment. The access policy
remains unchanged. The historical owner-only validation suites require
private evidence and cannot be inferred from public CI.
