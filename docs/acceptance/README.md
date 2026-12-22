# Acceptance record

Run on 2026-12-22, on the owner's Windows computer, with real data. Full evidence: [platform_acceptance.json](platform_acceptance.json). Result: 30 scenarios passed, 0 failed, 1 not observed.

```powershell
uv run --locked --python 3.11.9 --group plots python -m scripts.run_acceptance --vision-archive "$HOME\Downloads\archive.zip"
```

The script starts the real server on a temporary database and sends HTTP requests. Its selection rules were written before each scenario was first run. M1 to M10 and S1 to S12 date from the first version and gave the same results again. M11 to M16 and S13 to S15 were added later, and their first run is recorded. It uses AI4I Validation rows, held-out pictures and held-out training vehicles. It opens no protected Test file. Vehicle numbers and picture identifiers are left out of the evidence.

**Passed means that the software behaved as specified. It does not mean that a prediction was right.** Agreement with the recorded labels is counted apart:

| Compared with labels | Result |
| --- | --- |
| Rows with one failure, one per mode | 3 of 4 exact. TWF was missed |
| Rows with several failures | 3 of 5 exact |
| Held-out pictures given a defect type | 3 of 66, and 2 match the folder name |

AI4I labels are simulated, and no expert checked the Kaggle folder names. The full measurements are in [the evaluation report](../modeling/evaluation_report.md).

## Manufacturing

| # | Scenario | Result |
| --- | --- | --- |
| M1 | No predicted failure | Passed |
| M2 | Single failure | Passed for HDF, PWF and OSF. **TWF was missed** |
| M3 | Several failures | Passed. 3 of 5 rows exact |
| M4 | No picture | Passed. The report states that no picture was supplied |
| M5 | Relevant picture | **Not observed.** No held-out picture was labelled Crack with enough confidence |
| M6 | Inconclusive picture | Passed. One of 66 pictures was inconclusive |
| M7 | Possible contradiction | Passed. Healthy readings with a Crack picture |
| M8 | Invalid or out-of-range input | Passed. 500 Nm, blank torque and 25 K were each handled |
| M9 | Unsupported category | Passed. RNF has no model |
| M10 | Report with document sources | Passed. Every citation appears in the report |
| M11 | Low confidence | Passed. The row is Uncertain and no failure is claimed |
| M12 | Poor-quality picture | Passed. A held-out picture, blurred on purpose, was refused |
| M13 | Unrelated picture | Passed. A chart was refused |
| M14 | Question the documents cannot answer | Passed. Refused without a passage |
| M15 | Models not installed | Passed. A clear message and no result |
| M16 | Measured results in the application | Passed. They match the registered packages |

## SCANIA

| # | Scenario | Result |
| --- | --- | --- |
| S1 | Original vehicle observation | Passed. 180 readouts |
| S2 | Temporal features | Passed. Overwriting every later readout changed nothing |
| S3 | C1 inference | Passed. Score 0.2351 |
| S4 | Survival inference | Passed |
| S5 | Remaining time | Passed. Median 64 steps, 10% to 90% quantiles 14 to 169 |
| S6 | Risk evaluation | Passed. Above the 0.1140 threshold |
| S7 | Proposal when justified | Passed. No proposal for a vehicle below the threshold |
| S8 | Human approval | Passed. Refused without sign-in and for an operator |
| S9 | Work order | Passed |
| S10 | Duplicate approval | Passed. Refused, still one work order |
| S11 | Persistence | Passed after a server restart. Audit chain intact |
| S12 | Interface and server agree | Passed for the API, database and report |
| S13 | Vehicle search | Passed. An unknown prefix returns nothing |
| S14 | Survival curves | Passed. They never rise and agree with the horizon table |
| S15 | Human rejection | Passed. No work order, and a later approval is refused |

The approval in S8 was given by the script with a temporary account. It proves the mechanism, not a real maintenance decision.

## Browser check

Checked by hand in the desktop application's browser on 2026-12-22:

- The diagnosis, evaluation, vehicle, decision and monitoring pages show the values the API returned.
- An empty reason blocks a decision. A refusal, an approval and a finished work order each appear in the audit log.
- None of the 13 pages scrolls sideways at 375 pixels. The diagnosis page was also viewed at 768 and 1280 pixels.
- With the server stopped, a red banner says that the service does not answer, and no result is shown.

Not checked: other browsers, screen readers, and several people using the application at once.

## Defense demonstration

Follow [the defense scenario](../scenario_soutenance.md), in French.
