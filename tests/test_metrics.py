import pytest

from telemcheck.metrics import compute_metrics_from_counts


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
