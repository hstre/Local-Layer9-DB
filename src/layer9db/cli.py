"""Minimal command line: verify, rebuild, get, search, open, view, metrics, task, queue, op.

The full working CLI (claim, link, pack, intake, review, gaps, due) is Phase 2.
The data root is ``$L9_HOME`` or ``./data``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import linkprov, metrics, packets, query, tasks
from .engine import Layer9, OpError
from .journal import JournalError


def _root(arg: str | None) -> Path:
    return Path(arg or os.environ.get("L9_HOME") or "data")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="l9", description="Local Layer-9 DB")
    ap.add_argument("--home", help="data root (default: $L9_HOME or ./data)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify", help="verify the journal hash chain and the cache")
    sub.add_parser("rebuild", help="rebuild the SQLite cache from the journal")
    g = sub.add_parser("get", help="show one object with all derived fields; for a link "
                                      "its provenance and counter-checks (ADR-0016)")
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
    t = sub.add_parser("task", help="tasks (ADR-0004): list | show | overdue")
    t.add_argument("action", choices=["list", "show", "overdue"])
    t.add_argument("ref", nargs="?", help="W-n or task_key (show)")
    t.add_argument("--status", help="filter: open, claimed, done, expired, stalled, …")
    t.add_argument("--reader", help="identity reading (own embargoed proposals)")
    t.add_argument("--now", help="report time (overdue; default: journal time)")
    a = sub.add_parser("auto", help="automatic regular operation (ADR-0005 §4): status | step")
    a.add_argument("action", choices=["status", "step"])
    a.add_argument("--actor", help="automation identity (step)")
    a.add_argument("--now", help="report time for overdue checks (status; default: journal time)")
    q = sub.add_parser("queue", help="WORK_QUEUE.md: the derived work queue (ADR-0010 E5)")
    q.add_argument("--out", help="write to this file instead of stdout")
    st = sub.add_parser("site", help="dashboard (ADR-0012): static page, derived view")
    st.add_argument("--out", required=True, help="output directory")
    st.add_argument("--view", choices=["public", "private"], default="private",
                    help="public: synthetic demo only until real data is released")
    st.add_argument("--activity", help="activity journal directory (optional)")
    st.add_argument("--reader", help="identity reading (private view only)")
    st.add_argument("--demo", action="store_true",
                    help="build the synthetic demo instead (labelled SYNTHETISCH)")
    st.add_argument("--work", help="working directory for the demo journals")
    o = sub.add_parser("op", help="submit one operation (the only write path): "
                                  "op NAME JSON --actor I-n [--via I-m …]")
    o.add_argument("name")
    o.add_argument("payload", help="JSON object")
    o.add_argument("--actor", required=True)
    o.add_argument("--via", action="append", default=[])
    args = ap.parse_args(argv)

    if args.cmd == "site" and args.demo:
        import tempfile

        from . import site
        with tempfile.TemporaryDirectory() as tmp:
            out = site.demo(args.work or tmp, args.out, view=args.view)
        print(f"synthetic demo written to {out}")
        return 0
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
            node = (linkprov.view(db.conn, args.handle, reader=args.reader)
                    if args.handle.startswith("L-") else
                    query.get(db.conn, args.handle, reader=args.reader))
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
        elif args.cmd == "site":
            from datetime import UTC, datetime

            from . import activity, site
            if args.view == "public" and args.reader:
                print("the public view has no reader", file=sys.stderr)
                return 1
            try:
                act = activity.Activity(args.activity, db) if args.activity else None
            except activity.ActivityError as exc:
                print(str(exc), file=sys.stderr)
                return 1
            try:
                out = site.build(db, act, args.out, view=args.view, reader=args.reader,
                                 generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 1
            finally:
                if act:
                    act.close()
            print(f"{args.view} view written to {out}")
        elif args.cmd == "auto":
            from . import automation, sealing
            if args.action == "status":
                out = {"ready": automation.ready(db.conn),
                       "attention": automation.attention(db.conn, args.now)}
            else:
                if not args.actor:
                    print("auto step needs --actor (the automation identity)", file=sys.stderr)
                    return 1
                try:
                    priv = sealing.load_private_key_from_env()
                except sealing.SealError as exc:
                    print(f"reveal key unusable: {exc}", file=sys.stderr)
                    return 1
                out = automation.step(db, args.actor, priv)
                priv = None
            print(json.dumps(out, ensure_ascii=False, indent=2))
        elif args.cmd == "task" and args.action == "overdue":
            from . import automation
            out = [{"task_id": t["task_id"], "kind": k, "detail": d, "action": act}
                   for t, k, d, act in automation.overdue(db.conn, args.now)]
            print(json.dumps(out, ensure_ascii=False, indent=2))
        elif args.cmd == "task":
            if args.action == "list":
                out = tasks.list_tasks(db.conn, reader=args.reader, status=args.status)
            else:
                if not args.ref:
                    print("task show needs W-n or a task_key", file=sys.stderr)
                    return 1
                try:
                    out = tasks.task_pack(db.conn, args.ref, reader=args.reader)
                except KeyError:
                    print(f"no task {args.ref!r} visible to "
                          f"{args.reader or 'an anonymous reader'}", file=sys.stderr)
                    return 1
            print(json.dumps(out, ensure_ascii=False, indent=2))
        elif args.cmd == "queue":
            from . import work_queue
            _, head = db.verify()
            md = work_queue.render(db.conn, head)
            if args.out:
                Path(args.out).write_text(md, encoding="utf-8")
            else:
                print(md, end="")
        elif args.cmd == "op":
            try:
                res = db.submit(args.name, json.loads(args.payload), actor=args.actor,
                                via=args.via)
            except OpError as exc:
                print(f"refused: {exc}", file=sys.stderr)
                return 4
            print(json.dumps({"seq": res.seq, "handles": res.handles, "notes": res.notes},
                             ensure_ascii=False, indent=2))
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
