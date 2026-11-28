# `telemcheck` — Explainable Rule-Based Satellite Telemetry Checker

[![CI](https://github.com/La1itchauhan/telemcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/La1itchauhan/telemcheck/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/Python-3.11-blue.svg)
![Tests](https://img.shields.io/badge/Tests-45%20Passed%20(0%20Skipped)-brightgreen.svg)

`telemcheck` is a deterministic, leakage-free telemetry validation and anomaly triage CLI built for multi-channel spacecraft housekeeping time series and validated on the **ESA OPS-SAT-AD** CubeSat dataset ([Zenodo 15108715](https://zenodo.org/records/15108715)).

Instead of opaque black-box anomaly scores, every flagged segment returns exact rule provenance, sample indices, observed vs. threshold values, fail-closed CLI exit codes, deterministic Markdown reports (`report.md`), and per-segment diagnostic PNG plots.

---

## Local Build & Test Verification

Executed locally inside an isolated Python `3.11.9` `.venv` against the full `303,493`-row OPS-SAT-AD dataset (`2,123` segments across `9` telemetry channels):

![Local Build and Test Verification](docs/assets/local_build_terminal.png)

![OPS-SAT-AD Benchmark and Report Summary](docs/assets/report_preview.png)

---

## Real ESA OPS-SAT-AD Benchmark (`n = 529` Test Segments)

All thresholds in `checks.yaml` are calibrated **exclusively** on nominal training segments (`train=1, anomaly=0`, `1,273` segments)—zero anomaly labels (`anomaly=1`) or test segments (`train=0`) are seen during calibration.

| Method | Supervision | Precision | Recall | F1 | MCC | Explainable? |
| :--- | :---: | ---: | ---: | ---: | ---: | :---: |
| Official `IForest` (default, `modeling_examples.ipynb`) | Unsupervised | `0.400` | `0.195` | `0.262` | `0.155` | No |
| Official `IForest` (`contamination=0.2`, `modeling_examples.ipynb`) | Unsupervised | `0.295` | **`0.814`** | `0.433` | `0.238` | No |
| **`telemcheck` (Nominal-calibrated rules)** | **Nominal-only** | **`0.9032`** | `0.7434` | **`0.8155`** | **`0.7771`** | **Yes** |

- **Test Split Confusion Matrix (`metrics.json`):** `TP = 84`, `FP = 9`, `FN = 29`, `TN = 407` (`529` total segments: `416` nominal, `113` anomalous)
- **Dataset Schema Finding ([NOTES.md](NOTES.md)):** In OPS-SAT-AD's `segments.csv`, the `label` column stores the constant task tag `"anomaly"` across every row, while the binary ground truth (`0`/`1`) resides in the `anomaly` column. `telemcheck.loader` prefers `anomaly` when present and falls back to `label` on generic CSVs.

### Per-Check Attribution (`evaluate` output)

| Check | ALARM Segments (`out/report.md`) | WARN Segments | True Anomalies Caught | False Alarms Caused |
| :--- | ---: | ---: | ---: | ---: |
| `rate_of_change` | 69 | 0 | 68 | 1 |
| `flatline` | 51 | 0 | 51 | 0 |
| `limits` | 11 | 57 | 11 | 0 |
| `spike` | 17 | 0 | 10 | 7 |
| `gaps` | 4 | 0 | 3 | 1 |
| `bad_data` | 0 | 0 | 0 | 0 |
| `bad_timestamps` | 0 | 0 | 0 | 0 |

---

## Sample Diagnostic Plots (Real OPS-SAT-AD Flagged Segments)

| `rate_of_change` ALARM (Seg `13`, `CADC0872`) | `flatline` ALARM (Seg `31`, `CADC0872`) |
| :---: | :---: |
| ![Segment 13 Rate of Change](docs/assets/plot_segment_13_roc.png) | ![Segment 31 Flatline](docs/assets/plot_segment_31_flatline.png) |

| `gaps` ALARM (Seg `235`, `CADC0892` — `125s` gap / `25.0x` median `dt`) |
| :---: |
| ![Segment 235 Gaps](docs/assets/plot_segment_235_gaps.png) |

---

## Complete Feature & Rule List

### Integrity Gates & Signal Checks (`telemcheck/checks.py`)
1. **`bad_data` (Gate 1 — `ALARM`)**: Enforces `len(values) >= min_points` (default `3`) and `np.isfinite(values)` (`NaN`, `Inf`, non-numeric text). Halts signal checks on corrupted segments without crashing.
2. **`bad_timestamps` (Gate 2 — `ALARM`)**: Checks finite and strictly increasing timestamps (`dt > 0`). When violated, time-derivative checks (`rate_of_change`, `gaps`) are safely bypassed.
3. **`limits` (`WARN` / `ALARM`)**: Per-channel inclusive bounds—values outside `[yellow_low, yellow_high]` emit `WARN` (`OK` verdict unless an `ALARM` occurs); values outside `[red_low, red_high]` emit `ALARM`.
4. **`rate_of_change` (`ALARM`)**: Time-normalized slew rate (`|dv| / dt > roc_max`), invariant across OPS-SAT-AD's mixed `1s` and `5s` sampling rates.
5. **`flatline` (`ALARM`)**: Flags consecutive constant sensor runs of length `>= flat_min_points` (stuck ADC / latched register).
6. **`gaps` (`ALARM`)**: Flags missing telemetry frames where `dt / median(dt) > gap_factor`.
7. **`spike` (`ALARM`)**: Flags transient excursions via robust MAD z-score `|x - median| / (1.4826 * MAD) > spike_z` (safely skipped and logged when `MAD == 0`, as `flatline` covers constant runs).
8. **`unconfigured_channel` (`ALARM`, fail-closed)**: Flags any segment whose channel is absent from `checks.yaml` (`no checks configured (unverified)`).

### Leakage-Free Calibration (`telemcheck/calibrate.py`)
- Filters strictly to segments where `is_train is not False` and `label in (None, 0)`.
- Enforces at least `3` nominal training segments per channel (`CADC0890` has exact `3`; `CADC0886` has `5`).
- Computes per-channel thresholds:
  - `yellow_low` / `yellow_high`: `0.5th` / `99.5th` percentiles of finite nominal points.
  - `red_low` / `red_high`: nominal `min - 0.05 * range` and `max + 0.05 * range`.
  - `roc_max`, `gap_factor`, `spike_z`: `99.9th` percentile of per-segment nominal maxima.
  - `flat_min_points`: `max(3, ceil(1.5 * longest_nominal_constant_run))`.

### CLI Subcommands & Fail-Closed Exit Codes (`telemcheck/__main__.py`)
- `calibrate`: Infers `checks.yaml` from nominal training segments.
- `run`: Evaluates segments (`--split all|train|test`), writes deterministic `report.md` (with config SHA-256 hash) and up to `--max-plots` diagnostic PNGs.
  - Exit **`0`**: All segments `OK` (`WARN`s alone still return `0`).
  - Exit **`1`**: One or more segments `FLAGGED` with `ALARM`.
  - Exit **`2`**: Invalid CLI arguments, missing files, invalid YAML/schema, or evaluation on unlabelled data.
- `evaluate`: Scores predictions against ground-truth labels and outputs `metrics.json` (`precision`, `recall`, `f1`, `mcc`, confusion matrix, `per_check` attribution) with safe zero-division handling.

---

## Repository Architecture & Inventory

```text
telemcheck/
├── .github/workflows/ci.yml      # GitHub Actions CI (Python 3.11 + pytest)
├── .gitignore                    # Excludes data/, *.csv, out/, checks.yaml, metrics.json, .venv/
├── pytest.ini                    # Configures pythonpath = . tests
├── requirements.txt              # numpy, pandas, PyYAML, matplotlib, pytest
├── checks.example.yaml           # Example calibrated CADC0872 rule block
├── NOTES.md                      # Day-0 OPS-SAT-AD schema & channel inspection notes
├── docs/
│   ├── assets/                   # Local build & report screenshots + OPS-SAT diagnostic plots
│   ├── anomaly_report_sample.md  # Sample operator anomaly write-up (Segment 437 / CADC0884)
│   ├── error_analysis.md         # FP/FN breakdown across the 529-segment test split
│   └── runbook.md                # Per-check operator triage procedures
├── telemcheck/
│   ├── __init__.py               # Package version (v1.0.0)
│   ├── __main__.py               # CLI entrypoint (calibrate, run, evaluate)
│   ├── loader.py                 # Low-memory CSV loader, dual anomaly/label support, ISO-8601 seconds parser
│   ├── checks.py                 # Gate 1/2 integrity checks + 5 signal rule checks
│   ├── runner.py                 # Config validation (SHA-256) + fail-closed segment evaluator
│   ├── calibrate.py              # Nominal-only percentile threshold calibration
│   ├── metrics.py                # Precision, Recall, F1, MCC, and per-check attribution
│   └── report.py                 # Byte-deterministic Markdown report & Matplotlib PNG plotter
└── tests/
    ├── conftest.py               # Deterministic segment builders & fault injectors
    ├── test_loader.py            # L-01..L-06 (CSV loading, constant-label checks, ISO timestamps, OPS-SAT schema)
    ├── test_checks.py            # C-01..C-13 (all gates, inclusive limits, dt invariance, MAD=0, sorting)
    ├── test_runner.py            # R-01..R-05 (OK/FLAGGED precedence, unconfigured fail-closed, immutability)
    ├── test_calibrate.py         # K-01..K-04 (nominal rules, anomaly exclusion, test-leakage prevention)
    ├── test_metrics.py           # M-01..M-05 (confusion matrix math, zero-denom & inverted edge cases)
    ├── test_report.py            # P-01..P-03, D-01 (report sections, plot caps, byte-for-byte determinism)
    └── test_cli.py               # X-01..X-05, S-01..S-03 (exit codes 0/1/2, help, live OPS-SAT-AD smoke tests)
```

---

## Quickstart & Usage

### 1. Local Installation
```bash
git clone https://github.com/La1itchauhan/telemcheck.git
cd telemcheck

python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run Test Suite (`45 passed`)
```bash
# Runs 42 synthetic unit/CLI/determinism tests (plus S-01..S-03 when data/segments.csv is present)
pytest -q
```

### 3. Run on Real OPS-SAT-AD Telemetry
Download `segments.csv` from [Zenodo (DOI: 10.5281/zenodo.12588359 / Record 15108715)](https://zenodo.org/records/15108715) and place it at `data/segments.csv`:

```bash
# Calibrate thresholds strictly on nominal train segments
python -m telemcheck calibrate --data data/segments.csv --out checks.yaml

# Run rule verification on the test split (writes out/report.md + out/plots/*.png)
python -m telemcheck run --data data/segments.csv --config checks.yaml --split test --out out/

# Evaluate precision, recall, F1, and MCC against ground-truth labels
python -m telemcheck evaluate --data data/segments.csv --config checks.yaml --split test --out metrics.json
```
