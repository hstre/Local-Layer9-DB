"""Journal-based task management (ADR-0004 §3).

Tasks are the *logistics* of research: who works on what, until when, with which input. They never
decide anything: a task's result is an ordinary operation (a review, a claim, an objection …) that
goes through the same rules as if it had been submitted directly.

Two sources:

* **Derived tasks** are not stored. They are computed from the state (:func:`derived_tasks`): a
  blind round lacking a planned review, a disclosed round lacking a revision, an empirical claim
  without literature, an open branch, a claim that needs re-review. Their id is ``task_key``, a
  hash of (type, target, target version, input). The first ``task_claim`` materialises one as
  ``W-n``.
* **Proposed tasks** (``task_create``): any identity may propose one (open research initiative,
  ADR-0003 §3).

The state of a task (:func:`task_state`) is a pure function of the journal. Time-dependent parts —
lease expiry, overdue — are evaluated against the timestamp of the latest journal record, never
against a reader's clock. A lease is valid while ``now < lease_until``; there is no "expire"
operation.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any

from . import access, sealing
from .canonical import canonical_json, identity_text, sha256_hex

TASK_PREFIX = "W"

TASK_TYPES = (
    "NEW_QUESTION", "HYPOTHESIS", "LITERATURE_SEARCH", "CLAIM_EXTRACTION", "DERIVATION",
    "NUMERICAL_TEST", "REPRODUCTION", "BLIND_REVIEW", "ANTI_DELPHI", "COUNTEREXAMPLE_SEARCH",
    "CONFLICT_RESOLUTION", "REASSESSMENT",
)

# Which journal operation may carry the result of a task of each type. A result is always an
# existing operation; the task layer invents no new way of writing knowledge.
RESULT_OPS: dict[str, frozenset[str]] = {
    "NEW_QUESTION": frozenset({"create"}),
    "HYPOTHESIS": frozenset({"claim"}),
    "LITERATURE_SEARCH": frozenset({"create", "support", "link"}),
    "CLAIM_EXTRACTION": frozenset({"claim"}),
    "DERIVATION": frozenset({"record_attempt"}),
    "NUMERICAL_TEST": frozenset({"record_attempt"}),
    "REPRODUCTION": frozenset({"submit_review"}),
    "BLIND_REVIEW": frozenset({"submit_review", "commit_review"}),
    "ANTI_DELPHI": frozenset({"submit_review", "respond_objection"}),
    "COUNTEREXAMPLE_SEARCH": frozenset({"raise_objection", "record_attempt", "challenge"}),
    "CONFLICT_RESOLUTION": frozenset({"annotate", "challenge", "claim", "raise_objection"}),
    "REASSESSMENT": frozenset({"annotate", "raise_objection", "challenge", "record_attempt"}),
}

# Tasks that examine someone else's content: their author may not take them (no self-review,
# ADR-0003 §3.5).
CHECKING_TYPES = frozenset({
    "REPRODUCTION", "BLIND_REVIEW", "ANTI_DELPHI", "COUNTEREXAMPLE_SEARCH", "REASSESSMENT",
    "CONFLICT_RESOLUTION",
})

VISIBILITIES = ("public", "blind", "embargoed")

# Defaults (ADR-0004 §11.9). Kept here, not in the rule set: they govern logistics, not status.
LEASE_HOURS = 24
MAX_LEASE_TOTAL_HOURS = 72
MAX_ATTEMPTS = 3


# ── time ────────────────────────────────────────────────────────────────────────────────────

def parse_ts(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ")


def format_ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def add_hours(ts: str, hours: float) -> str:
    return format_ts(parse_ts(ts) + timedelta(hours=hours))


def journal_now(conn: sqlite3.Connection) -> str:
    """The time of the latest journal record: the only clock task states are evaluated on."""
    row = conn.execute("SELECT value FROM meta WHERE key='ts'").fetchone()
    return row[0] if row else ""


# ── keys and packs ──────────────────────────────────────────────────────────────────────────

def task_key(task_type: str, target: str | None, target_version: str | None,
             input_hash: str, agents: list[str] | None = None) -> str:
    """Duplicate detection. A task reserved for particular agents (one blind review per planned
    reviewer) is a different task per agent, even on identical input."""
    body: dict[str, Any] = {"type": task_type, "target": target, "version": target_version,
                            "input": input_hash}
    if agents:
        body["agents"] = sorted(agents)
    return "task:" + sha256_hex(canonical_json(body))[:32]


def input_hash(pack: dict[str, Any]) -> str:
    return "sha256:" + sha256_hex(canonical_json(pack))


def claim_pack(conn: sqlite3.Connection, claim: str) -> dict[str, Any]:
    """The public input about a claim that a task hands to an agent: statement, version,
    premises. Built from visible content only (embargoed links never enter, ADR-0003 §2)."""
    c = conn.execute("SELECT * FROM nodes WHERE handle=?", (claim,)).fetchone()
    assumptions = [r["text"] for r in conn.execute(
        "SELECT n.text FROM links l JOIN nodes n ON n.handle=l.dst WHERE l.src=? "
        "AND l.rel='DEPENDS_ON' AND l.state!='retired' ORDER BY l.handle", (claim,))]
    return {
        "handle": c["handle"], "claim_id": c["claim_id"], "statement": c["text"],
        "category": c["category"], "modality": c["modality"],
        "scope": json.loads(c["scope_json"]) if c["scope_json"] else None,
        "assumptions": assumptions,
    }


def claim_author(conn: sqlite3.Connection, claim: str) -> str | None:
    """Who authored a claim: the last identity of the chain that first asserted it."""
    row = conn.execute(
        "SELECT actor, via_json FROM provenance WHERE handle=? AND role='claim' "
        "ORDER BY seq LIMIT 1", (claim,)).fetchone()
    if row is None:
        return None
    via = json.loads(row["via_json"] or "[]")
    return via[-1] if via else row["actor"]


def _identity_families(conn: sqlite3.Connection) -> dict[str, str]:
    out = {}
    for r in conn.execute("SELECT * FROM identities"):
        if r["kind"] == "llm":
            out[r["handle"]] = r["model_family"]
        elif r["kind"] == "human":
            out[r["handle"]] = "human"
        else:
            out[r["handle"]] = f"tool:{r['label'].lower()}"
    return out


# ── derived tasks ───────────────────────────────────────────────────────────────────────────

def _derived(task_type: str, target: str | None, version: str | None, question: str,
             pack: dict[str, Any], *, eligible_agents: list[str] | None = None,
             excluded: list[str] | None = None, priority: int = 0,
             visibility: str = "public", ihash: str | None = None) -> dict[str, Any]:
    ih = ihash or input_hash(pack)
    return {
        "task_key": task_key(task_type, target, version, ih, eligible_agents),
        "task_type": task_type, "research_question": question,
        "target_claim": target, "target_version": version,
        "input_hash": ih, "input": pack,
        "eligible_agents": eligible_agents or [], "eligible_model_families": [],
        "excluded_reviewers": sorted(set(excluded or [])),
        "priority": priority, "deadline": None, "dependencies": [],
        "visibility": visibility, "origin": "derived", "created_by": None,
    }


def seal_context(cfg: dict[str, Any], rnd: sqlite3.Row, reviewer: str) -> dict[str, str]:
    """What a sealed review is bound to (ADR-0005 §3)."""
    return sealing.context(cfg["claim_version"], rnd["handle"], reviewer, rnd["packet_hash"])


def result_ops(ttype: str, pack: dict[str, Any]) -> list[str]:
    """The operations that may carry the result: in a sealed round only a commitment."""
    if ttype == "BLIND_REVIEW":
        return ["commit_review"] if pack.get("sealed") else ["submit_review"]
    return sorted(RESULT_OPS[ttype])


def derived_tasks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Tasks implied by the current state, in deterministic order."""
    from .query import lit_status

    out: list[dict[str, Any]] = []
    for r in conn.execute("SELECT * FROM rounds WHERE phase IN ('blind','anti_delphi') "
                          "ORDER BY created_seq"):
        cfg = json.loads(r["config_json"])
        version = json.loads(r["packet_json"])["claim"].get("claim_id")
        initial = {x[0] for x in conn.execute(
            "SELECT reviewer FROM reviews WHERE round=? AND stage='initial'", (r["handle"],))}
        if r["phase"] == "blind":
            if cfg.get("sealed"):
                # a sealed review is done when committed (ADR-0005 §3)
                initial |= {x[0] for x in conn.execute(
                    "SELECT reviewer FROM review_commitments WHERE round=?", (r["handle"],))}
            for who in cfg["reviewers"]:
                if who not in initial:
                    pack = {"round": r["handle"], "packet_hash": r["packet_hash"]}
                    if cfg.get("sealed"):
                        pack["sealed"] = True
                        pack["seal_context"] = seal_context(cfg, r, who)
                    out.append(_derived(
                        "BLIND_REVIEW", r["claim"], version,
                        f"Blind review of {r['claim']} in {r['handle']}", pack,
                        eligible_agents=[who], priority=3, visibility="blind",
                        ihash=r["packet_hash"]))
        else:
            revised = {x[0] for x in conn.execute(
                "SELECT reviewer FROM reviews WHERE round=? AND stage='revision'",
                (r["handle"],))}
            for who in sorted(initial - revised):
                out.append(_derived(
                    "ANTI_DELPHI", r["claim"], version,
                    f"Anti-Delphi revision of {r['claim']} in {r['handle']}",
                    {"round": r["handle"], "packet_hash": r["packet_hash"]},
                    eligible_agents=[who], priority=3, ihash=r["packet_hash"]))
    frozen = access.frozen_basis(conn)
    for c in conn.execute(
        "SELECT handle, claim_id FROM nodes WHERE type='claim' AND state='active' AND "
        "(category='EMPIRICAL' OR modality IN ('evidence','established')) ORDER BY created_seq"
    ):
        if c["handle"] not in frozen and lit_status(conn, c["handle"]) == "none":
            out.append(_derived("LITERATURE_SEARCH", c["handle"], c["claim_id"],
                                f"Find citable literature for or against {c['handle']}",
                                claim_pack(conn, c["handle"]), priority=1))
    for c in conn.execute(
        "SELECT handle, claim_id FROM nodes WHERE type='claim' AND "
        "epistemic_status='needs_rereview' ORDER BY created_seq"
    ):
        out.append(_derived("REASSESSMENT", c["handle"], c["claim_id"],
                            f"Reassess {c['handle']}: its foundation changed",
                            claim_pack(conn, c["handle"]),
                            excluded=[a for a in [claim_author(conn, c["handle"])] if a],
                            priority=2))
    for b in conn.execute("SELECT * FROM branches WHERE status='OPEN' ORDER BY created_seq"):
        if access.touches_frozen(frozen, (b["claim_a"], b["claim_b"]), b["created_seq"]):
            continue
        out.append(_derived("CONFLICT_RESOLUTION", b["claim_a"], None,
                            f"Work on the open dissent {b['handle']} "
                            f"({b['claim_a']} vs {b['claim_b']})",
                            {"branch": b["handle"], "claim_a": b["claim_a"],
                             "claim_b": b["claim_b"], "reason": b["reason"]}, priority=1))
    return out


