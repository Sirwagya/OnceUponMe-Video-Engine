#!/usr/bin/env python3
"""
Legacy wrapper — delegates to oum.cli.automate.
This file exists for backward compatibility only.
Use `python automate.py` from the project root or `make run` instead.
"""
from oum.cli.automate import main

if __name__ == "__main__":
    main()
