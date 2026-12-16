"""Automatic regular operation (ADR-0005 §4).

* :func:`ready` lists the regular transitions whose conditions hold now.
* :func:`step` carries them out as a registered automation identity: ``auto_advance`` for ordinary
  rounds, ``disclose_round`` (decrypt in memory, verify, journal) for sealed rounds.
* :func:`attention` lists what needs a human: failed reveals, overdue or stalled tasks, rounds
  that wait too long. It is a report; it never changes state.

Everything here goes through ``Layer9.submit``; the engine re-checks every condition. Exceptions
(premature disclosure, closing with missing revisions, aborting) are never automated. Nothing in
this module prints, logs or writes a decrypted review: reports carry handles, counts and failure
reasons only.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import rules, sealing, tasks
from .engine import Layer9, OpError

ROUND_ATTENTION_HOURS = 72      # a blind or anti-Delphi phase older than this is reported


def _commitments(conn: sqlite3.Connection, rnd: str) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM review_commitments WHERE round=? ORDER BY seq",
                        (rnd,)).fetchall()


def ready(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    out = []
    for r in conn.execute("SELECT * FROM rounds WHERE phase IN ('blind','anti_delphi') "
                          "ORDER BY created_seq"):
        cfg = json.loads(r["config_json"])
        planned = set(cfg["reviewers"])
        initial = {x[0] for x in conn.execute(
            "SELECT reviewer FROM reviews WHERE round=? AND stage='initial'", (r["handle"],))}
        if r["phase"] == "blind" and not cfg.get("sealed"):
            failed = {x[0] for x in conn.execute(
                "SELECT reviewer FROM review_failures WHERE round=?", (r["handle"],))}
            logic = int(rules.load_params(conn, r["ruleset"]).get("status_logic", 1))
            if planned <= initial or (logic >= 2 and planned <= initial | failed
                                      and len(initial) >= cfg["min_reviews"]):
                out.append({"round": r["handle"], "action": "auto_advance", "to": "anti_delphi"})
        elif r["phase"] == "blind":
            com = _commitments(conn, r["handle"])
            sealed_all = {c["reviewer"] for c in com if c["status"] == "sealed"} == planned
            if sealed_all or r["premature_reason"] is not None:
                out.append({"round": r["handle"], "action": "disclose_round",
                            "premature": not sealed_all})
        else:
            revised = {x[0] for x in conn.execute(
                "SELECT reviewer FROM reviews WHERE round=? AND stage='revision'",
                (r["handle"],))}
            if initial and initial <= revised:
                out.append({"round": r["handle"], "action": "auto_advance", "to": "closed"})
    return out


def reveal_round(conn: sqlite3.Connection, rnd: str, priv) -> tuple[list[dict], list[dict]]:
    """Decrypt and verify every unrevealed commitment of a sealed round, in memory.

    Returns ``(reveals, failures)``. A missing, damaged or mismatching ciphertext is always a
    failure, never a review. Failures that were already recorded are not reported again."""
    r = conn.execute("SELECT * FROM rounds WHERE handle=?", (rnd,)).fetchone()
    cfg = json.loads(r["config_json"])
    reveals, failures = [], []
    for c in _commitments(conn, rnd):
        if c["status"] == "revealed":
            continue
        ctx = sealing.context(cfg["claim_version"], rnd, c["reviewer"], r["packet_hash"])
        try:
            review, nonce = sealing.open_sealed(priv, ctx, c["ciphertext"], c["commitment"])
        except sealing.SealError as exc:
            if c["status"] == "sealed":
                failures.append({"reviewer": c["reviewer"], "reason": str(exc)})
            continue
        reveals.append({"reviewer": c["reviewer"], "review": review, "nonce": nonce})
    return reveals, failures


def _disclose(db: Layer9, actor: str, rnd: str, priv) -> dict[str, Any]:
    conn = db.conn
    r = conn.execute("SELECT * FROM rounds WHERE handle=?", (rnd,)).fetchone()
    planned = json.loads(r["config_json"])["reviewers"]
    reveals, failures = reveal_round(conn, rnd, priv)
    authorised = r["premature_reason"] is not None
    for _ in range(len(planned) + 1):
        complete = not failures and {x["reviewer"] for x in reveals} == set(planned)
        payload: dict[str, Any] = {"round": rnd, "failures": failures}
        if complete or authorised:
            payload["reveals"] = reveals
        elif not failures:
            return {"round": rnd, "action": "disclose_round", "result": "waiting",
                    "detail": "not every planned reviewer has a verifiable commitment"}
        try:
            res = db.submit("disclose_round", payload, actor=actor)
        except OpError as exc:
            bad = next((x for x in reveals
                        if f"sealed review of {x['reviewer']} " in exc.message), None)
            if exc.code == "review_invalid" and bad is not None:
                reveals.remove(bad)
                failures.append({"reviewer": bad["reviewer"],
                                 "reason": "the decrypted review is not a valid review ("
                                           + exc.message.rsplit("[", 1)[-1].split("]")[0] + ")"})
                continue
            return {"round": rnd, "action": "disclose_round", "result": f"refused: {exc.code}"}
        disclosed = "reveals" in payload and bool(reveals)
        return {"round": rnd, "action": "disclose_round",
                "result": "disclosed" if disclosed else "failures recorded",
                "verified": len(reveals) if disclosed else 0,
                "failures": [{"reviewer": f["reviewer"], "reason": f["reason"]}
                             for f in failures],
                "handles": res.handles}
    return {"round": rnd, "action": "disclose_round", "result": "refused: no progress"}


def step(db: Layer9, actor: str, priv=None) -> list[dict[str, Any]]:
    """Carry out every ready regular transition once. Returns a plaintext-free report."""
    report = []
    for item in ready(db.conn):
        if item["action"] == "auto_advance":
            try:
                res = db.submit("auto_advance", {"round": item["round"], "to": item["to"]},
                                actor=actor)
                report.append({**item, "result": "done", "handles": res.handles})
            except OpError as exc:
                report.append({**item, "result": f"refused: {exc.code}"})
        elif priv is None:
            report.append({**item, "result": "skipped: no reveal key in this environment"})
        else:
            report.append(_disclose(db, actor, item["round"], priv))
    return report


def attention(conn: sqlite3.Connection, now: str | None = None) -> list[dict[str, Any]]:
    """What a human should look at. ``now`` defaults to journal time; a watcher may pass the
    wall clock — this is a report only and never changes a task's or round's state."""
    now = now or tasks.journal_now(conn)
    out: list[dict[str, Any]] = []
    for p in conn.execute(
            "SELECT p.* FROM round_problems p JOIN rounds r ON r.handle=p.round "
            "WHERE r.phase='blind' ORDER BY p.seq"):
        out.append({"kind": p["kind"], "ref": p["round"], "detail": p["text"],
                    "action": "a human decides: advance_review premature (with reason) or "
                              "abort_review"})
    for r in conn.execute("SELECT * FROM rounds WHERE phase IN ('blind','anti_delphi') "
                          "ORDER BY created_seq"):
        if r["opened_ts"] and tasks.add_hours(r["opened_ts"], ROUND_ATTENTION_HOURS) < now:
            out.append({"kind": "round_overdue", "ref": r["handle"],
                        "detail": f"{r['phase']} since {r['opened_ts']} (more than "
                                  f"{ROUND_ATTENTION_HOURS} h)",
                        "action": "check the outstanding tasks; abort or authorise a premature "
                                  "disclosure if the dropout rule allows it"})
    out += [{"kind": "task_" + k, "ref": t["task_id"], "detail": d, "action": a}
            for t, k, d, a in overdue(conn, now)]
    return out


def overdue(conn: sqlite3.Connection, now: str | None = None) -> list[tuple]:
    """Tasks past their deadline, stalled after the maximum number of attempts, or whose lease
    ran out. Embargoed tasks are not listed (they do not exist for the reader)."""
    now = now or tasks.journal_now(conn)
    out = []
    for t in tasks.list_tasks(conn):
        if t["task_id"] is None:
            continue
        row = tasks.find(conn, t["task_id"])
        st = tasks.task_state(conn, row, now)
        if st["status"] == "stalled":
            out.append((t, "stalled", f"{st['attempts']} attempts without a result",
                        "reassign or cancel (human)"))
        elif st["overdue"]:
            out.append((t, "overdue", f"deadline {t['deadline']} passed", "follow up"))
        elif st["status"] == "expired":
            out.append((t, "lease_expired", "the lease ran out without a result",
                        "open again for any eligible agent"))
    return out
