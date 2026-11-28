from dataclasses import replace
from typing import Any, Dict

import numpy as np

from telemcheck.runner import evaluate_segment
from conftest import inject_nan, inject_spike, make_segment


def test_R01_clean_segment(default_config: Dict[str, Any]) -> None:
    seg = make_segment(50)
    res = evaluate_segment(seg, default_config)
    assert res.verdict == "OK"
    assert not any(f.severity == "ALARM" for f in res.findings)


def test_R02_one_alarm_among_several_warns(default_config: Dict[str, Any]) -> None:
    seg = make_segment(50)
    vals = seg.values.copy()
    vals[5] = 1.3   # WARN
    vals[15] = -1.3 # WARN
    vals[25] = 2.0  # ALARM (> red_high 1.5)
    res = evaluate_segment(replace(seg, values=vals), default_config)
    assert res.verdict == "FLAGGED"


def test_R03_only_warns(default_config: Dict[str, Any]) -> None:
    seg = make_segment(50)
    vals = seg.values.copy()
    vals[6] = 1.3  # WARN (> yellow_high 1.2, <= red_high 1.5) near sine peak to avoid roc_max
    res = evaluate_segment(replace(seg, values=vals), default_config)
    assert res.verdict == "OK"
    assert len(res.findings) == 1
    assert res.findings[0].severity == "WARN"


def test_R04_channel_missing_from_config(default_config: Dict[str, Any]) -> None:
    seg = make_segment(20, channel="UNKNOWN_CH")
    res = evaluate_segment(seg, default_config)
    assert res.verdict == "FLAGGED"
    assert "no checks configured (unverified)" in res.findings[0].message


def test_R05_bad_data_no_crash_no_extra_findings_immutable(default_config: Dict[str, Any]) -> None:
    seg = inject_nan(inject_spike(make_segment(30), index=20, magnitude=50.0), index=5)
    orig_ts = seg.timestamps.copy()
    orig_vals = seg.values.copy()
    res = evaluate_segment(seg, default_config)
    assert res.verdict == "FLAGGED"
    assert len(res.findings) == 1
    assert res.findings[0].check == "bad_data"
    np.testing.assert_array_equal(seg.timestamps, orig_ts)
    np.testing.assert_array_equal(seg.values, orig_vals)
