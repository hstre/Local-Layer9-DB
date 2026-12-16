"""Minimal command line: verify, rebuild, get, search, open, view, metrics.

The full working CLI (claim, link, pack, intake, review, gaps, due) is Phase 2.
The data root is ``$L9_HOME`` or ``./data``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import metrics, packets, query
from .engine import Layer9
from .journal import JournalError


def _root(arg: str | None) -> Path:
    return Path(arg or os.environ.get("L9_HOME") or "data")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="l9", description="Local Layer-9 DB")
    ap.add_argument("--home", help="data root (default: $L9_HOME or ./data)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify", help="verify the journal hash chain and the cache")
    sub.add_parser("rebuild", help="rebuild the SQLite cache from the journal")
    g = sub.add_parser("get", help="show one object with all derived fields")
    g.add_argument("handle")
    g.add_argument("--reader", help="identity reading (sealed review content: own only)")
    s = sub.add_parser("search", help="full-text search")
    s.add_argument("query")
    sub.add_parser("open", help="open items: proposals, conflicts, rounds, objections, gaps")
    v = sub.add_parser("view", help="Markdown views (ADR-0001): blind | antidelphi | "
                                    "objections | deps | report")
    v.add_argument("kind", choices=["blind", "antidelphi", "objections", "deps", "report"])
    v.add_argument("handle", nargs="?")
    v.add_argument("--reader", help="identity reading (duty list; own sealed content)")
    sub.add_parser("metrics", help="research metrics; error rates only against a reference")
    args = ap.parse_args(argv)

    try:
        db = Layer9(_root(args.home))
    except JournalError as exc:
        print(f"journal error: {exc}", file=sys.stderr)
        return 2
    try:
        if args.cmd == "verify":
            n, head = db.verify()
            print(f"ok: {n} operations, head {head[:16]}…")
        elif args.cmd == "rebuild":
            db.rebuild()
            print("rebuilt")
        elif args.cmd == "get":
            node = query.get(db.conn, args.handle, reader=args.reader)
            if node is None:
                print(f"{args.handle}: not found", file=sys.stderr)
                return 1
            print(json.dumps(node, ensure_ascii=False, indent=2))
        elif args.cmd == "search":
            for h in query.search(db.conn, args.query):
                print(h, query.get(db.conn, h)["text"])
        elif args.cmd == "open":
            print(json.dumps(query.open_items(db.conn), indent=2))
        elif args.cmd == "view":
            if args.kind != "objections" and not args.handle:
                print(f"view {args.kind} needs a handle", file=sys.stderr)
                return 1
            render = {
                "blind": lambda: packets.blind_packet_md(db.conn, args.handle),
                "antidelphi": lambda: packets.anti_delphi_md(db.conn, args.handle,
                                                             reader=args.reader),
                "objections": lambda: packets.objections_md(db.conn, args.handle,
                                                            reader=args.reader),
                "deps": lambda: packets.dependencies_md(db.conn, args.handle),
                "report": lambda: packets.validation_report_md(db.conn, args.handle),
            }[args.kind]
            try:
                print(render(), end="")
            except packets.BlindViolation as exc:
                print(f"blind: {exc}", file=sys.stderr)
                return 3
        elif args.cmd == "metrics":
            out = {
                "verdict_changes": metrics.verdict_changes(db.conn),
                "objection_outcomes": metrics.objection_outcomes(db.conn),
                "contributions": metrics.contributions(db.conn),
                "error_rate": metrics.error_rate(db.conn),
            }
            print(json.dumps(out, ensure_ascii=False, indent=2))
    except JournalError as exc:
        print(f"journal error: {exc}", file=sys.stderr)
        return 2
    finally:
        db.close()
    return 0
