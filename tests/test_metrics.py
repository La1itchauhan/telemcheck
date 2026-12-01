import pytest

from telemcheck.checks import Finding
from telemcheck.loader import Segment
from telemcheck.metrics import compute_metrics_from_counts, evaluate_results, wilson_interval
from telemcheck.runner import SegmentResult


def test_M01_known_confusion_matrix() -> None:
    m = compute_metrics_from_counts(tp=3, fp=1, fn=2, tn=4)
    assert m["precision"] == pytest.approx(0.75)
    assert m["recall"] == pytest.approx(0.6)
    assert m["f1"] == pytest.approx(2 / 3, rel=1e-4)
    assert m["mcc"] == pytest.approx(0.408248, rel=1e-3)


def test_M02_zero_predicted_or_actual_positives() -> None:
    m1 = compute_metrics_from_counts(tp=0, fp=0, fn=5, tn=5)
    assert m1["precision"] == 0.0
    assert m1["recall"] == 0.0
    assert m1["f1"] == 0.0

    m2 = compute_metrics_from_counts(tp=0, fp=3, fn=0, tn=7)
    assert m2["precision"] == 0.0
    assert m2["recall"] == 0.0
    assert m2["f1"] == 0.0


def test_M03_perfect_predictions() -> None:
    m = compute_metrics_from_counts(tp=6, fp=0, fn=0, tn=4)
    assert m["precision"] == 1.0
    assert m["recall"] == 1.0
    assert m["f1"] == 1.0
    assert m["mcc"] == 1.0


def test_M04_completely_inverted_predictions() -> None:
    m = compute_metrics_from_counts(tp=0, fp=5, fn=5, tn=0)
    assert m["mcc"] == pytest.approx(-1.0)


def test_M05_mcc_denominator_zero() -> None:
    m = compute_metrics_from_counts(tp=0, fp=0, fn=0, tn=10)
    assert m["mcc"] == 0.0


def test_M06_wilson_confidence_intervals() -> None:
    assert wilson_interval(0, 0) == [0.0, 0.0]
    m = compute_metrics_from_counts(tp=84, fp=9, fn=29, tn=407)
    p_lo, p_hi = m["precision_ci_95"]
    r_lo, r_hi = m["recall_ci_95"]
    assert p_lo == pytest.approx(0.826, abs=1e-3)
    assert p_hi == pytest.approx(0.948, abs=1e-3)
    assert r_lo == pytest.approx(0.656, abs=1e-3)
    assert r_hi == pytest.approx(0.815, abs=1e-3)


def _dummy_result(seg_id: str, channel: str, label: int, flagged: bool) -> SegmentResult:
    import numpy as np

    seg = Segment(
        id=seg_id,
        channel=channel,
        timestamps=np.array([0.0, 1.0, 2.0]),
        values=np.array([0.0, 0.1, 0.2]),
        label=label,
        is_train=False,
    )
    findings = (
        [Finding("spike", "ALARM", "spike", 1, 1, 10.0, 5.0)]
        if flagged
        else []
    )
    return SegmentResult(segment=seg, verdict="FLAGGED" if flagged else "OK", findings=findings)


def test_M07_per_channel_counts() -> None:
    results = [
        _dummy_result("S1", "CH_A", label=1, flagged=True),   # TP
        _dummy_result("S2", "CH_A", label=0, flagged=False),  # TN
        _dummy_result("S3", "CH_B", label=0, flagged=True),   # FP
        _dummy_result("S4", "CH_B", label=1, flagged=False),  # FN
    ]
    m = evaluate_results(results)
    assert m["per_channel"]["CH_A"]["tp"] == 1
    assert m["per_channel"]["CH_A"]["tn"] == 1
    assert m["per_channel"]["CH_A"]["total_segments"] == 2
    assert m["per_channel"]["CH_B"]["fp"] == 1
    assert m["per_channel"]["CH_B"]["fn"] == 1
    assert m["per_channel"]["CH_B"]["total_segments"] == 2


def test_M08_fp_and_fn_segment_ids() -> None:
    results = [
        _dummy_result("SEG_TP", "CH_A", label=1, flagged=True),
        _dummy_result("SEG_FP", "CH_A", label=0, flagged=True),
        _dummy_result("SEG_FN", "CH_B", label=1, flagged=False),
        _dummy_result("SEG_TN", "CH_B", label=0, flagged=False),
    ]
    m = evaluate_results(results)
    assert m["fp_segments"] == ["SEG_FP"]
    assert m["fn_segments"] == ["SEG_FN"]
