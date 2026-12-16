"""Minimal command line (Phase 1): verify, rebuild, get, search, open.

The full working CLI (claim, link, pack, intake, review, gaps, due) is Phase 2.
The data root is ``$L9_HOME`` or ``./data``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import query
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
    s = sub.add_parser("search", help="full-text search")
    s.add_argument("query")
    sub.add_parser("open", help="open items: proposals, conflicts, branches, gaps")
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
            node = query.get(db.conn, args.handle)
            if node is None:
                print(f"{args.handle}: not found", file=sys.stderr)
                return 1
            print(json.dumps(node, ensure_ascii=False, indent=2))
        elif args.cmd == "search":
            for h in query.search(db.conn, args.query):
                print(h, query.get(db.conn, h)["text"])
        elif args.cmd == "open":
            print(json.dumps(query.open_items(db.conn), indent=2))
    except JournalError as exc:
        print(f"journal error: {exc}", file=sys.stderr)
        return 2
    finally:
        db.close()
    return 0
