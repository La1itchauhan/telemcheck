# Empirical Error Analysis (OPS-SAT-AD Test Split, `n = 529`)

Evaluated using frozen [`results/checks.yaml`](../results/checks.yaml) (`python -m telemcheck evaluate --data data/segments.csv --config results/checks.yaml --split test --out results/metrics.json`):

- **Threshold Freeze Note:** All calibration percentiles (`0.5`/`99.5` yellow bounds, `5%` range red margin, `99.9th` percentile `roc_max`/`gap_factor`/`spike_z`, `1.5x` max nominal run for `flatline`) were fixed prior to scoring `data/segments.csv`. The only code change triggered by inspecting `data/segments.csv` was in `loader.py` (`anomaly` vs. constant `'anomaly'` `label` tag); no thresholds were tuned after viewing test results.
- **Aggregate Metrics:** `TP = 84`, `FP = 9`, `FN = 29`, `TN = 407`
  - **Precision:** `0.9032` (`95% Wilson CI: 0.826–0.948`)
  - **Recall:** `0.7434` (`95% Wilson CI: 0.656–0.815`)
  - **F1:** `0.8155` | **MCC:** `0.7771`

---

## 1. False Positives (`9` Segments Flagged Incorrectly)

All `9` false-positive segment IDs recorded in `results/metrics.json` (`437`, `710`, `749`, `820`, `903`, `952`, `977`, `1030`, `1158`) were inspected directly, and plots for `437`, `710`, `749`, `820`, and `903` were visually reviewed:

### Cause A: Eclipse-Baseline Collapse of Segment MAD (`7 / 9` FPs)
- **Segments:** `437` (`CADC0884`, `robust_z = 41.87 > 29.88` at index `61`), `710` (`CADC0884`, `192.36 > 29.88` at index `19`), `903` (`CADC0892`, `247.67 > 186.19` at index `147`), `952` (`CADC0892`, `526.96 > 186.19` at index `79`), `977` (`CADC0892`, `552.56 > 186.19` at index `199`), `1030` (`CADC0873`, `2.88 > 2.80` at index `1`), `1158` (`CADC0894`, `447.12 > 353.50` at index `19`).
- **Observed Signal Behavior (from plots of `437`, `710`, `903`):** These are clean, smooth orbital illumination bell curves flanked by long `0.0` eclipse tails. Because eclipse (`0.0`) spans more than half the window, segment-level `median` drops to `~0.0` and segment-level `MAD` collapses (`0.0013`–`0.0165`), inflating `|x - median| / (1.4826 * MAD)` across the normal sunlit curve rather than a sharp spike. *(In `1030`, `MAD` was `3.03e-6` and `robust_z` barely crossed `2.88 > 2.80` at index `1`.)*

### Cause B: Tight Sampling/Slew Tail Thresholds (`2 / 9` FPs)
- **Segment `749` (`CADC0874`, `gaps`):** Visually smooth orbital curve sampled at `5s` median `dt`; one `7s` step (`1.40x` median) at index `53` exceeded the tight calibrated `gap_factor = 1.20`.
- **Segment `820` (`CADC0886`, `rate_of_change`):** Visually smooth orbital bell curve (`CADC0886` had only `5` nominal training segments for calibration), where the steepest descent at index `19` reached `0.02826/s` vs. `roc_max = 0.02786/s` (`+1.4%` above threshold).

---

## 2. False Negatives (`29` Anomalous Segments Missed)

Visual inspection of `5` representative missed anomalies (`81`, `458`, `817`, `861`, `937`) revealed concrete waveform failures that stay inside static global bounds:

1. **Segment `81` (`CADC0872` — mini-glitches inside sine wave):** Plot shows a smooth sinusoidal arc punctuated by `4` brief upward glitches (`~76s`, `106s`, `136s`, `176s`) and a small step (`~162s`). It triggered a `limits` `WARN` (`4.559e-05 > yellow_high 4.434e-05`) but stayed below `red_high` (`5.499e-05`), `max_roc` was `8.88e-06 < 1.015e-05`, and global `MAD` across the full sine span suppressed `robust_z` to `1.18 < 4.49`.
2. **Segment `458` (`CADC0873` — brief zero-dropout notch):** Plot shows a clean sine curve that drops abruptly to a `0.0` notch near the end (`~196–200s`, `~5` samples) before recovering. Because `CADC0873` calibrated `flat_min_points = 24` (`1.5x` the longest nominal run of `16`), a `5`-sample flatline notch went unflagged, while edge `|dv|/dt = 8.53e-06` stayed under `roc_max = 1.043e-05`.
3. **Segment `817` (`CADC0886` — multi-humped distorted envelope):** Plot shows an oscillatory triple-humped envelope peaking at `0.383`, dipping to `0.27` (`~70s`) and rebounding twice (`~90s`, `135s`) rather than a clean unimodal solar pass. Amplitude and slew stayed well inside `[red_low, red_high]` (`[-0.036, 0.757]`) and `roc_max` (`0.0154 < 0.0279`).
4. **Segment `861` (`CADC0892` — attenuated low-amplitude plateau):** Plot shows eclipse `0.0` tails framing a flat, low-amplitude plateau peaking at only `0.116` (`~52–103s`) instead of normal illumination heights (`~1.0–1.5`). Because `0.0` is inside nominal bounds (`yellow_low = 0.0`) and `flat_min_points = 222` (reflecting long nominal eclipses), low-power shapes generate zero alarms.
5. **Segment `937` (`CADC0892` — asymmetric double-peaked illumination profile):** Plot shows an asymmetric main lobe peaking at `0.499` (`~95s`) followed by a secondary shoulder (`~0.30` around `205s`) between `0.0` eclipse tails—wholly within `[red_low, red_high]` (`[-0.079, 1.649]`) with `max_roc = 0.0518 < 0.148`.

---

## 3. Channel Breakdown (`results/metrics.json`)

Strongest channels were `CADC0874` (`F1 = 0.979`, `TP=23, FP=1, FN=0`), `CADC0873` (`F1 = 0.877`, `TP=25, FP=1, FN=6`), `CADC0872` (`F1 = 0.857`, `TP=24, FP=0, FN=8`), and `CADC0888` (`F1 = 0.800`, `TP=8, FP=0, FN=4`), while pulsed/eclipse-heavy photodiode channels `CADC0884`, `CADC0892`, and `CADC0894` drove `6` of `9` FPs and `10` of `29` FNs.

**Actionable Future Mitigations (not applied post-freeze to preserve test integrity):**
1. Compute `spike` over a local rolling median/MAD instead of full-segment MAD to fix both eclipse-baseline collapse (`437`, `710`, `903`) and wide-sine masking (`81`).
2. Split `flatline` checks for non-zero latched values vs. baseline-zero eclipse periods so short mid-pass dropouts (`458`) are caught without flagging normal orbital eclipses.
