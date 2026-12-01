import json
from pathlib import Path
import time
from typing import Any, Dict

import pytest
import yaml

from telemcheck.__main__ import main
from telemcheck.loader import load_segments


def _write_csv(path: Path, spiked: bool = False, include_label: bool = True) -> None:
    lines = [
        "timestamp,channel,value,label,segment,train"
        if include_label
        else "timestamp,channel,value,segment,train"
    ]
    for s in range(3):
        for t in range(10):
            val = 50.0 if (spiked and s == 1 and t == 5) else 0.1 * (t % 3)
            if include_label:
                lines.append(f"{t},CH_0,{val},{1 if (spiked and s == 1) else 0},SEG_{s},True")
            else:
                lines.append(f"{t},CH_0,{val},SEG_{s},True")
    path.write_text("\n".join(lines), encoding="utf-8")


def test_X01_nothing_flagged_exit_0(tmp_path: Path, default_config: Dict[str, Any]) -> None:
    csv_path = tmp_path / "clean.csv"
    cfg_path = tmp_path / "checks.yaml"
    _write_csv(csv_path, spiked=False)
    cfg_path.write_text(yaml.safe_dump(default_config), encoding="utf-8")
    code = main(["run", "--data", str(csv_path), "--config", str(cfg_path), "--out", str(tmp_path / "out")])
    assert code == 0


def test_X02_something_flagged_exit_1(tmp_path: Path, default_config: Dict[str, Any]) -> None:
    csv_path = tmp_path / "spiked.csv"
    cfg_path = tmp_path / "checks.yaml"
    _write_csv(csv_path, spiked=True)
    cfg_path.write_text(yaml.safe_dump(default_config), encoding="utf-8")
    code = main(["run", "--data", str(csv_path), "--config", str(cfg_path), "--out", str(tmp_path / "out")])
    assert code == 1


def test_X03_missing_file_invalid_yaml_missing_key_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Missing data file
    cfg_path = tmp_path / "checks.yaml"
    cfg_path.write_text("version: 1\nchannels: {}\n", encoding="utf-8")
    code1 = main(["run", "--data", str(tmp_path / "missing.csv"), "--config", str(cfg_path), "--out", str(tmp_path / "out")])
    assert code1 == 2
    assert "missing.csv" in capsys.readouterr().err

    # Invalid YAML
    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text("version: [unclosed", encoding="utf-8")
    csv_path = tmp_path / "clean.csv"
    _write_csv(csv_path)
    code2 = main(["run", "--data", str(csv_path), "--config", str(bad_yaml), "--out", str(tmp_path / "out")])
    assert code2 == 2
    assert "YAML" in capsys.readouterr().err

    # Missing required key
    bad_key_yaml = tmp_path / "missing_key.yaml"
    bad_key_yaml.write_text("version: 1\nchannels:\n  CH_0:\n    yellow_low: 0.0\n", encoding="utf-8")
    code3 = main(["run", "--data", str(csv_path), "--config", str(bad_key_yaml), "--out", str(tmp_path / "out")])
    assert code3 == 2
    assert "missing required key" in capsys.readouterr().err


def test_X04_evaluate_on_unlabelled_data_error(
    tmp_path: Path, default_config: Dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = tmp_path / "unlabelled.csv"
    cfg_path = tmp_path / "checks.yaml"
    _write_csv(csv_path, include_label=False)
    cfg_path.write_text(yaml.safe_dump(default_config), encoding="utf-8")
    code = main(["evaluate", "--data", str(csv_path), "--config", str(cfg_path), "--split", "all"])
    assert code == 2
    assert "unlabelled" in capsys.readouterr().err


def test_X05_help_on_each_subcommand() -> None:
    for subcmd in ["calibrate", "run", "evaluate"]:
        assert main([subcmd, "--help"]) == 0


def test_X06_directory_as_data_or_unexpected_error_exits_2(
    tmp_path: Path, default_config: Dict[str, Any], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_path = tmp_path / "checks.yaml"
    cfg_path.write_text(yaml.safe_dump(default_config), encoding="utf-8")

    # Directory passed as --data must exit 2, never 1
    code_dir = main(["run", "--data", str(tmp_path), "--config", str(cfg_path), "--out", str(tmp_path / "out")])
    assert code_dir == 2
    assert "directory" in capsys.readouterr().err.lower()

    # Any unexpected runtime exception must exit 2 with a message
    def _boom(*args, **kwargs):
        raise RuntimeError("simulated unexpected failure")

    monkeypatch.setattr("telemcheck.__main__.load_segments", _boom)
    csv_path = tmp_path / "clean.csv"
    _write_csv(csv_path)
    code_err = main(["run", "--data", str(csv_path), "--config", str(cfg_path), "--out", str(tmp_path / "out")])
    assert code_err == 2
    assert "simulated unexpected failure" in capsys.readouterr().err


def test_X07_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == 0
    assert "telemcheck 1.0.0" in capsys.readouterr().out


# Optional Smoke Tests (S-01, S-02, S-03) - Skip automatically if data/segments.csv is absent
REAL_DATA_PATH = Path("data/segments.csv")


@pytest.mark.skipif(not REAL_DATA_PATH.exists(), reason="Real OPS-SAT dataset not downloaded")
def test_S01_real_file_loads() -> None:
    segs = load_segments(REAL_DATA_PATH)
    assert len(segs) == 2123


@pytest.mark.skipif(not REAL_DATA_PATH.exists(), reason="Real OPS-SAT dataset not downloaded")
def test_S02_calibrate_then_run_under_60s(tmp_path: Path) -> None:
    t0 = time.monotonic()
    cfg_out = tmp_path / "checks.yaml"
    assert main(["calibrate", "--data", str(REAL_DATA_PATH), "--out", str(cfg_out)]) == 0
    rc = main(["run", "--data", str(REAL_DATA_PATH), "--config", str(cfg_out), "--split", "test", "--out", str(tmp_path / "out")])
    assert rc in (0, 1)
    assert (time.monotonic() - t0) < 60.0


@pytest.mark.skipif(not REAL_DATA_PATH.exists(), reason="Real OPS-SAT dataset not downloaded")
def test_S03_evaluate_twice_identical_metrics(tmp_path: Path) -> None:
    cfg_out = tmp_path / "checks.yaml"
    main(["calibrate", "--data", str(REAL_DATA_PATH), "--out", str(cfg_out)])
    m1 = tmp_path / "m1.json"
    m2 = tmp_path / "m2.json"
    assert main(["evaluate", "--data", str(REAL_DATA_PATH), "--config", str(cfg_out), "--split", "test", "--out", str(m1)]) == 0
    assert main(["evaluate", "--data", str(REAL_DATA_PATH), "--config", str(cfg_out), "--split", "test", "--out", str(m2)]) == 0
    assert json.loads(m1.read_text()) == json.loads(m2.read_text())
