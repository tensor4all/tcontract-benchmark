"""Entry point for `python3 -m scripts.zqcbench_l2` or `python3 -m zqcbench_l2`."""
from __future__ import annotations

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
