# Palmer Penguins ETL Pipeline

DS2022 Data Project 1 — a containerized extract-transform-load pipeline.

**Purpose.** Read the Palmer Penguins measurements, clean them (types, missing
and invalid values, duplicates), convert body mass to kilograms, and save the
average body mass and flipper length for each species on each island. The
whole pipeline runs in one Docker container; results are written to a host
folder so they remain after the container exits.

## Architecture

![Architecture diagram: sample CSV on the host flows into one Docker container running Extract, Transform and Load, which writes CSV and JSON files to the host's output folder through a bind mount](assets/architecture.svg)

| Stage | Code | Responsibility |
|---|---|---|
| Extract | `src/penguins_etl/extract.py` · `extract()` | Read the CSV with every value as text; fail with a clear error if the file or a required column is missing. |
| Transform | `src/penguins_etl/transform.py` · `clean()`, `summarize()` | Apply the rules below, then group by species and island. |
| Load | `src/penguins_etl/load.py` · `load_csv()`, `load_metrics()` | Write the result CSVs and a JSON metrics file to the output folder. |
| Orchestration | `src/penguins_etl/pipeline.py` · `run_pipeline()` | Run the three stages in order, log progress, time the run. |

### Transformations

1. **Missing markers:** trim whitespace; `""`, `"NA"` and `"."` become missing.
2. **Data types:** bill, flipper and mass become numbers and `year` an integer. A value that is not a number (e.g. `abc`) or a measurement ≤ 0 is treated as missing.
3. **Duplicates:** exact duplicate rows are dropped (first copy kept).
4. **Rejection:** rows without species, island or body mass are removed and saved to `penguins_rejected.csv` with a `reject_reason`.
5. **Default value:** `sex` is standardized to `male` / `female`; anything else becomes `unknown`.
6. **New field:** `body_mass_kg = body_mass_g / 1000`.
7. **Summary:** per species and island: `penguin_count`, `avg_body_mass_kg` (3 dp), `avg_flipper_length_mm` (1 dp). Averages skip missing values.

## Requirements and configuration

Only [Docker](https://docs.docker.com/get-docker/) is needed on the host.
Python 3.13, pandas and pytest are installed inside the image from
`pyproject.toml` and the pinned `uv.lock`. No environment variables,
accounts or credentials are needed, so there is no `.env.example`.

Optional pipeline arguments: `--input PATH` (default `data/penguins.csv`) and
`--output-dir PATH` (default `output`).

## Commands

Run these from the repository root.

**Build**

```bash
docker build -t penguins-etl .
```

**Run the full pipeline on the sample data** (one command)

```bash
docker run --rm -v "$(pwd)/output:/app/output" penguins-etl
```

The sample data is copied into the image. To run on a different CSV with the
same columns, mount a data folder too:

```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" \
  penguins-etl --input data/penguins.csv --output-dir output
```

**Run all automated tests inside the container**

```bash
docker run --rm --entrypoint pytest penguins-etl -v
```

pytest prints `PASSED`/`FAILED` for each test and exits with status 1 if any
test fails (check with `echo $?`).

> On Windows PowerShell use `${PWD}` in place of `$(pwd)`. On a Linux host,
> if the container cannot write to `output/`, add
> `--user "$(id -u):$(id -g)"` to the run command.

## Output

Results are written to **`output/`** in the repository folder on the host
(mounted at `/app/output` in the container):

| File | Contents |
|---|---|
| `mass_by_species_island.csv` | The summary: one row per species and island. |
| `penguins_clean.csv` | Every kept record, with typed values and `body_mass_kg`. |
| `penguins_rejected.csv` | Rejected records and the reason. |
| `run_metrics.json` | Records read, duplicates removed, rejected, written; elapsed time. |

A copy of the expected output from the sample run is committed in
[`expected_output/`](expected_output/). Expected `mass_by_species_island.csv`:

| species | island | penguin_count | avg_body_mass_kg | avg_flipper_length_mm |
|---|---|---:|---:|---:|
| Adelie | Biscoe | 44 | 3.71 | 188.8 |
| Adelie | Dream | 56 | 3.688 | 189.7 |
| Adelie | Torgersen | 51 | 3.706 | 191.2 |
| Chinstrap | Dream | 68 | 3.733 | 195.8 |
| Gentoo | Biscoe | 123 | 5.076 | 217.2 |

Expected run metrics: 344 records read, 0 duplicates, 2 rejected (the two
penguins with no measurements), 342 written, 5 summary rows. The log printed
by the run:

```
INFO Extracted 344 records from data/penguins.csv
INFO Transformed: 0 duplicates removed, 2 rejected, 342 kept, 5 summary groups
INFO Wrote output/penguins_clean.csv
INFO Wrote output/penguins_rejected.csv
INFO Wrote output/mass_by_species_island.csv
INFO Finished in 0.021 s
```

## Tests

`tests/test_pipeline.py` runs against a small fixed input,
`tests/fixtures/sample_penguins.csv` (8 rows: 4 valid, 1 duplicate, 1 all-`NA`,
1 with mass `abc`, 1 with mass `-3500`, plus a missing flipper length and sex).

| Required case | Test | Expected result |
|---|---|---|
| Extraction | `test_extract_reads_all_records_and_fields` | 8 records, the 8 columns, first row read exactly |
| Extraction (error) | `test_extract_missing_file_raises_clear_error` | `FileNotFoundError` |
| Transformation | `test_transform_converts_types_dedupes_and_computes_kg` | 1 duplicate removed; masses 3.75, 3.8, 4.5, 5.1 kg |
| Transformation | `test_transform_summary_values` | Adelie/Torgersen: 2 penguins, 3.775 kg, 183.5 mm |
| Invalid or missing data | `test_invalid_and_missing_values_are_rejected_or_defaulted` | 3 rows rejected (`NA`, `abc`, `-3500`); missing sex → `unknown` |
| Loading | `test_load_writes_expected_fields_and_values` | Saved CSV has the summary columns and exact values |
| Complete pipeline | `test_complete_pipeline_produces_expected_output` | Summary file equals `tests/fixtures/expected_summary.csv`; metrics 8 / 1 / 3 / 4 |

## Repository layout

```
├── Dockerfile
├── pyproject.toml, uv.lock      dependencies (pandas; pytest in the dev group)
├── data/penguins.csv            sample input (344 rows)
├── src/penguins_etl/            extract.py, transform.py, load.py, pipeline.py
├── tests/                       test_pipeline.py and fixtures/
├── expected_output/             output of the sample run
├── output/                      written by the pipeline (git-ignored)
└── assets/architecture.svg      architecture diagram (PNG copy alongside)
```

## Running without Docker (optional, for development)

```bash
uv sync
uv run pytest -v
PYTHONPATH=src uv run python -m penguins_etl.pipeline
```

## Credits

- **Data:** Palmer Penguins, collected by Dr. Kristen Gorman and the Palmer
  Station Long Term Ecological Research (LTER) Program, distributed in the
  [`palmerpenguins`](https://allisonhorst.github.io/palmerpenguins/) package by
  Allison Horst, Alison Hill and Kristen Gorman (2020), released under
  [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). File used:
  [`penguins.csv`](https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv).
  Original study: Gorman KB, Williams TD, Fraser WR (2014), *PLoS ONE* 9(3):
  e90081, doi:10.1371/journal.pone.0090081.
- **Code:** written for DS2022 (Fall 2026) using
  [pandas](https://pandas.pydata.org/), [pytest](https://pytest.org/) and
  [uv](https://docs.astral.sh/uv/). Dockerfile pattern follows Lab 09.
- **License:** code under the [MIT License](LICENSE); data under CC0 1.0.
