from pathlib import Path

import numpy as np
import pytest

from telemcheck.loader import load_segments


def test_L01_valid_csv_three_segments(tmp_path: Path) -> None:
    csv_file = tmp_path / "segments.csv"
    csv_file.write_text(
        "timestamp,channel,value,label,segment,train\n"
        "2020-01-01T00:00:00Z,CH_A,1.0,0,S1,True\n"
        "2020-01-01T00:00:01Z,CH_A,1.1,0,S1,True\n"
        "2020-01-01T00:00:02Z,CH_A,1.2,0,S1,True\n"
        "2020-01-01T00:00:00Z,CH_B,2.0,1,S2,False\n"
        "2020-01-01T00:00:01Z,CH_B,2.5,1,S2,False\n"
        "2020-01-01T00:00:00Z,CH_A,0.5,0,S3,True\n",
        encoding="utf-8",
    )
    segs = load_segments(csv_file)
    assert len(segs) == 3
    assert [len(s.values) for s in segs] == [3, 2, 1]
    assert [s.channel for s in segs] == ["CH_A", "CH_B", "CH_A"]
    assert [s.label for s in segs] == [0, 1, 0]


def test_L02_missing_required_column(tmp_path: Path) -> None:
    csv_file = tmp_path / "bad.csv"
    csv_file.write_text("timestamp,value,segment\n1,1.0,S1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="channel"):
        load_segments(csv_file)


def test_L03_label_not_constant_within_segment(tmp_path: Path) -> None:
    csv_file = tmp_path / "inconsistent.csv"
    csv_file.write_text(
        "timestamp,channel,value,label,segment\n"
        "1,CH_A,1.0,0,SEG_99\n"
        "2,CH_A,1.1,1,SEG_99\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="SEG_99"):
        load_segments(csv_file)


def test_L04_iso_timestamps_converted_to_float_seconds(tmp_path: Path) -> None:
    csv_file = tmp_path / "iso.csv"
    csv_file.write_text(
        "timestamp,channel,value,segment\n"
        "2023-05-01T10:00:00Z,CH_A,1.0,S1\n"
        "2023-05-01T10:00:02.500Z,CH_A,2.0,S1\n"
        "2023-05-01T10:00:05Z,CH_A,3.0,S1\n",
        encoding="utf-8",
    )
    segs = load_segments(csv_file)
    assert segs[0].timestamps.dtype == np.float64
    diffs = np.diff(segs[0].timestamps)
    np.testing.assert_allclose(diffs, [2.5, 2.5])


def test_L05_empty_file_and_split_filter(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="Empty CSV"):
        load_segments(empty_file)

    split_file = tmp_path / "split.csv"
    split_file.write_text(
        "timestamp,channel,value,label,segment,train\n"
        "1,CH_A,1.0,0,S_TRAIN,True\n"
        "2,CH_A,2.0,1,S_TEST,False\n",
        encoding="utf-8",
    )
    train_segs = load_segments(split_file, split="train")
    test_segs = load_segments(split_file, split="test")
    assert [s.id for s in train_segs] == ["S_TRAIN"]
    assert [s.id for s in test_segs] == ["S_TEST"]


def test_L06_opssat_anomaly_column_overrides_constant_label_tag(tmp_path: Path) -> None:
    csv_file = tmp_path / "opssat_like.csv"
    csv_file.write_text(
        "channel,timestamp,value,label,sampling,anomaly,segment,train\n"
        "CADC0872,2022-06-01T23:42:54.000Z,0.1,anomaly,1,0,1,1\n"
        "CADC0872,2022-06-01T23:42:55.000Z,0.2,anomaly,1,0,1,1\n"
        "CADC0872,2022-06-01T23:43:00.000Z,9.5,anomaly,1,1,2,0\n",
        encoding="utf-8",
    )
    segs = load_segments(csv_file)
    assert [s.label for s in segs] == [0, 1]
    assert [s.is_train for s in segs] == [True, False]
