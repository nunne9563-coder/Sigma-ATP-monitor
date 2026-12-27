"""Compatibility shim for Sigma ATP Monitor.

Canonical implementation lives in scripts/sigma_atp.py so the skill script
stays fully self-contained for agent-skill packaging.
"""

import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from scripts.sigma_atp import (  # noqa: E402
    SigmaATPMonitor,
    __version__,
    classify_phase,
    classify_source,
    compute_quota,
    estimate_tokens,
    format_report,
    main,
    run_selftest,
    safe_slug,
)

if __name__ == "__main__":
    raise SystemExit(main())
