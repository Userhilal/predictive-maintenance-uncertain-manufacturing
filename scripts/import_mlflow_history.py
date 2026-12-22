"""Import the documented results into the local MLflow store. Safe to run again: only evidence that changed adds a run,
and the older run is then tagged current = false.

    uv run --locked --project mlops_env --python 3.11.9 python -m scripts.import_mlflow_history
"""
from src.mlops.summary import STORAGE
from src.mlops.track import import_all

if __name__ == "__main__":
    result = import_all()
    print(f"{result['runs']} runs known, {result['added']} added in {STORAGE}. Nothing was trained.")
