"""Command-line interface for nc2anemoi."""
from __future__ import annotations

from anemoi_common.cli import run_cli

from .builder import build

DESCRIPTION = """\
Build an anemoi-datasets compatible Zarr store from folders of NetCDF files.
All variables are aligned on one lat/lon grid and one time axis.
"""


def main(argv=None) -> int:
    """Parse arguments and build the dataset."""
    return run_cli(DESCRIPTION, build, argv=argv)