# ── state ───────────────────────────────────────────────────────────────────────────────────

def _events(conn: sqlite3.Connection, task: str) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM task_events WHERE task=? ORDER BY seq, id",
                        (task,)).fetchall()


def holder(conn: sqlite3.Connection, task: str, now: str) -> tuple[str | None, str | None]:
    """(agent, lease_until) of the currently valid lease, or (None, None)."""
    agent = until = None
    for e in _events(conn, task):
        if e["kind"] in ("claim", "renew"):
            agent, until = e["agent"], e["lease_until"]
        elif e["kind"] in ("release", "submit"):
            agent = until = None
    if agent is not None and now < until:
        return agent, until
    return None, None


def task_state(conn: sqlite3.Connection, task: sqlite3.Row, now: str | None = None,
               derived_keys: set[str] | None = None) -> dict[str, Any]:
    now = now or journal_now(conn)
    events = _events(conn, task["handle"])
    submits = [e for e in events if e["kind"] == "submit"]
    attempts = sum(1 for e in events if e["kind"] == "claim")
    agent, until = holder(conn, task["handle"], now)
    if task["cancelled_seq"] is not None:
        status = "cancelled"
    elif submits:
        status = "done"
    elif task["origin"] == "derived" and derived_keys is not None \
            and task["task_key"] not in derived_keys:
        status = "superseded"   # the condition that implied it no longer holds
    elif agent is not None:
        status = "claimed"
    elif attempts >= MAX_ATTEMPTS:
        status = "stalled"
    elif attempts:
        status = "expired" if events[-1]["kind"] in ("claim", "renew") else "open"
    else:
        status = "open"
    if status in ("open", "expired", "stalled") and task["target_claim"]:
        cur = conn.execute("SELECT claim_id, state FROM nodes WHERE handle=?",
                           (task["target_claim"],)).fetchone()
        if cur is not None and (cur["claim_id"] != task["target_version"]
                                or cur["state"] in ("superseded", "deprecated")):
            status = "superseded"   # a new version or withdrawal makes the input stale
    return {
        "status": status, "assigned_to": agent, "lease_until": until, "attempts": attempts,
        "overdue": bool(task["deadline"] and now > task["deadline"]
                        and status not in ("done", "cancelled", "superseded")),
        "result_reference": submits[-1]["result_ref"] if submits else None,
    }


