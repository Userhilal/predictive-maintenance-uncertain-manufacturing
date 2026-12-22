# Tests

| Group | Command | Needs |
| --- | --- | --- |
| Application, documents, integration | `uv run --locked --python 3.11.9 --group dev --group plots python -m pytest -q tests/integration tests/rag tests/prediction/test_scania_train_only_comparison.py` | Nothing. Some tests also use local models when they are present |
| SCANIA public suite | `uv run --locked --python 3.11.9 --group dev --group plots python -m scripts.run_scania_public` | A Git checkout |
| AI4I public suite | `uv run --locked --python 3.11.9 --group plots python -m scripts.run_ai4i_profiles public` | Nothing |
| All AI4I and preprocessing tests | `uv run --locked --python 3.11.9 --group dev --group plots python -m pytest -q tests/prediction tests/preprocessing` | The original H1 archives |
| Real data, end to end | [Acceptance record](../docs/acceptance/README.md) | Local data and models |

**Without the original H1 archives, 9 tests fail and 7 stop with an error.** They are left visible on purpose. The archives belong to a teammate and are not in Git.

Small made-up inputs are allowed here to check how the code behaves. They are never used as scientific evidence, for training or in a reported result.
