"""Apply an activity proposal (ADR-0012) — the main-journal identities it needs and its
activity records. Format::

    {"main_ops": [{"ref": "$observer", "op": "register_identity", ...}],
     "activity_ops": [{"op": "session_open", "actor": "$observer", "payload": {...}}, ...]}

``$name`` references are resolved as in ``tools/apply_proposal.py``. A ``register_identity``
whose label is registered already resolves to the existing identity instead of registering a
second one; an activity op with ``"if_absent": true`` (observer, resource) is skipped if it
exists. Every operation goes through ``Layer9.submit`` or ``Activity.submit``.

Default is a dry run on temporary copies: it prints the records and the overclaim verdicts.
``--write`` applies the main ops to the main node (a change of ``data/``) and the activity ops
to the activity journal, which must lie in the private repository (refused inside the public
one). ``--write`` needs the explicit approval of the project lead.

    python tools/apply_activity_proposal.py data /path/to/private/activity proposal.json
"""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path
from typing import Any

from layer9db import Layer9
from layer9db.activity import Activity, ActivityError, export
from layer9db.canonical import loads_strict


def _resolve(obj: Any, refs: dict[str, str]) -> Any:
    """``$name`` → handle, in values *and* keys (participants are keyed by identity)."""
    if isinstance(obj, str) and obj.startswith("$"):
        if obj not in refs:
            raise KeyError(f"unresolved reference {obj}")
        return refs[obj]
    if isinstance(obj, list):
        return [_resolve(x, refs) for x in obj]
    if isinstance(obj, dict):
        return {_resolve(k, refs): _resolve(v, refs) for k, v in obj.items()}
    return obj


def apply(main: Layer9, act_root: Path, proposal: dict[str, Any]) -> list[dict[str, Any]]:
    refs: dict[str, str] = {}
    for op in proposal.get("main_ops", []):
        p = _resolve(op["payload"], refs)
        if op["op"] == "register_identity":
            row = main.conn.execute("SELECT handle FROM identities WHERE label=?",
                                    (p["label"],)).fetchone()
            if row:
                refs[op["ref"]] = row[0]
                print(f"    main  {op['op']:<18} {p['label']} -> {row[0]} (exists)")
                continue
        res = main.submit(op["op"], p, actor=_resolve(op.get("actor"), refs))
        if op.get("ref"):
            refs[op["ref"]] = res.handle
        print(f"    main  {op['op']:<18} -> {res.handle}")
    act = Activity(act_root, main)
    try:
        for op in proposal["activity_ops"]:
            p = _resolve(op["payload"], refs)
            try:
                w = act.submit(op["op"], p, actor=_resolve(op["actor"], refs))
            except ActivityError as exc:
                if op.get("if_absent") and exc.code == "exists":
                    print(f"    act   {op['op']:<18} (exists, skipped)")
                    continue
                raise
            print(f"    act   {op['op']:<18} -> {w.handle}")
        return export(act)["verdicts"]
    finally:
        act.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("home", type=Path, help="main node (e.g. data)")
    ap.add_argument("activity", type=Path, help="activity journal (private repository)")
    ap.add_argument("proposal", type=Path)
    ap.add_argument("--write", action="store_true", help="apply for real (needs approval)")
    a = ap.parse_args(argv)
    proposal = loads_strict(a.proposal.read_text(encoding="utf-8"))   # refuses duplicate keys
    if a.write:
        main_db = Layer9(a.home)
        verdicts = apply(main_db, a.activity, proposal)
        main_db.close()
    else:
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(a.home / "journal", Path(tmp) / "main" / "journal")
            if (a.activity / "events.jsonl").exists():
                (Path(tmp) / "act").mkdir()
                shutil.copy(a.activity / "events.jsonl", Path(tmp) / "act" / "events.jsonl")
            main_db = Layer9(Path(tmp) / "main")
            print("DRY RUN on temporary copies — nothing written")
            verdicts = apply(main_db, Path(tmp) / "act", proposal)
            main_db.close()
    for v in verdicts:
        print(f"{v['ref']:7} {v['participant']:5} {v['level']:9} {v['verdict']:20} "
              f"{v['item_text'] if 'item_text' in v else v['item']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
