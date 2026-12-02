#!/usr/bin/env python3
"""Entry point alias so `python3 main.py ...` behaves exactly like `python3 beadbay.py ...`."""

import sys

from beadbay import main

if __name__ == "__main__":
    sys.exit(main())
