"""Automated tests for the penguins ETL pipeline.

Fixture ``fixtures/sample_penguins.csv`` has 8 rows, each with a purpose:

    row 1  Adelie / Torgersen  3750 g, flipper 181       kept
    row 2  Adelie / Torgersen  3800 g, flipper 186       kept
    row 3  exact copy of row 2                          duplicate, dropped
    row 4  Adelie, every measurement "NA"               rejected (no mass)
    row 5  Gentoo / Biscoe     4500 g, flipper 211       kept
    row 6  Gentoo, body mass "abc"                      rejected (invalid mass)
    row 7  Gentoo / Biscoe     5100 g, blank flipper,
           sex "NA"                                     kept, sex -> "unknown"
    row 8  Chinstrap, body mass -3500                   rejected (invalid mass)

So: 8 read, 1 duplicate, 3 rejected, 4 written, and two summary groups.
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from penguins_etl.extract import EXPECTED_COLUMNS, extract
from penguins_etl.load import load_csv
from penguins_etl.pipeline import run_pipeline
from penguins_etl.transform import SUMMARY_COLUMNS, clean, summarize

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "sample_penguins.csv"
EXPECTED_SUMMARY = FIXTURES / "expected_summary.csv"


def test_extract_reads_all_records_and_fields():
    """Extraction: the 8-row sample gives 8 records with the 8 expected columns."""
    df = extract(SAMPLE)

    assert len(df) == 8
    assert list(df.columns) == EXPECTED_COLUMNS
    # Values arrive as untouched text; the first row is read exactly.
    assert df.iloc[0].to_dict() == {
        "species": "Adelie",
        "island": "Torgersen",
        "bill_length_mm": "39.1",
        "bill_depth_mm": "18.7",
        "flipper_length_mm": "181",
        "body_mass_g": "3750",
        "sex": "male",
        "year": "2007",
    }


def test_extract_missing_file_raises_clear_error(tmp_path):
    """Extraction: a path that does not exist raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError, match="Input file not found"):
        extract(tmp_path / "nope.csv")


def test_transform_converts_types_dedupes_and_computes_kg():
    """Transformation: types are numeric, the duplicate is dropped, kg is g/1000."""
    result = clean(extract(SAMPLE))
    df = result.clean

    assert result.duplicates_removed == 1
    assert len(df) == 4
    assert pd.api.types.is_float_dtype(df["flipper_length_mm"])
    assert df["body_mass_g"].tolist() == [3750, 3800, 4500, 5100]
    assert df["body_mass_kg"].tolist() == [3.75, 3.8, 4.5, 5.1]


def test_transform_summary_values():
    """Transformation: averages by species and island have exact expected values."""
    summary = summarize(clean(extract(SAMPLE)).clean)

    assert list(summary.columns) == SUMMARY_COLUMNS
    adelie = summary[summary["species"] == "Adelie"].iloc[0]
    assert adelie["island"] == "Torgersen"
    assert adelie["penguin_count"] == 2
    assert adelie["avg_body_mass_kg"] == pytest.approx(3.775)  # (3.75 + 3.80) / 2
    assert adelie["avg_flipper_length_mm"] == pytest.approx(183.5)  # (181 + 186) / 2
    # Gentoo's blank flipper length is skipped, not counted as zero.
    gentoo = summary[summary["species"] == "Gentoo"].iloc[0]
    assert gentoo["avg_flipper_length_mm"] == pytest.approx(211.0)


def test_invalid_and_missing_values_are_rejected_or_defaulted():
    """Invalid/missing data: NA, 'abc' and negative masses are rejected with a
    reason; a missing sex is kept with the default 'unknown'."""
    result = clean(extract(SAMPLE))

    assert len(result.rejected) == 3
    assert result.rejected["reject_reason"].tolist() == ["missing body_mass_g"] * 3
    # The Chinstrap row (mass -3500) was the only Chinstrap, so it disappears.
    assert "Chinstrap" not in result.clean["species"].tolist()
    assert result.clean["sex"].tolist() == ["male", "female", "female", "unknown"]


def test_load_writes_expected_fields_and_values(tmp_path):
    """Loading: the saved CSV reads back with the same columns and values."""
    summary = summarize(clean(extract(SAMPLE)).clean)

    path = load_csv(summary, tmp_path / "out", "summary.csv")

    assert path == tmp_path / "out" / "summary.csv"
    saved = pd.read_csv(path)
    assert list(saved.columns) == SUMMARY_COLUMNS
    assert saved.to_dict("records") == [
        {
            "species": "Adelie",
            "island": "Torgersen",
            "penguin_count": 2,
            "avg_body_mass_kg": 3.775,
            "avg_flipper_length_mm": 183.5,
        },
        {
            "species": "Gentoo",
            "island": "Biscoe",
            "penguin_count": 2,
            "avg_body_mass_kg": 4.8,
            "avg_flipper_length_mm": 211.0,
        },
    ]


def test_complete_pipeline_produces_expected_output(tmp_path):
    """Complete pipeline: the sample run writes the expected summary file
    byte-for-byte, plus clean, rejected and metrics files with correct counts."""
    metrics = run_pipeline(SAMPLE, tmp_path)

    assert (tmp_path / "mass_by_species_island.csv").read_text() == (
        EXPECTED_SUMMARY.read_text()
    )
    assert len(pd.read_csv(tmp_path / "penguins_clean.csv")) == 4
    assert len(pd.read_csv(tmp_path / "penguins_rejected.csv")) == 3

    saved_metrics = json.loads((tmp_path / "run_metrics.json").read_text())
    assert saved_metrics == metrics
    assert {k: metrics[k] for k in metrics if k.startswith(("records", "dup", "sum"))} == {
        "records_read": 8,
        "duplicates_removed": 1,
        "records_rejected": 3,
        "records_written": 4,
        "summary_rows_written": 2,
    }
