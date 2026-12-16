"""Markdown for job summaries and the watch issue, from `l9 auto step|status` JSON.

Reads handles, actions, results and reasons only; reports contain no review text.
"""

from __future__ import annotations

import json
import sys


def step(report: list[dict]) -> str:
    if not report:
        return "### Layer-9 automation\n\nNo regular transition was due.\n"
    lines = ["### Layer-9 automation", "", "| Round | Action | Result |", "|---|---|---|"]
    for x in report:
        lines.append(f"| {x['round']} | {x['action']} {x.get('to', '')} | {x['result']} |")
    return "\n".join(lines) + "\n"


def status(st: dict) -> str:
    att = st.get("attention", [])
    if not att:
        return "### Layer-9 watch\n\nNothing needs a human.\n"
    lines = ["### Layer-9 watch: needs attention", "", "| Kind | Ref | Detail | Action |",
             "|---|---|---|---|"]
    for x in att:
        lines.append(f"| {x['kind']} | {x['ref']} | {x['detail']} | {x['action']} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    kind, path = sys.argv[1], sys.argv[2]
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    print(step(data) if kind == "step" else status(data))