def _row_view(conn: sqlite3.Connection, t: sqlite3.Row, now: str,
              derived_keys: set[str]) -> dict[str, Any]:
    return {
        "task_id": t["handle"], "task_key": t["task_key"], "task_type": t["task_type"],
        "research_question": t["research_question"], "target_claim": t["target_claim"],
        "target_version": t["target_version"], "input_hash": t["input_hash"],
        "created_by": t["created_by"], "created_at": t["created_ts"],
        "eligible_agents": json.loads(t["eligible_agents_json"]),
        "eligible_model_families": json.loads(t["eligible_families_json"]),
        "excluded_reviewers": json.loads(t["excluded_json"]),
        "priority": t["priority"], "deadline": t["deadline"],
        "dependencies": json.loads(t["dependencies_json"]), "visibility": t["visibility"],
        "origin": t["origin"], **task_state(conn, t, now, derived_keys),
    }


def embargoed(conn: sqlite3.Connection, t: sqlite3.Row, reader: str | None,
              frozen: dict[str, int] | None = None) -> bool:
    """A task proposed about a frozen basis after its freeze is embargoed (ADR-0003 §2): it does
    not exist for anyone but its author until the freeze ends. One rule for every read path —
    the list, the single task pack and the task operations (F-8)."""
    if t["origin"] != "proposed" or not t["target_claim"] or reader == t["created_by"]:
        return False
    frozen = access.frozen_basis(conn) if frozen is None else frozen
    return access.touches_frozen(frozen, (t["target_claim"],), t["created_seq"])


