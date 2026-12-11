"""Extract stage: read the raw Palmer Penguins CSV into a DataFrame."""

from pathlib import Path

import pandas as pd

# Columns the rest of the pipeline relies on. The raw file has exactly these.
EXPECTED_COLUMNS = [
    "species",
    "island",
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "sex",
    "year",
]


def extract(csv_path: str | Path) -> pd.DataFrame:
    """Read the penguins CSV exactly as stored, with every column as text.

    Values are kept as strings so the transform stage decides how to treat
    "NA", blanks and malformed numbers; nothing is silently converted here.

    Raises:
        FileNotFoundError: if ``csv_path`` does not exist.
        ValueError: if any column in ``EXPECTED_COLUMNS`` is missing.
    """
    csv_path = Path(csv_path)
    if not csv_path.is_file():
        raise FileNotFoundError(f"Input file not found: {csv_path}")

    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)

    missing = [col for col in EXPECTED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Input file is missing required columns: {missing}")

    return df[EXPECTED_COLUMNS]
