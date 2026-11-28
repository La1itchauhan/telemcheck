"""Deterministic rule-based telemetry checks with finding provenance."""

from dataclasses import dataclass
import logging
from typing import Any, Dict, List

import numpy as np

from .loader import Segment

_logger = logging.getLogger(__name__)


@dataclass
class Finding:
    """Explainable rule violation or warning on a telemetry segment."""

    check: str
    severity: str  # "WARN" or "ALARM"
    message: str
    start_index: int
    end_index: int
    observed: float
    threshold: float


def check_bad_data(seg: Segment, min_points: int = 3) -> List[Finding]:
    """Gate 1: Verify minimum sample count and finite values."""
    n = len(seg.values)
    if n < min_points:
        return [
            Finding(
                check="bad_data",
                severity="ALARM",
                message=f"insufficient data: {n} points (min {min_points})",
                start_index=0,
                end_index=max(0, n - 1),
                observed=float(n),
                threshold=float(min_points),
            )
        ]

    bad_mask = ~np.isfinite(seg.values)
    if np.any(bad_mask):
        bad_indices = np.where(bad_mask)[0]
        first_idx = int(bad_indices[0])
        return [
            Finding(
                check="bad_data",
                severity="ALARM",
                message=(
                    f"non-finite or invalid value at index {first_idx} "
                    f"({len(bad_indices)} bad points)"
                ),
                start_index=first_idx,
                end_index=int(bad_indices[-1]),
                observed=float(len(bad_indices)),
                threshold=0.0,
            )
        ]
    return []


def check_bad_timestamps(seg: Segment) -> List[Finding]:
    """Gate 2: Verify finite and strictly increasing timestamps."""
    ts = seg.timestamps
    if len(ts) == 0:
        return []

    bad_mask = ~np.isfinite(ts)
    if np.any(bad_mask):
        idx = int(np.where(bad_mask)[0][0])
        return [
            Finding(
                check="bad_timestamps",
                severity="ALARM",
                message=f"non-finite timestamp at index {idx}",
                start_index=idx,
                end_index=idx,
                observed=float("nan"),
                threshold=0.0,
            )
        ]

    if len(ts) > 1:
        dt = np.diff(ts)
        bad_dt = np.where(dt <= 0)[0]
        if len(bad_dt) > 0:
            idx = int(bad_dt[0] + 1)
            obs_dt = float(dt[bad_dt[0]])
            return [
                Finding(
                    check="bad_timestamps",
                    severity="ALARM",
                    message=f"timestamp not strictly increasing at index {idx} (dt={obs_dt:.6g}s)",
                    start_index=idx,
                    end_index=idx,
                    observed=obs_dt,
                    threshold=0.0,
                )
            ]
    return []


def check_limits(
    seg: Segment,
    yellow_low: float,
    yellow_high: float,
    red_low: float,
    red_high: float,
) -> List[Finding]:
    """Check out-of-bounds values against yellow WARN and red ALARM bands."""
    vals = seg.values
    findings: List[Finding] = []

    red_high_idx = np.where(vals > red_high)[0]
    if len(red_high_idx) > 0:
        i = int(red_high_idx[0])
        imax = int(red_high_idx[np.argmax(vals[red_high_idx])])
        findings.append(
            Finding(
                check="limits",
                severity="ALARM",
                message=f"value {vals[imax]:.6g} above red_high {red_high:.6g} (first at index {i})",
                start_index=i,
                end_index=int(red_high_idx[-1]),
                observed=float(vals[imax]),
                threshold=float(red_high),
            )
        )

    red_low_idx = np.where(vals < red_low)[0]
    if len(red_low_idx) > 0:
        i = int(red_low_idx[0])
        imin = int(red_low_idx[np.argmin(vals[red_low_idx])])
        findings.append(
            Finding(
                check="limits",
                severity="ALARM",
                message=f"value {vals[imin]:.6g} below red_low {red_low:.6g} (first at index {i})",
                start_index=i,
                end_index=int(red_low_idx[-1]),
                observed=float(vals[imin]),
                threshold=float(red_low),
            )
        )

    yellow_high_idx = np.where((vals > yellow_high) & (vals <= red_high))[0]
    if len(yellow_high_idx) > 0:
        i = int(yellow_high_idx[0])
        imax = int(yellow_high_idx[np.argmax(vals[yellow_high_idx])])
        findings.append(
            Finding(
                check="limits",
                severity="WARN",
                message=f"value {vals[imax]:.6g} above yellow_high {yellow_high:.6g} (first at index {i})",
                start_index=i,
                end_index=int(yellow_high_idx[-1]),
                observed=float(vals[imax]),
                threshold=float(yellow_high),
            )
        )

    yellow_low_idx = np.where((vals < yellow_low) & (vals >= red_low))[0]
    if len(yellow_low_idx) > 0:
        i = int(yellow_low_idx[0])
        imin = int(yellow_low_idx[np.argmin(vals[yellow_low_idx])])
        findings.append(
            Finding(
                check="limits",
                severity="WARN",
                message=f"value {vals[imin]:.6g} below yellow_low {yellow_low:.6g} (first at index {i})",
                start_index=i,
                end_index=int(yellow_low_idx[-1]),
                observed=float(vals[imin]),
                threshold=float(yellow_low),
            )
        )

    findings.sort(key=lambda f: f.start_index)
    return findings


