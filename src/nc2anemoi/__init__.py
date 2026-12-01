"""Build anemoi-datasets compatible Zarr stores from folders of NetCDF files."""
from anemoi_common.config import load_config

from .builder import build

__all__ = ["build", "load_config"]
