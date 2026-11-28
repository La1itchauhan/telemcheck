# Error Analysis (OPS-SAT-AD Test Split, n = 529)

Evaluated via `python -m telemcheck evaluate --data data/segments.csv --config checks.yaml --split test --out metrics.json`:

- **Confusion matrix**: `TP = 84`, `FP = 9`, `FN = 29`, `TN = 407`
- **Precision**: `0.9032` | **Recall**: `0.7434` | **F1**: `0.8155` | **MCC**: `0.7771`

## Per-Check Attribution

| Check | True Anomalies Caught | False Alarms Caused |
| :--- | ---: | ---: |
| `rate_of_change` | 68 | 1 |
| `flatline` | 51 | 0 |
| `limits` | 11 | 0 |
| `spike` | 10 | 7 |
| `gaps` | 3 | 1 |

## False Positives (9 Nominal Segments Flagged)
- **`spike` accounts for 7 of 9 false alarms**: When a nominal segment has low variance over most of its window (`MAD` is small), small transient jitter or step transitions exceed the calibrated `spike_z` percentile.
- **Minor sampling/rate variance (`gaps`: 1, `rate_of_change`: 1)**: Slight tail excursions beyond the 99.9th training percentile.

## False Negatives (29 Anomalous Segments Missed)
- **Shape / contextual anomalies**: Subtle waveform distortions, frequency shifts, or gradual drifts that remain inside per-channel amplitude (`limits`), slew (`rate_of_change`), and constant-run (`flatline`) bounds are not flagged by static single-channel rules.