def check_rate_of_change(seg: Segment, roc_max: float) -> List[Finding]:
    """Check dt-normalized step slew rate |dv|/dt against roc_max."""
    if len(seg.values) < 2:
        return []
    dt = np.diff(seg.timestamps)
    if np.any(dt <= 0) or not np.all(np.isfinite(dt)):
        return []
    roc = np.abs(np.diff(seg.values)) / dt
    exceed = np.where(roc > roc_max)[0]
    if len(exceed) > 0:
        first_step = int(exceed[0] + 1)
        max_step_idx = int(exceed[np.argmax(roc[exceed])])
        max_roc = float(roc[max_step_idx])
        return [
            Finding(
                check="rate_of_change",
                severity="ALARM",
                message=f"|dv|/dt {max_roc:.6g}/s exceeds roc_max {roc_max:.6g}/s at index {first_step}",
                start_index=first_step,
                end_index=int(exceed[-1] + 1),
                observed=max_roc,
                threshold=float(roc_max),
            )
        ]
    return []


def check_flatline(seg: Segment, flat_min_points: int) -> List[Finding]:
    """Detect constant runs of identical sensor readings >= flat_min_points."""
    vals = seg.values
    n = len(vals)
    if n < flat_min_points:
        return []
    findings: List[Finding] = []
    run_start = 0
    for i in range(1, n + 1):
        if i == n or vals[i] != vals[run_start]:
            run_len = i - run_start
            if run_len >= flat_min_points:
                findings.append(
                    Finding(
                        check="flatline",
                        severity="ALARM",
                        message=f"constant run of {run_len} identical values ({vals[run_start]:.6g}) >= {flat_min_points}",
                        start_index=run_start,
                        end_index=i - 1,
                        observed=float(run_len),
                        threshold=float(flat_min_points),
                    )
                )
            run_start = i
    return findings


def check_gaps(seg: Segment, gap_factor: float) -> List[Finding]:
    """Detect telemetry gaps exceeding gap_factor * median(dt)."""
    ts = seg.timestamps
    if len(ts) < 3:
        return []
    dt = np.diff(ts)
    if np.any(dt <= 0) or not np.all(np.isfinite(dt)):
        return []
    med_dt = float(np.median(dt))
    if med_dt <= 0:
        return []
    ratios = dt / med_dt
    exceed = np.where(ratios > gap_factor)[0]
    if len(exceed) > 0:
        first_idx = int(exceed[0] + 1)
        max_idx = int(exceed[np.argmax(ratios[exceed])])
        max_ratio = float(ratios[max_idx])
        return [
            Finding(
                check="gaps",
                severity="ALARM",
                message=f"time gap {dt[max_idx]:.6g}s ({max_ratio:.2f}x median dt) > {gap_factor:.2f}x at index {first_idx}",
                start_index=first_idx,
                end_index=int(exceed[-1] + 1),
                observed=max_ratio,
                threshold=float(gap_factor),
            )
        ]
    return []


def check_spike(seg: Segment, spike_z: float) -> List[Finding]:
    """Detect isolated transient spikes using robust MAD z-score."""
    vals = seg.values
    if len(vals) < 3:
        return []
    med = float(np.median(vals))
    mad = float(np.median(np.abs(vals - med)))
    if mad == 0.0:
        _logger.debug(
            "MAD is 0 for segment '%s'; skipping spike check (flatline covers constant runs).",
            seg.id,
        )
        return []
    robust_z = np.abs(vals - med) / (1.4826 * mad)
    exceed = np.where(robust_z > spike_z)[0]
    if len(exceed) > 0:
        first_idx = int(exceed[0])
        max_idx = int(exceed[np.argmax(robust_z[exceed])])
        max_z = float(robust_z[max_idx])
        return [
            Finding(
                check="spike",
                severity="ALARM",
                message=f"spike robust_z {max_z:.2f} > {spike_z:.2f} at index {first_idx}",
                start_index=first_idx,
                end_index=int(exceed[-1]),
                observed=max_z,
                threshold=float(spike_z),
            )
        ]
    return []


def run_all_checks(seg: Segment, ch_cfg: Dict[str, Any]) -> List[Finding]:
    """Execute data integrity gates followed by all enabled telemetry signal checks."""
    min_points = int(ch_cfg.get("min_points", 3))

    # Gate 1: bad_data stops all signal checks for that segment
    bad_data_findings = check_bad_data(seg, min_points=min_points)
    if bad_data_findings:
        return bad_data_findings

    # Gate 2: bad_timestamps
    ts_findings = check_bad_timestamps(seg)
    ts_valid = len(ts_findings) == 0
    findings: List[Finding] = list(ts_findings)

    # Signal checks
    findings.extend(
        check_limits(
            seg,
            yellow_low=float(ch_cfg["yellow_low"]),
            yellow_high=float(ch_cfg["yellow_high"]),
            red_low=float(ch_cfg["red_low"]),
            red_high=float(ch_cfg["red_high"]),
        )
    )
    if ts_valid:
        findings.extend(check_rate_of_change(seg, roc_max=float(ch_cfg["roc_max"])))
        findings.extend(check_gaps(seg, gap_factor=float(ch_cfg["gap_factor"])))

    findings.extend(check_flatline(seg, flat_min_points=int(ch_cfg["flat_min_points"])))
    findings.extend(check_spike(seg, spike_z=float(ch_cfg["spike_z"])))
    findings.sort(key=lambda f: f.start_index)
    return findings
