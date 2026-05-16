#!/usr/bin/env python3
"""
Legacy wrapper — delegates to oum.cli.viewer.
This file exists for backward compatibility only.
Use `make runs` or `python -m oum.cli.viewer` instead.
"""
from oum.cli.viewer import main

if __name__ == "__main__":
    main()
