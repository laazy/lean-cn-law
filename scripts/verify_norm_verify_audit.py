#!/usr/bin/env python3
"""Compatibility entrypoint; implementation lives in scripts/verification/verify_norm_verify_audit.py."""
import sys
from verification import verify_norm_verify_audit as _implementation

if __name__ == "__main__":
    raise SystemExit(_implementation.main())
else:
    sys.modules[__name__] = _implementation
