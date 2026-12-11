"""Run the full ETL pipeline: extract -> transform -> load.

Usage (inside the container this is the default command):

    python -m penguins_etl.pipeline --input data/penguins.csv --output-dir output
"""

import argparse
import logging
import sys
import time
from pathlib import Path

from penguins_etl.extract import extract
from penguins_etl.load import load_csv, load_metrics
from penguins_etl.transform import clean, summarize

CLEAN_FILE = "penguins_clean.csv"
REJECTED_FILE = "penguins_rejected.csv"
SUMMARY_FILE = "mass_by_species_island.csv"
METRICS_FILE = "run_metrics.json"

log = logging.getLogger("penguins_etl")


def run_pipeline(input_path: str | Path, output_dir: str | Path) -> dict:
    """Run every stage on ``input_path``, write results to ``output_dir``.

    Returns the run metrics (record counts, elapsed time, output files),
    which are also saved as ``run_metrics.json``.
    """
    start = time.perf_counter()

    raw = extract(input_path)
    log.info("Extracted %d records from %s", len(raw), input_path)

    result = clean(raw)
    summary = summarize(result.clean)
    log.info(
        "Transformed: %d duplicates removed, %d rejected, %d kept, %d summary groups",
        result.duplicates_removed,
        len(result.rejected),
        len(result.clean),
        len(summary),
    )

    paths = [
        load_csv(result.clean, output_dir, CLEAN_FILE),
        load_csv(result.rejected, output_dir, REJECTED_FILE),
        load_csv(summary, output_dir, SUMMARY_FILE),
    ]

    metrics = {
        "input_file": str(input_path),
        "records_read": len(raw),
        "duplicates_removed": result.duplicates_removed,
        "records_rejected": len(result.rejected),
        "records_written": len(result.clean),
        "summary_rows_written": len(summary),
        "elapsed_seconds": round(time.perf_counter() - start, 4),
        "output_files": [p.name for p in paths] + [METRICS_FILE],
    }
    load_metrics(metrics, output_dir, METRICS_FILE)
    for path in paths:
        log.info("Wrote %s", path)
    log.info("Finished in %.3f s", metrics["elapsed_seconds"])
    return metrics


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--input", default="data/penguins.csv", help="input CSV (default: %(default)s)"
    )
    parser.add_argument(
        "--output-dir", default="output", help="output directory (default: %(default)s)"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    try:
        run_pipeline(args.input, args.output_dir)
    except (FileNotFoundError, ValueError) as err:
        log.error("%s", err)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
