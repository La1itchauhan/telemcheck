# Spacecraft Anomaly Report — Sample Ops Entry

- **Mission**: ESA OPS-SAT CubeSat (OPS-SAT-AD Benchmark)
- **Segment / Channel**: Segment `437` / `CADC0884`
- **Detection Tool**: `telemcheck v1.0.0`
- **Primary Finding**: `spike` ALARM at sample index `61` (`robust_z = 41.87 > 29.88`)

## Observation
During test-split verification (`out/report.md`), segment `437` triggered a `spike` ALARM at index `61` where the robust MAD z-score reached `41.87`, exceeding the nominal `CADC0884` calibration threshold of `29.88`.

## Operational Impact & Recommendation
- **Impact**: High-amplitude localized telemetry excursion isolated within segment `437`.
- **Action**: Correlate timestamp around index `61` with spacecraft attitude maneuver logs and ADC housekeeping counters; inspect `out/plots/segment_437.png` (or re-run with higher `--max-plots` to render segments beyond the first 20).
