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

The redesigned interface was driven in Microsoft Edge on 2026-12-22, against the real server and models:

- Diagnosis without a picture and with one, including replacing and removing it. Two failures predicted together, none predicted, 500 Nm, 25 K and a missing reading.
- Assistant in both document sets, with a refusal for an off-topic question.
- Vehicle search, history, analysis and proposal. Then an approval, a rejection, a finished work order and a report.
- An empty reason blocks a decision, and an operator account sees no decision control.
- None of the 17 views scrolls sideways at 1920, 1440, 1024, 768, 390 or 375 pixels. On phones, wide tables in Administration and the cost form scroll inside their own frame.
- Every text checked on eight views reaches a contrast ratio of 4.5. The menu works with the keyboard.
- After the last merges, the diagnosis, assistant, fleet, decision and report workflows were replayed on the integrated version. A double click approves only once.
- Without models, each page says so and shows no result. With the server stopped, a banner says that the service does not answer.

**Known delay:** a picture analysis uses the whole processor, so another request sent at the same moment can wait about ten seconds.

Not checked: other browsers, screen readers, and several people using the application at once.

## Complete acceptance

`scripts.final_acceptance` answers one question: does the whole project work on this computer with the four registered models? Restore them first with [`scripts/restore_models.ps1`](../../scripts/restore_models.ps1), then run:

```powershell
uv run --locked --python 3.11.9 --group dev --group plots python -m scripts.final_acceptance --vision-archive data\raw\industrial_fault_images.zip
```

| Step | Passes when |
| --- | --- |
| 1. Identity | The four packages, the two document indexes and the source files match their SHA-256 |
| 2. Test suites | No failure, and no test skipped for a missing model |
| 3. The 31 scenarios above | Same result for each one, and same agreement with the labels, as in [platform_acceptance.json](platform_acceptance.json) |
| 4. Decision path, 17 steps | Diagnosis, picture, impact of one and of several failures, other machines, routing, repair or purchase, approval by another person, schedule, conflicts, report, manuals, agent, fleet, separation of the two contexts and audit chain |
| 5. Seven spaces | No failure through the Windows launcher, and no check left without a cover |

While one package is absent, the command says `EN ATTENTE`, stops with code 2, runs nothing and writes nothing. The verdict is `COMPLETE` only when every step passes. It writes each run to a new timestamped folder under `data/processed/acceptance/`. Use `--output` for a different, new folder. The historical evidence below is preserved.

**State on 2026-12-22: `COMPLETE`, on a second Windows computer, with the four original packages.** Evidence: [summary](final/summary.json), [31 scenarios](final/scenarios.json), [decision path](final/decision.json), [seven spaces](final/windows.json).

| Step | Result |
| --- | --- |
| Identity | 11 package files, 2 indexes and 3 source files match |
| Test suites | 336 passed, 0 failed, 0 skipped |
| 31 scenarios | 30 passed, 0 failed, 1 not observed (M5). Every result is the same as in the first record |
| Decision path | 17 passed out of 17 |
| Seven spaces | 50 passed, 0 failed. The 5 blocked checks are covered by the two steps above |

The first run, with 16 steps, was already `COMPLETE`. A check by hand then found two agent answers to fix, so both were fixed, step 17 was added and everything ran again. The record above is that second run.

It proves that the software works with the registered models. It does not make a model better: TWF stays weak, RNF is unsupported, and nothing here was tested in a factory. Amounts, delays and suppliers in step 4 are invented and declared as such.

## Defense demonstration

Follow [the defense scenario](../scenario_soutenance.md), in French.
