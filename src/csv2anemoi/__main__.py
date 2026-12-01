"""Allow ``python -m csv2anemoi config.yaml``."""
import sys

from .cli import main

sys.exit(main())
