"""Apply a proposal (a list of journal operations) to a Layer-9 node.

A proposal is the way results are handed in for approval before they enter a shared journal
(ADR-0010, real pilot: "zunächst als nachvollziehbare Prüfvorschläge"). Format::

    {"ops": [{"ref": "$name", "op": "...", "actor": "I-1", "via": ["$claude"],
              "payload": {...}}, ...]}

Strings of the form ``$name`` anywhere in actor, via or payload are replaced by the first handle
returned by the operation that carried ``"ref": "$name"``. Every operation goes through
``Layer9.submit``; nothing else writes.

Default is a dry run on a temporary copy of the node: it prints the handles and the work queue
before and after. ``--write`` applies the proposal to the node itself and needs the explicit
approval of the project lead.

    python tools/apply_proposal.py data research/kleinflasche/pilot/proposal.json
    python tools/apply_proposal.py data research/kleinflasche/pilot/proposal.json --write
"""

from __future__ import annotations

import argparse
import collections
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from layer9db import Layer9, tasks


def _resolve(obj: Any, refs: dict[str, str]) -> Any:
    if isinstance(obj, str) and obj.startswith("$"):
        if obj not in refs:
            raise KeyError(f"unresolved reference {obj}")
        return refs[obj]
    if isinstance(obj, list):
        return [_resolve(x, refs) for x in obj]
    if isinstance(obj, dict):
        return {k: _resolve(v, refs) for k, v in obj.items()}
    return obj


def apply(db: Layer9, proposal: dict[str, Any]) -> dict[str, str]:
    refs: dict[str, str] = {}
    for n, op in enumerate(proposal["ops"], 1):
        res = db.submit(op["op"], _resolve(op["payload"], refs),
                        actor=_resolve(op.get("actor"), refs),
                        via=_resolve(op.get("via") or [], refs))
        if op.get("ref"):
            refs[op["ref"]] = res.handle
        print(f"{n:3d} {op['op']:<18} -> {', '.join(res.handles) or '-'}")
    return refs


def queue_summary(db: Layer9) -> dict[str, int]:
    return dict(sorted(collections.Counter(
        t["task_type"] for t in tasks.list_tasks(db.conn) if t["status"] == "open").items()))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("home", help="Layer-9 node (e.g. data)")
    ap.add_argument("proposal", help="proposal JSON")
    ap.add_argument("--write", action="store_true",
                    help="apply to the node itself (needs the project lead's approval)")
    args = ap.parse_args(argv)
    proposal = json.loads(Path(args.proposal).read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(args.home)
        if not args.write:
            shutil.copytree(home, Path(tmp) / "node")
            home = Path(tmp) / "node"
        db = Layer9(home)
        try:
            before = queue_summary(db)
            refs = apply(db, proposal)
            after = queue_summary(db)
        finally:
            db.close()
    print(json.dumps({"written": args.write, "refs": refs, "queue_before": before,
                      "queue_after": after}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
