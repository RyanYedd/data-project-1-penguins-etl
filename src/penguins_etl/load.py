"""Load stage: write DataFrames and run metrics to the output directory."""

import json
from pathlib import Path

import pandas as pd


def load_csv(df: pd.DataFrame, output_dir: str | Path, filename: str) -> Path:
    """Write ``df`` as CSV (no index) to ``output_dir/filename``; return the path.

    The directory is created if needed. Missing values are written as empty
    fields so any spreadsheet or CSV reader can open the file.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    df.to_csv(path, index=False)
    return path


def load_metrics(metrics: dict, output_dir: str | Path, filename: str) -> Path:
    """Write the run metrics dictionary as indented JSON; return the path."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    path.write_text(json.dumps(metrics, indent=2) + "\n")
    return path
