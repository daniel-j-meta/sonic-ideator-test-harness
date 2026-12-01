#!/usr/bin/env python3
"""Game-state recorder entry point.

The recorder lives in ideator/capture.py. This file only delegates to it,
so the recorder command still works from game_state/.
"""
import importlib.util
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_IMPL = os.path.join(os.path.dirname(_HERE), "ideator", "capture.py")

_spec = importlib.util.spec_from_file_location("ideator_capture", _IMPL)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

if __name__ == "__main__":
    sys.exit(_module.main())
