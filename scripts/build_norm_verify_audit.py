#!/usr/bin/env python3
"""Compatibility entrypoint; implementation lives in scripts/generation/build_norm_verify_audit.py."""
import sys
from generation import build_norm_verify_audit as _implementation

if __name__ == "__main__":
    raise SystemExit(_implementation.main())
else:
    sys.modules[__name__] = _implementation
