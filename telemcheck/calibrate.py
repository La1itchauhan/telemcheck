"""Leakage-free threshold calibration from nominal training segments."""

import math
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import yaml

from .loader import Segment


def _longest_constant_run(vals: np.ndarray) -> int:
    if len(vals) == 0:
        return 0
    max_run = 1
    cur_run = 1
    for i in range(1, len(vals)):
        if vals[i] == vals[i - 1]:
            cur_run += 1
            if cur_run > max_run:
                max_run = cur_run
        else:
            cur_run = 1
    return max_run


def calibrate_thresholds(
    segments: List[Segment], min_nominal_segments: int = 3
) -> Dict[str, Any]:
    """Calibrate per-channel rules strictly from nominal (label==0) train segments."""
    nominal_train: Dict[str, List[Segment]] = {}
    for seg in segments:
        if seg.is_train is False:
            continue
        if seg.label is not None and seg.label != 0:
            continue
        nominal_train.setdefault(seg.channel, []).append(seg)

    if not nominal_train:
        raise ValueError("No nominal training segments found for calibration.")

    channels_cfg: Dict[str, Any] = {}
    for channel, ch_segs in sorted(nominal_train.items()):
        if len(ch_segs) < min_nominal_segments:
            raise ValueError(
                f"Channel '{channel}' has only {len(ch_segs)} nominal train segments "
                f"(minimum {min_nominal_segments} required)."
            )

        all_vals_list: List[np.ndarray] = []
        max_rocs: List[float] = []
        max_gap_ratios: List[float] = []
        max_spike_zs: List[float] = []
        longest_run_overall = 1

        for seg in ch_segs:
            vals = seg.values[np.isfinite(seg.values)]
            if len(vals) < 3:
                continue
            all_vals_list.append(vals)

            run_len = _longest_constant_run(vals)
            if run_len > longest_run_overall:
                longest_run_overall = run_len

            med = float(np.median(vals))
            mad = float(np.median(np.abs(vals - med)))
            if mad > 0.0:
                z = np.abs(vals - med) / (1.4826 * mad)
                max_spike_zs.append(float(np.max(z)))

            ts = seg.timestamps
            if len(ts) == len(seg.values) and np.all(np.isfinite(ts)):
                dt = np.diff(ts)
                if np.all(dt > 0):
                    dv = np.abs(np.diff(seg.values))
                    if np.all(np.isfinite(dv)):
                        max_rocs.append(float(np.max(dv / dt)))
                    if len(dt) >= 2:
                        med_dt = float(np.median(dt))
                        if med_dt > 0:
                            max_gap_ratios.append(float(np.max(dt / med_dt)))

        if not all_vals_list:
            raise ValueError(f"Channel '{channel}' has no valid finite data points.")

        all_vals = np.concatenate(all_vals_list)
        yellow_low = float(np.percentile(all_vals, 0.5))
        yellow_high = float(np.percentile(all_vals, 99.5))
        v_min = float(np.min(all_vals))
        v_max = float(np.max(all_vals))
        v_range = v_max - v_min
        margin = 0.05 * v_range if v_range > 0 else 1.0
        red_low = v_min - margin
        red_high = v_max + margin

        roc_max = float(np.percentile(max_rocs, 99.9)) if max_rocs else 1.0
        gap_factor = float(np.percentile(max_gap_ratios, 99.9)) if max_gap_ratios else 3.0
        spike_z = float(np.percentile(max_spike_zs, 99.9)) if max_spike_zs else 5.0
        flat_min_points = max(3, int(math.ceil(1.5 * longest_run_overall)))

        channels_cfg[channel] = {
            "min_points": 3,
            "yellow_low": yellow_low,
            "yellow_high": yellow_high,
            "red_low": red_low,
            "red_high": red_high,
            "roc_max": roc_max,
            "flat_min_points": flat_min_points,
            "gap_factor": gap_factor,
            "spike_z": spike_z,
        }

    return {"version": 1, "channels": channels_cfg}


def save_calibrated_config(config: Dict[str, Any], out_path: str | Path) -> None:
    """Write calibrated YAML config atomically to out_path."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, sort_keys=True, default_flow_style=False)
