#!/usr/bin/env python3
"""Entry point: ``python build_anemoi_zarr.py config.yaml [--overwrite] [--block 366]``.

Dispatches each source to ``csv2anemoi`` when its ``pattern`` ends with ``.csv``,
and to ``nc2anemoi`` otherwise; both share ``anemoi_common``.
"""
import sys

from anemoi_common.builder import build as _build
from anemoi_common.cli import run_cli
from csv2anemoi.reader import read_grid as read_csv_grid
from csv2anemoi.reader import read_source as read_csv_source
from nc2anemoi.reader import read_grid as read_nc_grid
from nc2anemoi.reader import read_source as read_nc_source

DESCRIPTION = """\
Build an anemoi-datasets compatible Zarr store from NetCDF and/or CSV sources.
All variables are aligned on one lat/lon grid and one time axis.
"""


def _is_csv(src: dict) -> bool:
    patterns = src.get("pattern", [])
    if isinstance(patterns, str):
        patterns = [patterns]
    return bool(patterns) and all(p.lower().endswith(".csv") for p in patterns)


def _read_source(src, t0, t1):
    return (read_csv_source if _is_csv(src) else read_nc_source)(src, t0, t1)


def _read_grid(src):
    return (read_csv_grid if _is_csv(src) else read_nc_grid)(src)


def build(cfg: dict, overwrite: bool = False, block: int = 366) -> str:
    """Build the Zarr store described by ``cfg``."""
    return _build(
        cfg,
        read_source_fn=_read_source,
        read_grid_fn=_read_grid,
        overwrite=overwrite,
        block=block,
        created_by="build_anemoi_zarr",
    )


if __name__ == "__main__":
    sys.exit(run_cli(DESCRIPTION, build))
