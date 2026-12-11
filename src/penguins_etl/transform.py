"""Transform stage: clean the raw records and summarize body mass by group.

Rules, applied in this order by ``clean``:

1. Trim whitespace from every field; treat "", "NA" and "." as missing.
2. Convert measurement columns and ``year`` to numbers. A value that is not
   a number, or a measurement that is zero or negative, becomes missing.
3. Drop exact duplicate rows, keeping the first copy.
4. Reject rows with no species, island or body mass: they cannot be placed
   in a group or contribute to an average.
5. Standardize ``sex`` to "male" / "female"; anything else becomes "unknown".
6. Add ``body_mass_kg`` = ``body_mass_g`` / 1000.

``summarize`` then averages the cleaned rows by species and island.
"""

from dataclasses import dataclass

import pandas as pd

MEASUREMENT_COLUMNS = [
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]
REQUIRED_COLUMNS = ["species", "island", "body_mass_g"]
MISSING_MARKERS = ["", "NA", "."]
VALID_SEXES = {"male", "female"}

SUMMARY_COLUMNS = [
    "species",
    "island",
    "penguin_count",
    "avg_body_mass_kg",
    "avg_flipper_length_mm",
]


@dataclass
class CleanResult:
    """Output of ``clean``: kept rows, rejected rows and duplicate count."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    duplicates_removed: int


def to_positive_number(values: pd.Series) -> pd.Series:
    """Convert text to floats; non-numbers and values <= 0 become NaN."""
    numbers = pd.to_numeric(values, errors="coerce").astype("float64")
    return numbers.where(numbers > 0)


def clean(raw: pd.DataFrame) -> CleanResult:
    """Apply the cleaning rules in the module docstring to the raw records."""
    df = raw.copy()

    # 1. Normalize text and missing-value markers.
    for col in df.columns:
        df[col] = df[col].astype("string").str.strip()
        df[col] = df[col].mask(df[col].isin(MISSING_MARKERS))

    # 2. Correct data types.
    for col in MEASUREMENT_COLUMNS:
        df[col] = to_positive_number(df[col])
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")

    # 3. Remove duplicates (compared after normalization, so "39.1" == "39.10").
    before = len(df)
    df = df.drop_duplicates(keep="first")
    duplicates_removed = before - len(df)

    # 4. Reject rows that lack a required value.
    missing_required = df[REQUIRED_COLUMNS].isna().any(axis=1)
    rejected = df[missing_required].copy()
    rejected["reject_reason"] = rejected[REQUIRED_COLUMNS].apply(
        lambda row: "missing " + ", ".join(row.index[row.isna()]), axis=1
    )
    df = df[~missing_required].copy()

    # 5. Standardize sex, with "unknown" as the default.
    sex = df["sex"].str.lower()
    df["sex"] = sex.where(sex.isin(VALID_SEXES), "unknown").astype(str)

    # 6. Derive body mass in kilograms.
    df["body_mass_kg"] = (df["body_mass_g"] / 1000).round(3)
    df["body_mass_g"] = df["body_mass_g"].astype("Int64")

    return CleanResult(
        clean=df.reset_index(drop=True),
        rejected=rejected.reset_index(drop=True),
        duplicates_removed=duplicates_removed,
    )


def summarize(clean_df: pd.DataFrame) -> pd.DataFrame:
    """Count penguins and average their mass (kg) and flipper length by group.

    Averages skip missing values, so a penguin with a known mass but no
    flipper length still counts toward ``avg_body_mass_kg``.
    """
    summary = (
        clean_df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
            avg_flipper_length_mm=("flipper_length_mm", "mean"),
        )
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    summary["avg_body_mass_kg"] = summary["avg_body_mass_kg"].round(3)
    summary["avg_flipper_length_mm"] = summary["avg_flipper_length_mm"].round(1)
    return summary[SUMMARY_COLUMNS]
