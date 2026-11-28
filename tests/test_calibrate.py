import pytest

from telemcheck.calibrate import calibrate_thresholds
from conftest import inject_spike, make_segment


def test_K01_synthetic_nominal_data_thresholds() -> None:
    segs = [make_segment(200, seed=i, seg_id=f"S{i}", label=0, is_train=True) for i in range(10)]
    cfg = calibrate_thresholds(segs)
    ch = cfg["channels"]["CH_0"]
    assert -1.15 < ch["yellow_low"] < -0.95
    assert 0.95 < ch["yellow_high"] < 1.15
    assert ch["red_low"] < ch["yellow_low"]
    assert ch["red_high"] > ch["yellow_high"]
    assert ch["flat_min_points"] >= 3


def test_K02_anomalous_training_segments_ignored() -> None:
    nominal_segs = [make_segment(100, seed=i, seg_id=f"N{i}", label=0, is_train=True) for i in range(5)]
    anom_seg = inject_spike(
        make_segment(100, seed=99, seg_id="A1", label=1, is_train=True),
        index=50,
        magnitude=1000.0,
    )
    cfg_clean = calibrate_thresholds(nominal_segs)
    cfg_with_anom = calibrate_thresholds(nominal_segs + [anom_seg])
    assert cfg_clean == cfg_with_anom


def test_K03_leakage_test_split_extremes_ignored() -> None:
    train_segs = [make_segment(100, seed=i, seg_id=f"T{i}", label=0, is_train=True) for i in range(5)]
    test_extreme = inject_spike(
        make_segment(100, seed=55, seg_id="TEST_1", label=0, is_train=False),
        index=20,
        magnitude=5000.0,
    )
    cfg_train_only = calibrate_thresholds(train_segs)
    cfg_with_test = calibrate_thresholds(train_segs + [test_extreme])
    assert cfg_train_only == cfg_with_test


def test_K04_channel_with_too_few_nominal_segments() -> None:
    segs = [make_segment(50, seed=1, seg_id="S1", label=0, is_train=True)]
    with pytest.raises(ValueError, match="minimum 3 required"):
        calibrate_thresholds(segs, min_nominal_segments=3)
