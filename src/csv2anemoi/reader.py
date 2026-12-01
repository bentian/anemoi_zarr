"""Reading scalar time-series variables from CSV files."""
from __future__ import annotations

import logging
import os

import numpy as np
import pandas as pd
import xarray as xr

from anemoi_common.config import list_files, variable_specs

LOG = logging.getLogger(__name__)

CSV_TIME_NAMES = ("time", "valid_time", "t", "date", "日期")


def _find_csv_time_col(columns: pd.Index, coord: str | None, filename: str) -> str:
    """Return the time column name in a CSV DataFrame."""
    if coord is not None:
        if coord in columns:
            return coord
        raise KeyError(f"no time column {coord!r} in {filename}")
    lowered = {c.lower(): c for c in columns}
    for cand in CSV_TIME_NAMES:
        if cand.lower() in lowered:
            return lowered[cand.lower()]
    raise KeyError(f"no time column ({'/'.join(CSV_TIME_NAMES)}) in {filename}")


def _parse_csv_series(series: pd.Series) -> np.ndarray:
    """Convert a CSV column to float32, stripping trailing '%' if present."""
    if pd.api.types.is_numeric_dtype(series):
        return series.to_numpy(dtype="float32")
    cleaned = series.astype(str).str.strip().str.rstrip("%")
    return pd.to_numeric(cleaned, errors="coerce").to_numpy(dtype="float32")


def read_grid(src: dict) -> tuple[np.ndarray, np.ndarray]:
    """Fallback 1x1 grid for scalar CSV sources."""
    list_files(src, default_pattern="*.csv")
    return np.array([0.0], dtype="float64"), np.array([0.0], dtype="float64")


def _read_csv_file(path: str, src: dict, t0: pd.Timestamp,
                   t1: pd.Timestamp) -> list[tuple[str, xr.DataArray, dict]]:
    """Read requested scalar time-series variables from one CSV file within [t0, t1]."""
    df = pd.read_csv(path, encoding=src.get("encoding", "utf-8-sig"))
    df.columns = df.columns.astype(str).str.strip()
    present = [(v, level, key) for v, level, key in variable_specs(src) if v in df.columns]
    if not present:
        return []

    tcol = _find_csv_time_col(df.columns, src.get("time_coord"), path)
    times = pd.DatetimeIndex(pd.to_datetime(df[tcol]))
    idx = np.flatnonzero(
        (times >= t0) & (times <= t1) &
        ~((times.month == 2) & (times.day == 29))
    )
    if idx.size == 0:
        return []

    LOG.info("  %s: %s, %d steps", os.path.basename(path), [k for _, _, k in present], idx.size)
    out = []
    for var, level, key in present:
        if level is not None:
            raise ValueError(f"{path}: CSV source does not support pressure levels ({var})")
        vals = _parse_csv_series(df[var].iloc[idx])
        da = xr.DataArray(vals, dims=("time",), coords={"time": times[idx].values})
        out.append((key, da, {"source_name": var}))
    return out


def _combine(pieces: list[xr.DataArray]) -> xr.DataArray:
    """Concatenate per-file 1D time series along time."""
    da = xr.concat(pieces, dim="time", join="override") if len(pieces) > 1 else pieces[0]
    return da.sortby("time").drop_duplicates("time")


def read_source(src: dict, t0: pd.Timestamp, t1: pd.Timestamp):
    """Return ({variable: DataArray(time)}, {variable: attrs}) for [t0, t1]."""
    pieces = {key: [] for _, _, key in variable_specs(src)}
    attrs = {}
    for path in list_files(src, default_pattern="*.csv"):
        for var, da, var_attrs in _read_csv_file(path, src, t0, t1):
            pieces[var].append(da)
            attrs.setdefault(var, var_attrs)

    arrays = {}
    for var, lst in pieces.items():
        if not lst:
            raise ValueError(f"variable '{var}' not found in {src['path']}/{src['pattern']} "
                             f"between {t0} and {t1}")
        arrays[var] = _combine(lst)
    return arrays, attrs
