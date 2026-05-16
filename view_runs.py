#!/usr/bin/env python3
"""
OnceUponMe Run History Viewer Wrapper
======================================
This is a convenience wrapper for oum.cli.viewer.
"""

import sys
import os

# Add the current directory to sys.path to ensure oum package can be found
sys.path.append(os.path.abspath("."))

from oum.cli.viewer import main

if __name__ == "__main__":
    main()
