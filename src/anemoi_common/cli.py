"""Shared command-line interface helpers."""
from __future__ import annotations

import argparse
import importlib
import logging
from typing import Callable

from .config import load_config

LOG = logging.getLogger(__name__)


def check_with_anemoi(path: str) -> None:
    """Open the result with anemoi-datasets, if it is installed."""
    try:
        datasets = importlib.import_module("anemoi.datasets")
    except ImportError:
        LOG.info("anemoi-datasets not installed; skipping open_dataset check")
        return
    ds = datasets.open_dataset(path)
    LOG.info("anemoi open_dataset OK: %s %s %s", ds.shape, ds.variables, ds.frequency)


def run_cli(description: str, build_fn: Callable[..., str], argv=None) -> int:
    """Parse standard arguments, run ``build_fn``, and verify with anemoi-datasets."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("config", help="YAML config file")
    parser.add_argument("--overwrite", action="store_true", help="replace existing output")
    parser.add_argument("--block", type=int, default=366, help="time steps per write block")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = build_fn(load_config(args.config), overwrite=args.overwrite, block=args.block)
    check_with_anemoi(out)
    return 0
