"""CSV segment loader with low-memory split filtering and timestamp parsing."""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = {"timestamp", "channel", "value", "segment"}


@dataclass
class Segment:
    """Single telemetry channel segment with aligned timestamps and values."""

    id: str
    channel: str
    timestamps: np.ndarray  # float64 seconds (NaNs preserved for bad_timestamps)
    values: np.ndarray  # float64 (NaNs preserved for bad_data)
    label: Optional[int] = None
    is_train: Optional[bool] = None


def _parse_bool_col(series: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(series):
        return series
    if pd.api.types.is_numeric_dtype(series):
        if series.isna().any():
            raise ValueError("NaN found in train column")
        return (series != 0).astype(bool)
    s = series.astype(str).str.strip().str.lower()
    mapping = {
        "1": True,
        "true": True,
        "1.0": True,
        "0": False,
        "false": False,
        "0.0": False,
    }
    mapped = s.map(mapping)
    if mapped.isna().any():
        raise ValueError(f"Cannot parse train column values: {series.unique()}")
    return mapped.astype(bool)


def _parse_label_col(series: pd.Series) -> pd.Series:
    if pd.api.types.is_integer_dtype(series):
        return series.astype(int)
    if pd.api.types.is_float_dtype(series) and series.notna().all():
        return series.astype(int)
    s = series.astype(str).str.strip().str.lower()
    mapping = {
        "1": 1,
        "true": 1,
        "1.0": 1,
        "anomaly": 1,
        "0": 0,
        "false": 0,
        "0.0": 0,
        "nominal": 0,
    }
    mapped = s.map(mapping)
    if mapped.isna().any():
        raise ValueError(f"Invalid label values found: {series.unique()}")
    return mapped.astype(int)


def _parse_timestamps(raw_ts: pd.Series) -> np.ndarray:
    """Converts numeric or ISO-8601 timestamps to float64 seconds."""
    if pd.api.types.is_numeric_dtype(raw_ts):
        return raw_ts.to_numpy(dtype=float, copy=True)

    ts_num = pd.to_numeric(raw_ts, errors="coerce")
    non_blank = raw_ts.notna() & (raw_ts.astype(str).str.strip() != "")
    if non_blank.any() and ts_num[non_blank].notna().all():
        return ts_num.to_numpy(dtype=float, copy=True)

    dt = pd.to_datetime(raw_ts, utc=True, errors="coerce", format="ISO8601")
    ts_arr = np.full(len(raw_ts), np.nan, dtype=float)
    valid_mask = dt.notna().to_numpy()
    if valid_mask.any():
        epoch = pd.Timestamp("1970-01-01", tz="UTC")
        ts_arr[valid_mask] = (dt[valid_mask] - epoch).dt.total_seconds().to_numpy(dtype=float)
    return ts_arr


def load_segments(csv_path: str | Path, split: str = "all") -> List[Segment]:
    """Load telemetry segments from CSV, optionally filtering by train/test split."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {path}")
    if path.is_dir():
        raise ValueError(f"Expected a CSV file path, got directory: {path}")

    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"Empty CSV file: {path}") from exc

    if df.empty:
        raise ValueError(f"CSV file contains no rows: {path}")

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(sorted(missing))}")

    has_train = "train" in df.columns
    if has_train:
        is_train_col = _parse_bool_col(df["train"])
        if split == "train":
            df = df.loc[is_train_col].assign(_is_train=True)
        elif split == "test":
            df = df.loc[~is_train_col].assign(_is_train=False)
        elif split == "all":
            df = df.assign(_is_train=is_train_col)
        else:
            raise ValueError(
                f"Invalid split filter: {split}. Must be 'train', 'test', or 'all'."
            )
    elif split in ("train", "test"):
        raise ValueError(f"Split filter '{split}' requested, but 'train' column is missing.")

    if df.empty:
        raise ValueError(f"No data rows remaining after filtering for split='{split}'.")

    has_label = "anomaly" in df.columns or "label" in df.columns
    if "anomaly" in df.columns:
        df = df.assign(_label=_parse_label_col(df["anomaly"]))
    elif "label" in df.columns:
        df = df.assign(_label=_parse_label_col(df["label"]))

    ts_arr = _parse_timestamps(df["timestamp"])
    val_arr = pd.to_numeric(df["value"], errors="coerce").to_numpy(dtype=float)
    df = df.assign(_ts=ts_arr, _val=val_arr)

    segments: List[Segment] = []
    for seg_id, group in df.groupby("segment", sort=False):
        seg_name = str(seg_id)
        channels = group["channel"].unique()
        if len(channels) > 1:
            raise ValueError(f"Segment '{seg_name}' contains multiple channels: {channels}")

        label_val: Optional[int] = None
        if has_label:
            labels = group["_label"].unique()
            if len(labels) > 1:
                raise ValueError(f"Label not constant in segment '{seg_name}': found {labels}")
            label_val = int(labels[0])

        train_val: Optional[bool] = None
        if has_train:
            trains = group["_is_train"].unique()
            if len(trains) > 1:
                raise ValueError(f"Train split flag not constant in segment '{seg_name}'")
            train_val = bool(trains[0])

        segments.append(
            Segment(
                id=seg_name,
                channel=str(channels[0]),
                timestamps=group["_ts"].to_numpy(dtype=float, copy=True),
                values=group["_val"].to_numpy(dtype=float, copy=True),
                label=label_val,
                is_train=train_val,
            )
        )

    return segments
