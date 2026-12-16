"""Run the synthetic end-to-end research run (ADR-0005 §5): no API calls, no costs.

    python tools/synthetic_run.py              # all scenarios, summary
    python tools/synthetic_run.py --json       # full reports

Each scenario runs in a fresh temporary node with an in-memory key pair; nothing is kept.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from layer9db import synthetic  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="synthetic end-to-end run")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("scenarios", nargs="*", default=list(synthetic.SCENARIOS))
    args = ap.parse_args(argv)
    reports = []
    for s in args.scenarios:
        with tempfile.TemporaryDirectory() as d:
            reports.append(synthetic.run(Path(d) / "l9", s))
    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return 0
    for r in reports:
        print(f"== {r['scenario']}: {r['claim']} → {r['epistemic_status']} "
              f"(round {r['phase']}, regular disclosure: {r['regular_disclosure']}, "
              f"rebuild identical: {r['rebuild_identical']}, plaintext before disclosure: "
              f"{r['plaintext_in_journal_before_disclosure']})")
        for line in r["log"]:
            print("   ", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
