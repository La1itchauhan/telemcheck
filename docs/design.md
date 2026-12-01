# `telemcheck` Design & Architecture Reference

## 1. Rule Pipeline (`telemcheck/checks.py`)

Checks run per segment in deterministic order:

1. **`bad_data` (Gate 1 — `ALARM`)**: Enforces `len(values) >= min_points` (default `3`) and `np.isfinite(values)` (`NaN`, `Inf`, or non-numeric coerced text). Halts all downstream signal checks for that segment without mutating arrays.
2. **`bad_timestamps` (Gate 2 — `ALARM`)**: Verifies finite and strictly increasing timestamps (`dt > 0`). When violated, time-derivative checks (`rate_of_change`, `gaps`) are bypassed.
3. **`limits` (`WARN` / `ALARM`)**: Inclusive per-channel bounds:
   - `WARN` if `yellow_high < x <= red_high` or `red_low <= x < yellow_low`.
   - `ALARM` if `x > red_high` or `x < red_low`.
4. **`rate_of_change` (`ALARM`)**: Time-normalized slew rate `|dv| / dt > roc_max`, invariant across OPS-SAT-AD's mixed `1s` and `5s` sampling intervals.
5. **`flatline` (`ALARM`)**: Consecutive identical sensor readings of length `>= flat_min_points`.
6. **`gaps` (`ALARM`)**: Telemetry sampling gap `dt / median(dt) > gap_factor`.
7. **`spike` (`ALARM`)**: Robust MAD z-score `|x - median| / (1.4826 * MAD) > spike_z`. When `MAD == 0.0` (constant segment), `spike` logs a `debug`-level message and skips safely (`flatline` covers constant runs).
8. **`unconfigured_channel` (`ALARM`, fail-closed)**: Any segment whose channel is missing from `checks.yaml` is flagged with `no checks configured (unverified)`.

---

## 2. Nominal-Only Calibration (`telemcheck/calibrate.py`)

`calibrate_thresholds()` strictly filters to training segments (`is_train is not False`) that are nominal (`label in (None, 0)`):

- Minimum sample discipline: raises `ValueError` if any channel has fewer than `min_nominal_segments = 3` nominal training segments (`CADC0890` has `3`, `CADC0886` has `5`).
- `yellow_low` / `yellow_high`: `0.5th` / `99.5th` percentiles of finite nominal points.
- `red_low` / `red_high`: `min - 0.05 * range` and `max + 0.05 * range` (`margin = 1.0` if `range == 0`).
- `roc_max`, `gap_factor`, `spike_z`: `99.9th` percentile of per-segment nominal maxima.
- `flat_min_points`: `max(3, ceil(1.5 * longest_nominal_constant_run))`.

---

## 3. CLI Subcommands & Exit Codes (`telemcheck/__main__.py`)

- `calibrate --data CSV --out YAML`: Infers thresholds from nominal train segments.
- `run --data CSV --config YAML --split all|train|test --out DIR [--max-plots 20]`: Evaluates segments and writes deterministic `report.md` (with config SHA-256 digest) and diagnostic PNG plots.
- `evaluate --data CSV --config YAML --split all|train|test --out metrics.json`: Scores predictions against ground-truth segment labels, emitting confusion counts, `precision` / `recall` 95% Wilson CIs, `f1`, `mcc`, `per_check` attribution, `per_channel` metrics, `fp_segments`, and `fn_segments`.
- `--version`: Prints `telemcheck 1.0.0` and exits `0`.

**Exit codes (fail-closed):**
- **`0`**: All segments `OK` (`WARN` findings alone still exit `0`).
- **`1`**: At least one segment `FLAGGED` with an `ALARM` finding.
- **`2`**: CLI argument error, missing/directory path, malformed YAML/CSV, missing label during `evaluate`, or any unexpected exception.

---

## 4. Repository Layout & Test Suite (`50` Tests)

```text
telemcheck/
├── .github/workflows/ci.yml      # GitHub Actions CI matrix (Python 3.11 & 3.12)
├── LICENSE                       # MIT License
├── NOTES.md                      # Day-0 OPS-SAT-AD inspection notes (303,493 rows, 2,123 segs)
├── checks.example.yaml           # Example single-channel config (CADC0872)
├── results/
│   ├── checks.yaml               # Calibrated thresholds across all 9 OPS-SAT channels
│   └── metrics.json              # Frozen test-split metrics, per-channel breakdown, FP/FN IDs
├── docs/
│   ├── assets/                   # OPS-SAT diagnostic PNGs & report summary graphic
│   ├── anomaly_report_sample.md  # Sample triage report entry (Segment 437 / CADC0884)
│   ├── design.md                 # This architecture & rule reference
│   ├── error_analysis.md         # Empirical error analysis grounded in FP/FN plot inspection
│   └── runbook.md                # Per-check operator triage procedures
├── telemcheck/
│   ├── __init__.py               # Version 1.0.0
│   ├── __main__.py               # CLI entrypoint & exit-code boundary
│   ├── loader.py                 # Low-memory CSV loader, dual anomaly/label target support
│   ├── checks.py                 # Integrity gates & 5 signal rule checks
│   ├── runner.py                 # YAML schema validation + fail-closed evaluator
│   ├── calibrate.py              # Nominal-only percentile calibration
│   ├── metrics.py                # Precision/Recall + 95% Wilson CIs, F1, MCC, per-channel
│   └── report.py                 # Byte-deterministic Markdown report & Matplotlib plotter
└── tests/                        # 47 unit/CLI/determinism tests + 3 real-data smoke tests (S-01..S-03)
```

| Suite | IDs Covered | Scope |
| :--- | :--- | :--- |
| `tests/test_loader.py` | `L-01..L-06` | Segment grouping, schema errors, constant labels, ISO-8601 seconds, `anomaly` target |
| `tests/test_checks.py` | `C-01..C-13` | Integrity gates, inclusive boundaries, `dt` invariance, flatline, gaps, `MAD=0`, sorting |
| `tests/test_runner.py` | `R-01..R-05` | `OK`/`FLAGGED` precedence, unconfigured channel fail-closed, array immutability |
| `tests/test_calibrate.py` | `K-01..K-04` | Nominal percentile inference, anomaly/test exclusion, `<3` segment guard |
| `tests/test_metrics.py` | `M-01..M-08` | Confusion matrix math, zero guards, Wilson 95% CIs, `per_channel`, `fp_segments`/`fn_segments` |
| `tests/test_report.py` | `P-01..P-03`, `D-01` | Report sections, count sync, `--max-plots` cap, byte-for-byte determinism |
| `tests/test_cli.py` | `X-01..X-07`, `S-01..S-03` | Exit codes `0`/`1`/`2`, directory/exception guards, `--version`, live OPS-SAT smoke tests |
