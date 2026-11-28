# Day 0 Dataset Inspection Notes (ESA OPS-SAT-AD)

Inspected `data/segments.csv` (`303,493` rows, `2,123` segments) from [Zenodo record 15108715](https://zenodo.org/records/15108715):

- **Total segments**: `2,123` (`1,594` train / `529` test)
- **Ground-truth column (`anomaly`)**:
  - Train split: `1,273` nominal (`anomaly=0`), `321` anomalous (`anomaly=1`)
  - Test split: `416` nominal (`anomaly=0`), `113` anomalous (`anomaly=1`)
  - Note: The `label` column in `segments.csv` holds the constant task tag `'anomaly'` for every row; the binary target is in `anomaly` (`0`/`1`). `telemcheck.loader` automatically uses `anomaly` when present and falls back to `label` otherwise.
- **Channels (9 CADC channels)**: `CADC0873` (593), `CADC0872` (546), `CADC0888` (252), `CADC0892` (211), `CADC0874` (194), `CADC0884` (158), `CADC0894` (144), `CADC0890` (14), `CADC0886` (11).
- **Sampling rates**: Mixed `1` s (`237,165` rows) and `5` s (`66,328` rows), justifying `dt`-normalized `rate_of_change` and median-`dt`-relative `gaps` checks.
- **Segment lengths**: Shortest `8` points (`segment=1069`), longest `1,040` points (`segment=322`).
- **Invariants**: `anomaly`, `channel`, and `train` are 100% constant within each segment; `0` missing/NaN values and strictly increasing ISO-8601 UTC timestamps across all `2,123` segments.
