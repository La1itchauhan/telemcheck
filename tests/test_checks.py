from dataclasses import replace
from typing import Any, Dict

import numpy as np

from telemcheck.checks import (
    check_bad_data,
    check_bad_timestamps,
    check_flatline,
    check_gaps,
    check_limits,
    check_rate_of_change,
    check_spike,
    run_all_checks,
)
from conftest import inject_flatline, inject_gap, inject_nan, inject_spike, make_segment


def test_C01_nan_inf_or_text_in_values() -> None:
    seg_nan = inject_nan(make_segment(20), index=7)
    findings = check_bad_data(seg_nan)
    assert len(findings) == 1
    assert findings[0].severity == "ALARM"
    assert findings[0].start_index == 7

    vals_inf = make_segment(20).values.copy()
    vals_inf[12] = np.inf
    seg_inf = replace(make_segment(20), values=vals_inf)
    findings_inf = check_bad_data(seg_inf)
    assert len(findings_inf) == 1
    assert findings_inf[0].start_index == 12


def test_C02_fewer_than_min_points() -> None:
    seg = make_segment(n=2)
    findings = check_bad_data(seg, min_points=3)
    assert len(findings) == 1
    assert findings[0].severity == "ALARM"
    assert "insufficient data" in findings[0].message


def test_C03_duplicate_or_decreasing_timestamps() -> None:
    seg = make_segment(10)
    ts_dup = seg.timestamps.copy()
    ts_dup[4] = ts_dup[3]
    f_dup = check_bad_timestamps(replace(seg, timestamps=ts_dup))
    assert len(f_dup) == 1
    assert f_dup[0].severity == "ALARM"
    assert f_dup[0].start_index == 4

    ts_dec = seg.timestamps.copy()
    ts_dec[6] = ts_dec[5] - 2.0
    f_dec = check_bad_timestamps(replace(seg, timestamps=ts_dec))
    assert len(f_dec) == 1
    assert f_dec[0].start_index == 6


def test_C04_limits_inside_yellow() -> None:
    seg = make_segment(20)
    findings = check_limits(seg, yellow_low=-2.0, yellow_high=2.0, red_low=-3.0, red_high=3.0)
    assert findings == []


def test_C05_limits_boundary_inclusive() -> None:
    seg = make_segment(10)
    vals = np.array([0.0, 1.0, -1.0, 2.0, -2.0])
    seg_b = replace(seg, timestamps=np.arange(5, dtype=float), values=vals)
    findings = check_limits(seg_b, yellow_low=-1.0, yellow_high=1.0, red_low=-2.0, red_high=2.0)
    assert all(f.severity == "WARN" for f in findings)

    seg_y = replace(seg, timestamps=np.arange(3, dtype=float), values=np.array([-1.0, 0.0, 1.0]))
    assert check_limits(seg_y, yellow_low=-1.0, yellow_high=1.0, red_low=-2.0, red_high=2.0) == []


def test_C06_limits_warn_and_alarms() -> None:
    seg = make_segment(5)

    s_warn = replace(seg, values=np.array([0.0, 1.01, 0.0, 0.0, 0.0]))
    f_warn = check_limits(s_warn, yellow_low=-1.0, yellow_high=1.0, red_low=-2.0, red_high=2.0)
    assert len(f_warn) == 1 and f_warn[0].severity == "WARN"

    s_red_hi = replace(seg, values=np.array([0.0, 2.01, 0.0, 0.0, 0.0]))
    f_red_hi = check_limits(s_red_hi, yellow_low=-1.0, yellow_high=1.0, red_low=-2.0, red_high=2.0)
    assert len(f_red_hi) == 1 and f_red_hi[0].severity == "ALARM"

    s_red_lo = replace(seg, values=np.array([0.0, -2.01, 0.0, 0.0, 0.0]))
    f_red_lo = check_limits(s_red_lo, yellow_low=-1.0, yellow_high=1.0, red_low=-2.0, red_high=2.0)
    assert len(f_red_lo) == 1 and f_red_lo[0].severity == "ALARM"


def test_C07_rate_of_change_injected_step() -> None:
    seg = make_segment(20, dt=1.0)
    vals = seg.values.copy()
    vals[10:] += 5.0
    seg_step = replace(seg, values=vals)
    findings = check_rate_of_change(seg_step, roc_max=1.0)
    assert len(findings) == 1
    assert findings[0].severity == "ALARM"
    assert findings[0].start_index == 10


def test_C08_rate_of_change_same_step_10x_dt() -> None:
    seg = make_segment(20, dt=10.0)
    vals = seg.values.copy()
    vals[10:] += 5.0  # rate is ~0.5/s
    seg_step = replace(seg, values=vals)
    findings = check_rate_of_change(seg_step, roc_max=1.0)
    assert findings == []


def test_C09_flatline_below_and_at_limit() -> None:
    seg = make_segment(30)
    seg_4 = inject_flatline(seg, start=5, length=4, value=0.5)
    assert check_flatline(seg_4, flat_min_points=5) == []

    seg_5 = inject_flatline(seg, start=5, length=5, value=0.5)
    findings = check_flatline(seg_5, flat_min_points=5)
    assert len(findings) == 1
    assert findings[0].severity == "ALARM"
    assert findings[0].start_index == 5


def test_C10_gaps_injected_and_evenly_sampled() -> None:
    seg = make_segment(30, dt=1.0)
    assert check_gaps(seg, gap_factor=3.0) == []

    seg_gap = inject_gap(seg, index=15, extra_dt=4.0)  # dt at index 15 becomes 5.0 (5x median)
    findings = check_gaps(seg_gap, gap_factor=3.0)
    assert len(findings) == 1
    assert findings[0].severity == "ALARM"
    assert findings[0].start_index == 15


def test_C11_spike_injected_and_clean_sine() -> None:
    seg = make_segment(100)
    assert check_spike(seg, spike_z=6.0) == []

    med = float(np.median(seg.values))
    mad = float(np.median(np.abs(seg.values - med)))
    seg_spiked = inject_spike(seg, index=42, magnitude=20.0 * 1.4826 * mad)
    findings = check_spike(seg_spiked, spike_z=6.0)
    assert len(findings) == 1
    assert findings[0].severity == "ALARM"
    assert findings[0].start_index == 42


def test_C12_spike_constant_segment_mad_zero(default_channel_config: Dict[str, Any]) -> None:
    seg = replace(make_segment(20), values=np.ones(20))
    assert check_spike(seg, spike_z=5.0) == []
    all_findings = run_all_checks(seg, default_channel_config)
    assert any(f.check == "flatline" for f in all_findings)


def test_C13_every_finding_has_observed_threshold_and_sorted(
    default_channel_config: Dict[str, Any],
) -> None:
    seg = make_segment(60)
    seg = inject_flatline(seg, start=40, length=8, value=0.1)
    seg = inject_spike(seg, index=10, magnitude=15.0)
    seg = inject_gap(seg, index=25, extra_dt=10.0)
    findings = run_all_checks(seg, default_channel_config)
    assert len(findings) >= 3
    indices = [f.start_index for f in findings]
    assert indices == sorted(indices)
    for f in findings:
        assert isinstance(f.observed, float)
        assert isinstance(f.threshold, float)
