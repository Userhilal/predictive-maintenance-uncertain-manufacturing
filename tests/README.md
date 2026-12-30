# Tests

| Group | Command | Needs |
| --- | --- | --- |
| Application, documents, integration | `uv run --locked --python 3.11.9 --group dev --group plots python -m pytest -q tests/integration tests/rag tests/prediction/test_scania_train_only_comparison.py` | Nothing. Some tests also use local models when they are present |
| Maintenance agent | `uv run --locked --project agent_env --python 3.11.9 --group dev python -m pytest -q tests/agent` | Nothing. Services are simulated and labelled as such. One group uses the real H1 package when it is present |
| MLflow import | `uv run --locked --project mlops_env --python 3.11.9 --group dev python -m pytest -q tests/mlops` | Nothing. It writes to a temporary store |
| Every page and journey in a real browser | `uv run --locked --project agent_env --python 3.11.9 python -m scripts.run_interface_check --vision-archive archive.zip --output FOLDER` | Node 20 or later, Edge or Chrome, the local models and LangGraph from agent_env. The root environment alone leaves the agent unavailable and fails its two browser checks. It uses a throwaway database |
| Complete cases, compared in the API, the database and the report | `uv run --locked --project agent_env --python 3.11.9 python -m scripts.check_scenarios --pictures data/processed/unseen_pictures --output FILE` | The local models and manuals. About 20 seconds, on a throwaway database |
| Attacks on the API | `uv run --locked --project agent_env --python 3.11.9 python -m scripts.check_api_security --output FILE` | The local models. About one minute, on a throwaway database |
| Quality of the manual search | `uv run --locked --python 3.11.9 --group dev --group plots python -m scripts.evaluate_rag_final_audit --output FILE --set acceptance-control` | The local index. Four sets: `audit` guided corrections, `control` and `acceptance` checked them, `acceptance-control` was written last and guided nothing |
| Every address of the API | `uv run --locked --project agent_env --python 3.11.9 python -m scripts.check_every_endpoint --picture picture.png --output FILE` | The local models. Valid and invalid requests, on a throwaway database |
| Seven spaces on Windows | `uv run --locked --project agent_env --python 3.11.9 python -m scripts.validate_windows --vision-archive archive.zip` | Windows. Checks without their package are reported as blocked |
| SCANIA public suite | `uv run --locked --python 3.11.9 --group dev --group plots python -m scripts.run_scania_public` | A Git checkout |
| AI4I public suite | `uv run --locked --python 3.11.9 --group plots python -m scripts.run_ai4i_profiles public` | Nothing |
| All AI4I and preprocessing tests | `uv run --locked --python 3.11.9 --group dev --group plots --group explain python -m pytest -q tests/prediction tests/preprocessing` | The original H1 archives |
| Real data, end to end | [Acceptance record](../docs/acceptance/README.md) | Local data and models |
| Everything, in one command | [Complete acceptance](../docs/acceptance/README.md#complete-acceptance) | The four model packages. Without them it says so and validates nothing |

**Without the original H1 archives, 9 tests fail and 7 stop with an error.** They are left visible on purpose. The archives are private and not in Git. Both computers have them since 30 December 2026.

Small made-up inputs are allowed here to check how the code behaves. They are never used as scientific evidence, for training or in a reported result.
