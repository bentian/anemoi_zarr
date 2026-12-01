"""Build anemoi-datasets compatible Zarr stores from CSV time-series files."""
from anemoi_common.config import load_config

from .builder import build

__all__ = ["build", "load_config"]
