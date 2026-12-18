"""Re-run the recorded checks of claims and write a reproduction proposal (ADR-0009 rule 2).

For every primary check of the named claims whose method names a script artifact in this
repository, the script is run again (``python -I <artifact>``, repository root as working
directory, no network needed) and the sha256 of its standard output is compared with the recorded
output hash. The result is a *proposal* in the format of ``tools/apply_proposal.py``:

* ``register_identity`` of the runner (a ``tool`` identity, registered by the human I-1), unless
  an identity with that label exists already;
* one ``record_check`` with ``reproduces`` per re-run check, authored by the runner, carrying the
  hash that was actually obtained — also when it differs (the engine then raises the objection
  itself; a failed reproduction is never dropped).

A reproduction shows reproducibility only: the same artifact gives the same output on another
machine. It is no second derivation and says nothing about mathematical correctness.

With ``--activity-out`` the run is also the first real *observer* (ADR-0012 §7, decision on
§5 question 5): it writes an activity proposal (``activity_proposal.json``) recording, as
technical evidence, which script versions it fetched and ran with which exit code and output
hash, ended with the monitored event count, plus the runner's own declared work claim ("the
recorded outputs were reproduced"), which the overclaim control then judges. Activity data
belongs in the private repository: the file is not committed here; it is applied there with
``tools/apply_activity_proposal.py`` after approval.

Nothing is written to a journal. The proposal is applied only after the project lead's approval:

    python tools/reproduction_proposal.py data C-48 --out research/kleinflasche/validation/...
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

from layer9db import Layer9

ROOT = Path(__file__).resolve().parent.parent
RUNNER_LABEL = "GitHub Actions · Reproduktion (Werkzeug, kein Modell)"
OBSERVER_LABEL = "GitHub Actions · Beobachter der Reproduktion (Werkzeug, kein Modell)"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _environment() -> dict[str, str]:
    env = {"python": platform.python_version(), "platform": platform.platform()}
    if os.environ.get("GITHUB_RUN_ID"):
        env["run"] = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
                      f"{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/"
                      f"{os.environ['GITHUB_RUN_ID']}")
        env["commit"] = os.environ.get("GITHUB_SHA", "")
    return env


def build(home: Path, claims: list[str], out_dir: Path, *,
          label: str = RUNNER_LABEL) -> dict[str, Any]:
    db = Layer9(home)
    try:
        conn = db.conn
        existing = conn.execute("SELECT handle FROM identities WHERE label=?",
                                (label,)).fetchone()
        runner = existing[0] if existing else "$runner"
        ops: list[dict[str, Any]] = []
        if not existing:
            ops.append({"ref": "$runner", "op": "register_identity", "actor": "I-1",
                        "payload": {"kind": "tool", "label": label}})
        env = _environment()
        report: list[dict[str, Any]] = []
        out_dir.mkdir(parents=True, exist_ok=True)
        for claim in claims:
            for c in conn.execute("SELECT * FROM checks WHERE claim=? AND reproduces IS NULL "
                                  "ORDER BY seq", (claim,)):
                mdata = json.loads(conn.execute("SELECT data_json FROM nodes WHERE handle=?",
                                                (c["method"],)).fetchone()[0] or "{}")
                art = mdata.get("artifact") or {}
                data = json.loads(c["data_json"])
                entry: dict[str, Any] = {"check": c["handle"], "claim": claim,
                                         "method": c["method"], "artifact": art.get("ref")}
                path = ROOT / str(art.get("ref") or "")
                if not art.get("ref") or not path.is_file():
                    entry["skipped"] = "no script artifact in this repository"
                    report.append(entry)
                    continue
                if _sha(path.read_bytes()) != art.get("sha256"):
                    entry["skipped"] = "artifact on disk differs from the recorded hash"
                    report.append(entry)
                    continue
                run = subprocess.run([sys.executable, "-I", str(path)], cwd=ROOT,
                                     capture_output=True, timeout=600, check=False)
                out_name = f"{c['handle']}.out"
                (out_dir / out_name).write_bytes(run.stdout)
                got = _sha(run.stdout)
                entry.update({"returncode": run.returncode, "output_sha256": got,
                              "recorded_output_sha256": c["output_sha"],
                              "matches": got == c["output_sha"]})
                report.append(entry)
                if run.returncode != 0:
                    entry["skipped"] = "the script failed; no reproduction is proposed"
                    continue
                payload = {
                    "target": claim, "method": c["method"], "result": c["result"],
                    "scope": c["scope"], "reproduces": c["handle"],
                    "description": (f"re-run of {c['handle']} by an automated runner: "
                                    f"python -I {art['ref']} (Python {env['python']}, "
                                    f"{env['platform']}"
                                    + (f", {env['run']}" if env.get("run") else "") + "); "
                                    "reproducibility only, no derivation"),
                    "input": data.get("input"),
                    "output": {"ref": f"{out_dir.relative_to(ROOT).as_posix()}/{out_name}"
                               if out_dir.is_relative_to(ROOT) else out_name,
                               "sha256": got},
                }
                if data.get("formalization"):
                    payload["formalization"] = data["formalization"]
                for k in ("bound", "domain", "witness"):
                    if data.get(k) is not None:
                        payload[k] = data[k]
                ops.append({"op": "record_check", "actor": runner, "payload": payload})
        head = conn.execute("SELECT value FROM meta WHERE key='head'").fetchone()[0]
    finally:
        db.close()
    proposal = {
        "about": ("Reproduktionsvorschlag (ADR-0009 Regel 2): ein automatisierter Lauf führt die "
                  "Skripte der aufgezeichneten Prüfungen erneut aus. Zeigt Reproduzierbarkeit, "
                  "keine Herleitung und keine mathematische Richtigkeit. Nicht angewandt; "
                  "anwenden nur nach Freigabe des Projektleiters."),
        "base_journal": head, "environment": env, "claims": claims,
        "report": report, "ops": ops,
    }
    (out_dir / "proposal.json").write_text(json.dumps(proposal, indent=1, ensure_ascii=False)
                                           + "\n")
    return proposal


def activity_proposal(proposal: dict[str, Any], *, label: str = RUNNER_LABEL,
                      observer_label: str = OBSERVER_LABEL) -> dict[str, Any]:
    """The activity record of one reproduction run, as a proposal for the private activity
    journal. Observer and participant are two tool identities of the same workflow run: the
    evidence is as strong as the GitHub runner, no stronger (identity declared, not signed)."""
    env = proposal["environment"]
    run = env.get("run", "").rsplit("/", 1)[-1] or "local"
    order, session = f"REPRO-{run}", f"repro-{run}"
    main_ops = [
        {"ref": "$runner", "op": "register_identity", "actor": "I-1",
         "payload": {"kind": "tool", "label": label}},
        {"ref": "$observer", "op": "register_identity", "actor": "I-1",
         "payload": {"kind": "tool", "label": observer_label}},
    ]
    ops: list[dict[str, Any]] = [
        {"op": "register_observer", "actor": "I-1", "if_absent": True,
         "payload": {"identity": "$observer",
                     "channels": {"fetched": "complete", "executed": "complete"}}},
    ]
    resources: dict[tuple[str, str], dict[str, Any]] = {}
    for e in proposal["report"]:
        if e.get("artifact") and "returncode" in e:
            path = ROOT / e["artifact"]
            res = {"rid": e["artifact"], "sha256": _sha(path.read_bytes())}
            if (res["rid"], res["sha256"]) not in resources:
                resources[(res["rid"], res["sha256"])] = res
                ops.append({"op": "register_resource", "actor": "$observer", "if_absent": True,
                            "payload": {**res, "kind": "script", "unit": "line",
                                        "size": max(1, len(path.read_text().splitlines())),
                                        "label": e["artifact"], "public_label": e["artifact"]}})
            e["_res"] = res
    ops += [
        {"op": "define_order", "actor": "I-1",
         "payload": {"order": order, "claims": proposal["claims"],
                     "question": "Reproduktion der aufgezeichneten Prüfungen "
                                 + ", ".join(proposal["claims"]),
                     "participants": {"$runner": "observed_only"}}},
        {"op": "define_scope", "actor": "I-1",
         "payload": {"order": order, "items": [{"resource": r} for r in resources.values()]}},
        {"op": "session_open", "actor": "$observer",
         "payload": {"session": session, "participant": "$runner", "order": order,
                     "complete": ["executed", "fetched"]}},
    ]
    events, claims = 0, []
    for e in proposal["report"]:
        if "_res" not in e:
            ops.append({"op": "failed", "actor": "$observer",
                        "payload": {"session": session, "step": f"re-run {e['check']}",
                                    "error": e.get("skipped", "not run")}})
            events += 1
            continue
        res = e.pop("_res")
        ops.append({"op": "fetched", "actor": "$observer",
                    "payload": {"session": session, "resource": res}})
        ops.append({"op": "executed", "actor": "$observer",
                    "payload": {"session": session, "script": res, "check": e["check"],
                                "exit_code": e["returncode"],
                                "output_sha256": e["output_sha256"]}})
        events += 2
        claims.append({"kind": "executed", "script": res,
                       "output_sha256": e["recorded_output_sha256"]})
    ops.append({"op": "session_close", "actor": "$observer",
                "payload": {"session": session, "count": events}})
    if claims:
        ops.append({"op": "work_claim", "actor": "$runner",
                    "payload": {"order": order, "items": claims}})
    return {
        "about": ("Tätigkeitsvorschlag (ADR-0012): technische Nachweise des Reproduktionslaufs "
                  "durch den CI-Beobachter und die erklärte Arbeitsbehauptung des Läufers. "
                  "Gehört in das private Tätigkeitsjournal; anwenden nur nach Freigabe."),
        "base_journal": proposal["base_journal"], "environment": env,
        "main_ops": main_ops, "activity_ops": ops,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("home", type=Path)
    ap.add_argument("claims", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--activity-out", type=Path,
                    help="also write activity_proposal.json here (not into the public repo)")
    a = ap.parse_args(argv)
    p = build(a.home, a.claims, a.out.resolve())
    if a.activity_out:
        a.activity_out.mkdir(parents=True, exist_ok=True)
        (a.activity_out / "activity_proposal.json").write_text(
            json.dumps(activity_proposal(p), indent=1, ensure_ascii=False) + "\n")
    for e in p["report"]:
        print(f"{e['check']:6} {e.get('skipped') or ('match' if e['matches'] else 'DIFFERS')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
