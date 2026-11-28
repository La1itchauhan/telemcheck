"""Classification evaluation metrics (Precision, Recall, F1, MCC) and per-check attribution."""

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


def compute_metrics_from_counts(tp: int, fp: int, fn: int, tn: int) -> Dict[str, Any]:
    """
    Compute binary anomaly metrics with explicit zero-division guards:
    - If tp + fp == 0, precision = 0.0.
    - If tp + fn == 0, recall = 0.0.
    - If precision + recall == 0, f1 = 0.0.
    - If MCC denominator <= 0, mcc = 0.0.
    """
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    denom_sq = float(tp + fp) * float(tp + fn) * float(tn + fp) * float(tn + fn)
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
        "recall": float(recall),
        "f1": float(f1),
        "mcc": float(mcc),
    }


def evaluate_results(results: List[SegmentResult]) -> Dict[str, Any]:
    """Compare segment flags against ground-truth segment labels."""
    if not results:
        raise ValueError("No segment results to evaluate.")

    tp = fp = fn = tn = 0
    per_check: Dict[str, Dict[str, int]] = {
        c: {"true_anomalies_caught": 0, "false_alarms_caused": 0} for c in CHECK_NAMES
    }

    for res in results:
        label = res.segment.label
        if label is None:
            raise ValueError(
                f"Cannot evaluate unlabelled data: segment '{res.segment.id}' has no label."
            )
        pred = 1 if res.is_flagged else 0
        actual = 1 if label == 1 else 0

        if pred == 1 and actual == 1:
            tp += 1
        elif pred == 1 and actual == 0:
            fp += 1
        elif pred == 0 and actual == 1:
            fn += 1
        else:
            tn += 1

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
    return metrics