def list_tasks(conn: sqlite3.Connection, *, reader: str | None = None,
               status: str | None = None) -> list[dict[str, Any]]:
    """All tasks: materialised ones with their derived state, plus derived tasks not yet
    claimed (``task_id`` None, ``status`` open). Tasks proposed about a frozen basis after its
    freeze are embargoed like any other information (ADR-0003 §2), except for their author."""
    now = journal_now(conn)
    derived = derived_tasks(conn)
    keys = {d["task_key"] for d in derived}
    frozen = access.frozen_basis(conn)
    out = []
    seen = set()
    for t in conn.execute("SELECT * FROM tasks ORDER BY created_seq"):
        seen.add(t["task_key"])
        if embargoed(conn, t, reader, frozen):
            continue
        out.append(_row_view(conn, t, now, keys))
    for d in derived:
        if d["task_key"] in seen:
            continue
        out.append({"task_id": None, **{k: v for k, v in d.items() if k != "input"},
                    "created_at": None, "status": "open", "assigned_to": None,
                    "lease_until": None, "attempts": 0, "overdue": False,
                    "result_reference": None})
    if status is not None:
        out = [t for t in out if t["status"] == status]
    # stable order: priority, then materialised tasks by number, then derived tasks in the
    # order the rules produce them (never by hash)
    order = {id(t): i for i, t in enumerate(out)}
    return sorted(out, key=lambda t: (
        -t["priority"], t["task_id"] is None,
        int(t["task_id"].split("-")[1]) if t["task_id"] else 0, order[id(t)]))


def find(conn: sqlite3.Connection, ref: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM tasks WHERE handle=? OR task_key=?",
                        (ref, ref)).fetchone()


def task_pack(conn: sqlite3.Connection, ref: str, *, reader: str | None = None) -> dict[str, Any]:
    """What an agent receives: the frozen input plus the answer contract (ADR-0004 §4.1).

    An embargoed task is reported exactly like an unknown one (``KeyError``), so a direct lookup
    reveals neither its content nor its existence (F-8)."""
    t = find(conn, ref)
    if t is not None and embargoed(conn, t, reader):
        raise KeyError(ref)
    if t is not None:
        pack, ttype, key, handle = (json.loads(t["input_json"]), t["task_type"], t["task_key"],
                                    t["handle"])
        ih, question = t["input_hash"], t["research_question"]
    else:
        d = next((x for x in derived_tasks(conn) if x["task_key"] == ref), None)
        if d is None:
            raise KeyError(ref)
        pack, ttype, key, handle = d["input"], d["task_type"], d["task_key"], None
        ih, question = d["input_hash"], d["research_question"]
    return {
        "task_id": handle, "task_key": key, "task_type": ttype, "research_question": question,
        "input_hash": ih, "input": pack, "result_ops": result_ops(ttype, pack),
        "answer_format": {"op": "task_submit", "task": handle or key, "input_hash": ih,
                          "request_id": "<unique per attempt>",
                          "result": {"op": "<one of result_ops>", "payload": {}}},
    }


def normalise_question(text: str) -> str:
    return identity_text(text)
