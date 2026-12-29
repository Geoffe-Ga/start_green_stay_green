#!/usr/bin/env python3
"""Entry point for the clicklist skill: ``python3 -I clicklist.py --help``."""

import sys
from pathlib import Path

# The kit sits in a skill folder that a project may keep in git, so leave no __pycache__ there.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from clicklist_kit.cli import main  # noqa: E402 - the path has to be set first

if __name__ == "__main__":
    sys.exit(main())
