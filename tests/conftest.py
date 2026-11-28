from dataclasses import replace
from typing import Any, Dict

import numpy as np
import pytest

from telemcheck.loader import Segment


def make_segment(
    n: int = 100,
    seed: int = 42,
    seg_id: str = "seg_1",
    channel: str = "CH_0",
    dt: float = 1.0,
    label: int | None = 0,
    is_train: bool | None = True,
) -> Segment:
    rng = np.random.default_rng(seed)
    timestamps = np.arange(n, dtype=float) * dt
    values = np.sin(np.linspace(0, 4 * np.pi, n)) + rng.normal(0, 0.02, size=n)
    return Segment(
        id=seg_id,
        channel=channel,
        timestamps=timestamps,
        values=values,
        label=label,
        is_train=is_train,
    )


def inject_spike(seg: Segment, index: int = 50, magnitude: float = 10.0) -> Segment:
    vals = seg.values.copy()
    vals[index] += magnitude
    return replace(seg, values=vals)


def inject_flatline(seg: Segment, start: int = 20, length: int = 10, value: float = 0.25) -> Segment:
    vals = seg.values.copy()
    vals[start : start + length] = value
    return replace(seg, values=vals)


def inject_gap(seg: Segment, index: int = 40, extra_dt: float = 10.0) -> Segment:
    ts = seg.timestamps.copy()
    ts[index:] += extra_dt
    return replace(seg, timestamps=ts)


def inject_nan(seg: Segment, index: int = 10) -> Segment:
    vals = seg.values.copy()
    vals[index] = np.nan
    return replace(seg, values=vals)


@pytest.fixture
def default_channel_config() -> Dict[str, Any]:
    return {
        "min_points": 3,
        "yellow_low": -1.2,
        "yellow_high": 1.2,
        "red_low": -1.5,
        "red_high": 1.5,
        "roc_max": 0.8,
        "flat_min_points": 5,
        "gap_factor": 3.0,
        "spike_z": 8.0,
    }


@pytest.fixture
def default_config(default_channel_config: Dict[str, Any]) -> Dict[str, Any]:
    return {"version": 1, "channels": {"CH_0": default_channel_config}}
