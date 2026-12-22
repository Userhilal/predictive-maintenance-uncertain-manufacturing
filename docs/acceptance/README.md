# Acceptance record

Run on 2026-12-22, on the owner's Windows computer, with real data. Full evidence: [platform_acceptance.json](platform_acceptance.json). Result: 21 scenarios passed, 0 failed, 1 not observed.

```powershell
uv run --locked --python 3.11.9 --group plots python -m scripts.run_acceptance --vision-archive "$HOME\Downloads\archive.zip"
```

The script starts the real server on a temporary database and sends HTTP requests. Its selection rules were written before the first run, and that first run is the one recorded. It uses AI4I Validation rows, held-out pictures and held-out training vehicles. It opens no protected Test file. Vehicle numbers and picture identifiers are left out of the evidence.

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

The approval in S8 was given by the script with a temporary account. It proves the mechanism, not a real maintenance decision.

S12 was also checked by hand in the browser on the same vehicle: the page showed 0.2351, a median of 64 steps and the same eight survival values as the API. Every page fits a 375-pixel phone width without sideways scrolling. An ordinary landscape photo was refused as an unsupported picture.

## Defense demonstration

Prepare once: create an approver account, then start the application as described in [the dashboard guide](../../dashboard/README.md).

1. **Overview.** Show the two contexts and their separate data.
2. **Diagnosis.** Load the overstrain row and run it. Point out the threshold, the factors and the limits.
3. Answer « Non » to the picture question and create the report.
4. Load the tool wear row. The model misses it. Explain that AI4I draws this failure at random.
5. Type 500 in the torque field. The model refuses to answer.
6. Answer « Oui » and choose a catalog picture. Show that both results stay separate.
7. **Vehicles.** Find 126, evaluate the last step, then read the risk, survival and remaining time.
8. **Decision Center.** Sign in, approve with a reason and start the work order.
9. **Models and monitoring.** Show the model fingerprints, the measured quality and the audit log.
