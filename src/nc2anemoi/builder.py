"""Orchestration for NetCDF -> anemoi Zarr."""
from __future__ import annotations

from anemoi_common.builder import build as _build

from .reader import read_grid, read_source


def build(cfg: dict, overwrite: bool = False, block: int = 366) -> str:
    """Build the Zarr store described by ``cfg`` from NetCDF files."""
    return _build(
        cfg,
        read_source_fn=read_source,
        read_grid_fn=read_grid,
        overwrite=overwrite,
        block=block,
        created_by="nc2anemoi",
    )
