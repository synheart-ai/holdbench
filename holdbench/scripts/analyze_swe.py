"""Analysis for the real-repository check (research/SWE_GROUNDED.md).

Runs scripts/analyze_test4.py unchanged on the `swe` split: its only split-specific line is
scen.discover("test4"), which this wrapper redirects to "swe".

  python scripts/analyze_swe.py RUN_DIR
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_test4  # noqa: E402

_discover = analyze_test4.scen.discover
analyze_test4.scen.discover = lambda split: _discover("swe" if split == "test4" else split)

if __name__ == "__main__":
    analyze_test4.main(sys.argv[1])
