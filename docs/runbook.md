# Operator Triage Runbook (`telemcheck`)

When `telemcheck run` returns exit code `1`, open `out/report.md` and follow the procedure for the triggered check:

1. **`unconfigured_channel`**: Fail-closed trigger. Do not clear the pass. Add channel thresholds via `calibrate` or manual engineering review and commit the updated `checks.yaml`.
2. **`bad_data` / `bad_timestamps`**: Ground-station frame drop, packet corruption, or out-of-order telemetry replay. Inspect raw telemetry packets before evaluating sensor health.
3. **`limits` (`ALARM` / `WARN`)**: Check spacecraft attitude/power mode and eclipse transitions. Compare against sibling CADC channels (e.g., `CADC0872`–`CADC0874`).
4. **`rate_of_change`**: Sudden step change. Check command history log for attitude maneuvers or load switching at the reported sample index.
5. **`flatline`**: Stuck ADC or latched sensor register. Check subsystem housekeeping status and consider a sensor power-cycle if corroborated.
6. **`gaps`**: Missing telemetry frames during segment window. Verify downlink packet sequence counters.
7. **`spike`**: Single-sample glitch or SEU (Single Event Upset). Check whether `robust_z` excursion is isolated to 1–2 samples or accompanied by `rate_of_change` alarms.
