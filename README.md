# `telemcheck` — Explainable Rule-Based Satellite Telemetry Checker

[![CI](https://github.com/La1itchauhan/telemcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/La1itchauhan/telemcheck/actions/workflows/ci.yml)
![Python 3.11 | 3.12](https://img.shields.io/badge/Python-3.11%20%7C%203.12-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

`telemcheck` is a deterministic telemetry verification and anomaly triage CLI for spacecraft housekeeping time series, evaluated on the **ESA OPS-SAT-AD** CubeSat dataset ([Zenodo 15108715](https://zenodo.org/records/15108715)).

Instead of unexplainable anomaly scores, every flagged segment reports the exact violated rule, sample index range, observed vs. threshold values, fail-closed CLI exit codes (`0`/`1`/`2`), Markdown reports, and diagnostic PNG plots.

---

## OPS-SAT-AD Benchmark (`n = 529` Test Segments)

All rule thresholds in [`results/checks.yaml`](results/checks.yaml) were calibrated **only on nominal training segments** (`train=1, anomaly=0`, `1,273` segments out of `1,594` train / `529` test). Because training selects nominal segments using ground-truth labels without training on anomaly classes, the method is **semi-supervised (nominal-only calibration)**.

| Method | Supervision | Precision | Recall | F1 | MCC | Explainable? |
| :--- | :---: | ---: | ---: | ---: | ---: | :---: |
| Official `IForest` (default, `modeling_examples.ipynb`) | Unsupervised | `0.400` | `0.195` | `0.262` | `0.155` | No |
| Official `IForest` (`contamination=0.2`, `modeling_examples.ipynb`) | Unsupervised | `0.295` | **`0.814`** | `0.433` | `0.238` | No |
| **`telemcheck` ([`results/metrics.json`](results/metrics.json))** | **Semi-supervised (nominal-only)** | **`0.9032`** | `0.7434` | **`0.8155`** | **`0.7771`** | **Yes** |
| Official `AdaBoostClassifier` (`modeling_examples.ipynb`) | Supervised | `0.890` | `0.788` | `0.836` | `0.797` | Partial |

- **95% Wilson Confidence Intervals (`n = 529` test split, `TP=84, FP=9, FN=29, TN=407`):**
  - **Precision:** `0.9032` (`84 / 93`, `95% CI: 0.826–0.948`)
  - **Recall:** `0.7434` (`84 / 113`, `95% CI: 0.656–0.815`)
- **Why this comparison matters:** `telemcheck` tracks close to the supervised `AdaBoost` baseline (`0.816` vs. `0.836` F1) while using zero anomaly labels in its rules and pinning every alarm to an inspectable physical check and sample index.
- **Provenance & Freeze Note:** Calibration percentiles were fixed before evaluating OPS-SAT-AD. After downloading `segments.csv`, the only code adjustment made before scoring was in [`telemcheck/loader.py`](telemcheck/loader.py) to read the binary `anomaly` column (`label` holds the constant tag `"anomaly"` across all `303,493` rows). No thresholds were tuned on test results. (Post-evaluation code changes added `--version`, directory/unexpected-exception exit code `2` guards, Wilson CIs, and `per_channel` / FP/FN ID reporting.)

---

## Verbatim Local Run Output

Captured locally on Python `3.11.9` against `data/segments.csv` (`303,493` rows, `2,123` segments):

```text
$ python -m telemcheck calibrate --data data/segments.csv --out results/checks.yaml
Calibrated 9 channel(s) -> results/checks.yaml
$ python -m telemcheck run --data data/segments.csv --config results/checks.yaml --split test --out out/
Checked 529 segments (93 flagged). Report: out\report.md
# exit code: 1
$ python -m telemcheck evaluate --data data/segments.csv --config results/checks.yaml --split test --out results/metrics.json
F1: 0.8155 | Precision: 0.9032 (95% CI 0.826-0.948) | Recall: 0.7434 (95% CI 0.656-0.815) | MCC: 0.7771
$ pytest -q
..................................................                       [100%]
50 passed in 10.40s
```

*Note on test counts: `data/segments.csv` is hosted on Zenodo and gitignored. In GitHub Actions CI, `47` unit/CLI/determinism tests pass and `3` OPS-SAT-AD smoke tests (`S-01..S-03`) skip cleanly when `data/segments.csv` is absent; locally with `data/segments.csv` present, all `50` pass.*

---

## Visual Proof (Summary Graphic & Matplotlib Segment Plots)

Summary graphic built from `out/report.md` and [`results/metrics.json`](results/metrics.json):

![OPS-SAT-AD Benchmark Summary Graphic](docs/assets/report_preview.png)

Real Matplotlib diagnostic charts generated directly by `telemcheck run` on OPS-SAT-AD test segments:

| `rate_of_change` ALARM (Seg `13`, `CADC0872`) | `flatline` ALARM (Seg `31`, `CADC0872`) |
| :---: | :---: |
| ![Segment 13 Rate of Change](docs/assets/plot_segment_13_roc.png) | ![Segment 31 Flatline](docs/assets/plot_segment_31_flatline.png) |

| `gaps` ALARM (Seg `235`, `CADC0892` — `125s` gap / `25.0x` median `dt`) |
| :---: |
| ![Segment 235 Gaps](docs/assets/plot_segment_235_gaps.png) |

---

## Rules & Documentation

- **[`docs/design.md`](docs/design.md)**: Full 8-check rule pipeline (`bad_data`, `bad_timestamps`, `limits`, `rate_of_change`, `flatline`, `gaps`, `spike` with debug-logged zero-MAD skip, `unconfigured_channel`), calibration formulas, exit codes (`0`/`1`/`2`), repository tree, and `50`-test inventory.
- **[`docs/error_analysis.md`](docs/error_analysis.md)**: Plot-grounded inspection of all `9` false positives (`7/9` caused by eclipse-tail MAD collapse on `CADC0884`/`CADC0892`/`CADC0894`) and `5` missed anomalies (`81`, `458`, `817`, `861`, `937`).
- **[`docs/runbook.md`](docs/runbook.md)** & **[`docs/anomaly_report_sample.md`](docs/anomaly_report_sample.md)**: Operator triage SOPs and sample anomaly report.
- **[`NOTES.md`](NOTES.md)**: Day-0 OPS-SAT-AD schema inspection notes (`1,594` train / `529` test = `2,123` segments).
- **[`results/checks.yaml`](results/checks.yaml)** & **[`results/metrics.json`](results/metrics.json)**: Committed frozen channel thresholds and full test-split evaluation telemetry.

---

## Quickstart

```bash
git clone https://github.com/La1itchauhan/telemcheck.git
cd telemcheck

python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate
pip install -r requirements.txt  # or requirements-lock.txt for exact versions

pytest -q
```

To reproduce the OPS-SAT-AD benchmark, download `segments.csv` from [Zenodo 15108715](https://zenodo.org/records/15108715) into `data/segments.csv` and run:

```bash
python -m telemcheck calibrate --data data/segments.csv --out results/checks.yaml
python -m telemcheck run --data data/segments.csv --config results/checks.yaml --split test --out out/
python -m telemcheck evaluate --data data/segments.csv --config results/checks.yaml --split test --out results/metrics.json
```
