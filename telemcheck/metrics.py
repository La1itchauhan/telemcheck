"""Classification evaluation metrics (Precision, Recall, F1, MCC, Wilson CIs) and attribution."""

import math
from typing import Any, Dict, List

from .runner import SegmentResult

CHECK_NAMES = [
    "bad_data",
    "bad_timestamps",
    "limits",
    "rate_of_change",
    "flatline",
    "gaps",
    "spike",
    "unconfigured_channel",
]


def wilson_interval(k: int, n: int, z: float = 1.959963984540054) -> List[float]:
    """Compute 95% Wilson score confidence interval [low, high] for k successes in n trials."""
    if n <= 0:
        return [0.0, 0.0]
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p)) / n + z2 / (4.0 * n * n))) / denom
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


def compute_metrics_from_counts(tp: int, fp: int, fn: int, tn: int) -> Dict[str, Any]:
    """
    Compute binary anomaly metrics and 95% Wilson CIs with zero-division guards:
    - If tp + fp == 0, precision = 0.0.
    - If tp + fn == 0, recall = 0.0.
    - If precision + recall == 0, f1 = 0.0.
    - If MCC denominator <= 0, mcc = 0.0.
    """
    pred_pos = tp + fp
    actual_pos = tp + fn
    precision = tp / pred_pos if pred_pos > 0 else 0.0
    recall = tp / actual_pos if actual_pos > 0 else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    denom_sq = float(pred_pos) * float(actual_pos) * float(tn + fp) * float(tn + fn)
    if denom_sq <= 0.0:
        mcc = 0.0
    else:
        mcc = ((tp * tn) - (fp * fn)) / math.sqrt(denom_sq)

    return {
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "tn": int(tn),
        "precision": float(precision),
        "precision_ci_95": wilson_interval(tp, pred_pos),
        "recall": float(recall),
        "recall_ci_95": wilson_interval(tp, actual_pos),
        "f1": float(f1),
        "mcc": float(mcc),
    }


def evaluate_results(results: List[SegmentResult]) -> Dict[str, Any]:
    """Compare segment flags against ground-truth segment labels with per-channel & segment IDs."""
    if not results:
        raise ValueError("No segment results to evaluate.")

    tp = fp = fn = tn = 0
    per_check: Dict[str, Dict[str, int]] = {
        c: {"true_anomalies_caught": 0, "false_alarms_caused": 0} for c in CHECK_NAMES
    }
    ch_counts: Dict[str, Dict[str, int]] = {}
    fp_segments: List[str] = []
    fn_segments: List[str] = []

    for res in results:
        label = res.segment.label
        if label is None:
            raise ValueError(
                f"Cannot evaluate unlabelled data: segment '{res.segment.id}' has no label."
            )
        ch = res.segment.channel
        if ch not in ch_counts:
            ch_counts[ch] = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}

        pred = 1 if res.is_flagged else 0
        actual = 1 if label == 1 else 0

        if pred == 1 and actual == 1:
            tp += 1
            ch_counts[ch]["tp"] += 1
        elif pred == 1 and actual == 0:
            fp += 1
            ch_counts[ch]["fp"] += 1
            fp_segments.append(res.segment.id)
        elif pred == 0 and actual == 1:
            fn += 1
            ch_counts[ch]["fn"] += 1
            fn_segments.append(res.segment.id)
        else:
            tn += 1
            ch_counts[ch]["tn"] += 1

        alarm_checks = {f.check for f in res.findings if f.severity == "ALARM"}
        for chk in alarm_checks:
            if chk not in per_check:
                per_check[chk] = {"true_anomalies_caught": 0, "false_alarms_caused": 0}
            if actual == 1:
                per_check[chk]["true_anomalies_caught"] += 1
            else:
                per_check[chk]["false_alarms_caused"] += 1

    metrics = compute_metrics_from_counts(tp=tp, fp=fp, fn=fn, tn=tn)
    metrics["total_segments"] = len(results)
    metrics["per_check"] = per_check
    metrics["per_channel"] = {
        ch: {
            **compute_metrics_from_counts(
                tp=cnt["tp"], fp=cnt["fp"], fn=cnt["fn"], tn=cnt["tn"]
            ),
            "total_segments": cnt["tp"] + cnt["fp"] + cnt["fn"] + cnt["tn"],
        }
        for ch, cnt in sorted(ch_counts.items())
    }
    metrics["fp_segments"] = fp_segments
    metrics["fn_segments"] = fn_segments
    return metrics
