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

from . import access, conflicts, sealing
from .canonical import canonical_json, identity_text, sha256_hex

TASK_PREFIX = "W"

TASK_TYPES = (
    "NEW_QUESTION", "HYPOTHESIS", "LITERATURE_SEARCH", "CLAIM_EXTRACTION", "DERIVATION",
    "NUMERICAL_TEST", "REPRODUCTION", "BLIND_REVIEW", "ANTI_DELPHI", "COUNTEREXAMPLE_SEARCH",
    "CONFLICT_RESOLUTION", "REASSESSMENT",
    # ADR-0010: the work queue derived from the research inventory
    "CHECK_CLASSIFICATION", "ASSUMPTION_REVIEW", "SCOPE_CLARIFICATION", "EVIDENCE_LOCATION",
    "EXTRACTION_CHECK", "FORMALIZATION", "METHOD_DEVELOPMENT", "METHOD_EXAMINATION", "RUN_CHECK",
    "CHECK_REPRODUCTION", "INDEPENDENT_DERIVATION", "CHECK_CONFLICT", "STALE_CHECK",
    "OPEN_QUESTION",
    # generation 8: routes without a recorded method
    "REVIEW_ROUND", "SOURCE_CHECK",
    # ADR-0011 E3: confirming a check's formal statement (needed for FORMALLY_VERIFIED)
    "FORMALIZATION_CHECK",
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
    "CHECK_CLASSIFICATION": frozenset({"classify_check"}),
    "ASSUMPTION_REVIEW": frozenset({"annotate", "raise_objection", "classify_check"}),
    "SCOPE_CLARIFICATION": frozenset({"annotate", "raise_objection", "classify_check"}),
    "EVIDENCE_LOCATION": frozenset({"link"}),
    "EXTRACTION_CHECK": frozenset({"check_extraction"}),
    "FORMALIZATION": frozenset({"classify_check"}),
    "METHOD_DEVELOPMENT": frozenset({"link"}),
    "METHOD_EXAMINATION": frozenset({"examine_method"}),
    "RUN_CHECK": frozenset({"record_check"}),
    "CHECK_REPRODUCTION": frozenset({"record_check"}),
    "INDEPENDENT_DERIVATION": frozenset({"record_check", "link"}),
    "CHECK_CONFLICT": frozenset({"raise_objection", "check_witness", "annotate"}),
    "STALE_CHECK": frozenset({"record_check"}),
    "OPEN_QUESTION": frozenset({"claim", "link", "record_attempt", "create"}),
    # generation 8: a review round is opened by a human (open_review, governance); the task is
    # an offer to the administrator and carries no result operation of its own
    "REVIEW_ROUND": frozenset(),
    # a source check: independent evidential support, or an objection that the source does not
    # carry the claim
    "SOURCE_CHECK": frozenset({"support", "raise_objection"}),
    "FORMALIZATION_CHECK": frozenset({"check_formalization"}),
}

# Tasks that examine someone else's content: their author may not take them (no self-review,
# ADR-0003 §3.5).
CHECKING_TYPES = frozenset({
    "REPRODUCTION", "BLIND_REVIEW", "ANTI_DELPHI", "COUNTEREXAMPLE_SEARCH", "REASSESSMENT",
    "CONFLICT_RESOLUTION",
    # ADR-0010: examining a claim, its extraction or its checks is no work for its authors
    "CHECK_CLASSIFICATION", "EXTRACTION_CHECK", "RUN_CHECK", "CHECK_REPRODUCTION",
    "INDEPENDENT_DERIVATION", "CHECK_CONFLICT", "STALE_CHECK", "SOURCE_CHECK",
    "FORMALIZATION_CHECK",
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
             visibility: str = "public", ihash: str | None = None,
             reason: str | None = None) -> dict[str, Any]:
    ih = ihash or input_hash(pack)
    out = {
        "task_key": task_key(task_type, target, version, ih, eligible_agents),
        "task_type": task_type, "research_question": question,
        "target_claim": target, "target_version": version,
        "input_hash": ih, "input": pack,
        "eligible_agents": eligible_agents or [], "eligible_model_families": [],
        "excluded_reviewers": sorted(set(excluded or [])),
        "priority": priority, "deadline": None, "dependencies": [],
        "visibility": visibility, "origin": "derived", "created_by": None,
    }
    if reason is not None:
        # ADR-0010: why the task exists; part of the view, not of the key or the input
        out["reason"] = reason
    return out


def seal_context(cfg: dict[str, Any], rnd: sqlite3.Row, reviewer: str) -> dict[str, str]:
    """What a sealed review is bound to (ADR-0005 §3)."""
    return sealing.context(cfg["claim_version"], rnd["handle"], reviewer, rnd["packet_hash"])


# Generation 7 (F-12): result operations narrowed where the old set allowed a result that cannot
# be matched to the task: a new claim or node names no question, a link alone derives nothing.
RESULT_OPS_GEN7: dict[str, frozenset[str]] = {
    "OPEN_QUESTION": frozenset({"link", "record_attempt"}),
    "INDEPENDENT_DERIVATION": frozenset({"record_check"}),
}


def result_ops(ttype: str, pack: dict[str, Any], gen: int | None = None) -> list[str]:
    """The operations that may carry the result: in a sealed round only a commitment.
    ``gen`` is the engine generation of the submission (None: the current rules)."""
    if ttype == "BLIND_REVIEW":
        return ["commit_review"] if pack.get("sealed") else ["submit_review"]
    if (gen is None or gen >= 7) and ttype in RESULT_OPS_GEN7:
        return sorted(RESULT_OPS_GEN7[ttype])
    return sorted(RESULT_OPS[ttype])


def result_mismatch(conn: sqlite3.Connection, ttype: str, pack: dict[str, Any],
                    target: str | None, rop: str, p: dict[str, Any],
                    gen: int | None = None) -> tuple[str, str] | None:
    """F-11 / F-12 (generation 7): does a result fulfil exactly what the task asks for?

    The claim is checked by the caller (``wrong_target``); this checks everything else the task
    names — the method (an exact handle, so an exact version), the check to reproduce, the
    question, the link, the method kind, the formal statement. Returns ``(code, message)`` or
    None. One function for every path that accepts a task result (ADR-0005 §1 lesson).
    A key the task's input does not carry (a proposed task with its own input) is not checked."""
    from . import rules, vocab

    def node_kind(h: Any) -> str | None:
        row = conn.execute("SELECT type, json_extract(data_json, '$.check_kind') FROM nodes "
                           "WHERE handle=?", (h,)).fetchone() if isinstance(h, str) else None
        return row[1] if row is not None and row[0] == "method" else None

    want_m = pack.get("method")
    if rop == "record_check":
        got_m, rep = p.get("method"), p.get("reproduces")
        if ttype == "RUN_CHECK" and want_m:
            if got_m != want_m:
                return ("wrong_method", f"the task asks for a run of {want_m}, the result uses "
                        f"{got_m} (another method or another version of it)")
            if rep:
                return ("wrong_check", "a run is a first check, not a reproduction")
        elif ttype == "CHECK_REPRODUCTION" and pack.get("check"):
            if rep != pack["check"]:
                return ("wrong_check", f"the task asks to reproduce {pack['check']}, the result "
                        + (f"reproduces {rep}" if rep else "is no reproduction"))
            if want_m and got_m != want_m:
                return ("wrong_method", f"a reproduction of {pack['check']} uses {want_m}")
        elif ttype == "STALE_CHECK" and pack.get("current"):
            if got_m != pack["current"]:
                return ("wrong_method", f"the task asks for a re-run with {pack['current']}, "
                        f"the result uses {got_m}")
        elif ttype == "INDEPENDENT_DERIVATION" and pack.get("avoid_lineage") is not None:
            if rep:
                return ("wrong_check", "a reproduction is no independent derivation")
            root = rules.method_lineage(conn, got_m)[0] if isinstance(got_m, str) else None
            if root in pack["avoid_lineage"]:
                return ("wrong_method", f"{got_m} belongs to the lineage {root} the task asks "
                        "to avoid")
            # F-19: the same script under another method handle is no independent derivation
            # (from generation 11 also for a task whose pack predates the field: the artifacts
            # of the lineages to avoid are the artifacts of the holding checks)
            avoid = set(pack.get("avoid_artifacts") or [])
            if gen is None or gen >= PACK_GEN_ARTIFACTS:
                avoid |= {a for r in pack["avoid_lineage"] for a in rules._artifact_shas(conn, r)}
            same = (rules._artifact_shas(conn, got_m) if isinstance(got_m, str) else set()) & avoid
            if same:
                return ("wrong_method", f"{got_m} runs an artifact the existing checks already "
                        "ran; that shows reproducibility, not an independent derivation")
    elif rop == "examine_method" and ttype == "METHOD_EXAMINATION" and want_m:
        if p.get("method") != want_m:
            return ("wrong_method", f"the task asks to examine {want_m}, the result examines "
                    f"{p.get('method')}")
    elif rop == "check_extraction" and ttype == "EXTRACTION_CHECK" and pack.get("links"):
        wanted = {x["link"] for x in pack["links"]}
        if p.get("link") not in wanted:
            return ("wrong_link", f"the task asks to check {', '.join(sorted(wanted))}")
    elif rop == "check_formalization" and ttype == "FORMALIZATION_CHECK" and pack.get("check"):
        if p.get("check") != pack["check"]:
            return ("wrong_check", f"the task asks to confirm the formal statement of "
                    f"{pack['check']}, the result is about {p.get('check')}")
    elif rop == "check_witness" and ttype == "CHECK_CONFLICT" and pack.get("checks"):
        if p.get("check") not in pack["checks"]:
            return ("wrong_check", f"the conflict is between {', '.join(pack['checks'])}")
    elif rop == "classify_check" and ttype == "FORMALIZATION":
        if not (isinstance(p.get("formalization"), str) and p["formalization"].strip()):
            return ("missing_formalization", "a formalization task needs a formal statement")
    elif rop == "classify_check" and ttype == "CHECK_CLASSIFICATION":
        if not p.get("routes"):
            return ("missing_routes", "a classification task needs at least one route; report "
                    "an unclear checkability as an objection or annotation instead")
    elif rop == "link" and ttype == "METHOD_DEVELOPMENT":
        if p.get("rel") != "TESTS" or p.get("dst") != target:
            return ("wrong_link", f"the result must link a method with TESTS to {target}")
        kind = vocab.ROUTE_KIND.get(pack.get("route"))
        if node_kind(p.get("src")) is None or (kind and node_kind(p.get("src")) != kind):
            return ("wrong_method", f"the route {pack.get('route')} needs a {kind} method; "
                    f"{p.get('src')} is not one")
    elif rop == "link" and ttype == "EVIDENCE_LOCATION" and (
            p.get("rel") != "HAS_EVIDENCE" or p.get("src") != target):
        return ("wrong_link", f"the result must link {target} with HAS_EVIDENCE")
    if ttype == "OPEN_QUESTION" and pack.get("question"):
        q = pack["question"]
        if rop == "record_attempt" and p.get("target") != q:
            return ("wrong_target", f"the attempt is about {p.get('target')}, the task about {q}")
        if rop == "link" and q not in (p.get("src"), p.get("dst")):
            return ("wrong_target", f"the link does not touch {q}")
    return None


# F-20: a derived task is materialised by its key, and the key hashes the task pack. A pack that
# changes with the code must therefore be built as the generation of the materialising record
# built it, or an older journal no longer finds the task it took (``unknown_handle``).
PACK_GEN_ARTIFACTS = 11     # F-19: INDEPENDENT_DERIVATION names the artifacts to avoid


def key_generations(gen: int) -> list[int]:
    """The pack generations a task key in a record of generation ``gen`` may have been built
    with, in the order to try. Generation-10 records were written both before and after F-19
    (commit 3731d33 added the artifacts without a new generation), so both forms are tried."""
    if gen == PACK_GEN_ARTIFACTS - 1:
        return [gen, PACK_GEN_ARTIFACTS]
    return [gen]


def derived_tasks(conn: sqlite3.Connection, gen: int | None = None) -> list[dict[str, Any]]:
    """Tasks implied by the current state, in deterministic order. ``gen`` builds the packs as
    that engine generation did (None: the current form)."""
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
    out += research_tasks(conn, frozen, gen)
    return out


# ── ADR-0010: tasks derived from the research inventory ─────────────────────────────────────

_LIVE = ("active", "proposed")
_DEAD = ("deprecated", "superseded")


def _node_live(conn: sqlite3.Connection, handle: str | None) -> bool:
    """F-15: a node counts only while it is neither deprecated nor superseded; an evidence node
    also only while its source is (a withdrawn or amended source no longer carries it)."""
    row = conn.execute("SELECT type, state, data_json FROM nodes WHERE handle=?",
                       (handle,)).fetchone() if handle else None
    if row is None or row["state"] in _DEAD:
        return False
    if row["type"] == "evidence":
        return _node_live(conn, json.loads(row["data_json"] or "{}").get("source"))
    return True


def _link_live(conn: sqlite3.Connection, link: sqlite3.Row | dict[str, Any] | None) -> bool:
    """F-15: the journal keeps the past, the queue reads the present — a link counts only while
    it is not retired (rejected or unlinked) and both its ends are live."""
    return (link is not None and link["state"] != "retired"
            and _node_live(conn, link["src"]) and _node_live(conn, link["dst"]))


def _excl(conn: sqlite3.Connection, claim: str) -> list[str]:
    """The claim's authors with every identity of their principal (ADR-0011 E1)."""
    return sorted({m for a in conflicts.claim_authors(conn, claim)
                   for m in conflicts.principal_members(conn, a)})


def research_tasks(conn: sqlite3.Connection, frozen: dict[str, int] | None = None,
                   gen: int | None = None) -> list[dict[str, Any]]:
    """The work queue implied by the inventory (ADR-0010 E3). Pure function of the tables, in
    deterministic order (claims by creation, then a fixed order of situations). Later stages
    appear only once the earlier one is done: no distribution by a person is needed."""
    from . import query, rules, vocab

    frozen = access.frozen_basis(conn) if frozen is None else frozen
    blind = access.blind_claims(conn)
    out: list[dict[str, Any]] = []
    for c in conn.execute(
        "SELECT handle, claim_id, scope_json FROM nodes WHERE type='claim' AND state IN "
        f"({','.join('?' * len(_LIVE))}) ORDER BY created_seq", _LIVE
    ):
        h = c["handle"]
        if h in frozen or h in blind:
            continue    # a blind claim's information state is frozen (ADR-0003 §2)
        version = c["claim_id"]
        pack = claim_pack(conn, h)
        excl = _excl(conn, h)
        cls = query.checkability(conn, h)
        links = [dict(lk) for lk in access.visible_links(conn, conn.execute(
            "SELECT * FROM links WHERE src=? AND state!='retired' ORDER BY created_seq", (h,)))]

        def add(ttype: str, question: str, extra: dict[str, Any] | None = None, *,
                why: str, priority: int = 1, excluded: list[str] | None = None,
                _h: str = h, _v: str = version, _p: dict[str, Any] = pack) -> None:
            out.append(_derived(ttype, _h, _v, question, {**_p, **(extra or {})},
                                excluded=excluded, priority=priority, reason=why))

        # ── foundations: assumptions, scope, evidence, extraction
        if not pack["assumptions"]:
            add("ASSUMPTION_REVIEW", f"State the assumptions of {h}",
                why="no active assumption", priority=2)
        elif cls["assumptions_incomplete"]:
            add("ASSUMPTION_REVIEW", f"Complete the assumptions of {h}",
                {"reported_by": cls["assumptions_incomplete"]},
                why="assumptions reported incomplete by " + ", ".join(
                    cls["assumptions_incomplete"]), priority=2)
        # changed premises: a withdrawn or replaced assumption (also via proposed links, which
        # the status rule does not follow) asks for a re-check of the claim
        changed = [f"{r['dst']} {r['state']}" for r in conn.execute(
            "SELECT l.dst, n.state FROM links l JOIN nodes n ON n.handle=l.dst WHERE l.src=? "
            "AND l.rel='DEPENDS_ON' AND l.state!='retired' AND n.state IN "
            "('deprecated', 'superseded') ORDER BY l.created_seq", (h,))]
        if changed and conn.execute("SELECT epistemic_status FROM nodes WHERE handle=?", (h,)
                                    ).fetchone()[0] != "needs_rereview":
            add("REASSESSMENT", f"Re-check {h}: an assumption changed", {"changed": changed},
                why="assumption changed: " + ", ".join(changed), priority=2, excluded=excl)
        scope_obj = [o["handle"] for o in rules._objections(conn, h)
                     if o["kind"] == "scope" and o["state"] in ("open", "sustained")
                     and not o["against"]]
        if not c["scope_json"] or cls["scope_unclear"] or scope_obj:
            why = ("no scope" if not c["scope_json"] else
                   "scope reported unclear by " + ", ".join(cls["scope_unclear"] + scope_obj))
            add("SCOPE_CLARIFICATION", f"Clarify the scope of {h}",
                {"reported_by": cls["scope_unclear"] + scope_obj}, why=why, priority=2)
        ev = [lk for lk in links if lk["rel"] == "HAS_EVIDENCE" and _link_live(conn, lk)]
        if not ev:
            add("EVIDENCE_LOCATION", f"Locate the passage that states {h}",
                why="no HAS_EVIDENCE link")
        checked = {a["subject"] for a in conn.execute(
            "SELECT subject FROM assurance_events WHERE claim=? AND kind='extraction_check'",
            (h,))}
        unchecked = [lk for lk in ev if lk["handle"] not in checked
                     and json.loads(lk["data_json"] or "{}").get("extracted_by")]
        if unchecked:
            extractors = sorted({m for lk in unchecked for m in conflicts.principal_members(
                conn, json.loads(lk["data_json"])["extracted_by"])})
            add("EXTRACTION_CHECK", f"Check the extraction of {h} against its source",
                {"links": [{"link": lk["handle"], "evidence": lk["dst"]} for lk in unchecked]},
                why=f"{len(unchecked)} extraction(s) not checked by another identity",
                excluded=sorted(set(excl) | set(extractors)))

        # ── checkability
        if not cls["settled"]:
            add("CHECK_CLASSIFICATION", f"Classify how {h} can be checked",
                {"routes": list(vocab.ROUTES)},
                why=("checkability unclear: " + ", ".join(cls["unclear"])) if cls["unclear"]
                else "no classification by an identity other than the claim's authors",
                priority=3, excluded=excl)
            continue    # the next stages wait for a classification
        routes = {r["route"]: r for r in cls["routes"]}
        method_routes = [r for r in routes if r in vocab.METHOD_ROUTES]
        if (set(routes) & vocab.FORMAL_ROUTES) and cls["formalization"] is None and not \
                conn.execute("SELECT 1 FROM checks WHERE claim=? AND formalization_sha IS NOT "
                             "NULL", (h,)).fetchone():
            add("FORMALIZATION", f"Write a formal statement of {h}",
                {"routes": sorted(set(routes) & vocab.FORMAL_ROUTES)},
                why="a formal route is classified but no formal statement exists", priority=2)
        found = query.methods_testing(conn, h)
        checks = conn.execute("SELECT * FROM checks WHERE claim=? ORDER BY seq",
                              (h,)).fetchall()
        for rt in method_routes:
            kind = vocab.ROUTE_KIND[rt]
            usable = [m for m in found if m["kind"] == kind
                      and m["status"] not in ("withdrawn", "suspended", "disputed")]
            if not usable:
                cands = [m["method"] for m in query.methods_for(conn, kind)]
                add("METHOD_DEVELOPMENT", f"Find or develop a {kind} method for {h} ({rt})",
                    {"route": rt, "reach": routes[rt]["reach"], "candidates": cands},
                    why=f"route {rt} classified, no {kind} method linked with TESTS",
                    priority=2)
                continue
            for m in usable:
                if not [k for k in checks if k["method"] == m["method"] and not k["reproduces"]]:
                    add("RUN_CHECK", f"Run {m['method']} on {h} ({rt})",
                        {"route": rt, "method": m["method"]},
                        why=f"{m['method']} is linked, no check with it yet", excluded=excl)
        # ── routes without a recorded method (generation 8): offered, never run automatically
        judged = [r for r in routes if r in vocab.JUDGEMENT_ROUTES]
        if judged and not _round_for(conn, h, version):
            state = conn.execute("SELECT state FROM nodes WHERE handle=?", (h,)).fetchone()[0]
            deterministic = sorted(r for r in routes if r not in vocab.JUDGEMENT_ROUTES
                                   and r != "source_check")
            add("REVIEW_ROUND", f"Offer a review round for {h} ({', '.join(sorted(judged))})",
                {"routes": sorted(judged), "supplementary": bool(deterministic),
                 "deterministic_routes": deterministic,
                 "reasons": [x for r in sorted(judged) for x in routes[r]["reasons"]],
                 "claim_state": state,
                 "next_step": ("the claim is only proposed: a human must accept it first "
                               "(governance); then " if state != "active" else "")
                 + "a human opens a review round (open_review) with human experts or a model "
                   "jury; no model is called by this task — paid runs start only by hand behind "
                   "the cost gate"},
                why=("judgement route classified" + (", supplementary to a deterministic "
                     "route" if deterministic else ", no deterministic route known")),
                priority=0 if deterministic else 1, excluded=excl)
        if "source_check" in routes and not _source_checked(conn, h, excl):
            add("SOURCE_CHECK", f"Check {h} against the source it relies on",
                {"route": "source_check", "reasons": routes["source_check"]["reasons"]},
                why="source check classified, no independent evidential support or source "
                    "objection yet", excluded=excl)
        # ── checks: reproduction, independence, conflict, staleness
        states = {s["handle"]: s for s in rules.check_states(conn, h)}
        primary = [k for k in checks if not k["reproduces"]]
        for k in primary:
            st = states.get(k["handle"])
            if st and st["level"] == "documented" and not st["contested_reproductions"]:
                add("CHECK_REPRODUCTION", f"Reproduce {k['handle']} of {h}",
                    {"check": k["handle"], "method": k["method"], "input":
                     json.loads(k["data_json"]).get("input")},
                    why=f"{k['handle']} is documented but not reproduced by another identity",
                    excluded=sorted(set(excl) | {k["author"]}))
            lineage = rules.method_lineage(conn, k["method"])
            rerun = any(x["method"] == lineage[-1] and x["seq"] > k["seq"] for x in primary)
            if not rerun and (lineage[-1] != k["method"] or conn.execute(
                    "SELECT state FROM nodes WHERE handle=?", (k["method"],)
            ).fetchone()["state"] == "deprecated"):
                newest = lineage[-1]
                add("STALE_CHECK", f"Re-run {k['handle']} of {h} with the current method",
                    {"check": k["handle"], "method": k["method"], "current": newest},
                    why=(f"{k['method']} was superseded by {newest}" if newest != k["method"]
                         else f"{k['method']} was withdrawn"), excluded=excl)
        holding = [k for k in primary if k["result"] == "holds"
                   and not states.get(k["handle"], {}).get("suspended")]
        lines = {rules.method_lineage(conn, k["method"])[0] for k in holding}
        authors = {k["author"] for k in holding}
        principals = {conflicts.principal(conn, a) for a in authors}
        # ADR-0011 E2: two derivation paths count only from different lineages and principals,
        # each by a principal not involved before (derived from the journal); a machine-checked
        # formal proof is the exception that needs no second path
        free = [k for k in holding if not rules.check_independence(conn, h, k)]
        pair = any(
            rules.shared_derivation(conn, a["method"], b["method"]) is None
            and not conflicts.same_principal(conn, a["author"], b["author"])
            for i, a in enumerate(free) for b in free[i + 1:])
        proof = any(k["kind"] == "formal_proof" for k in holding)
        if holding and not pair and not proof:
            # two implementations of one method, or two methods by one identity, are not
            # independent derivations (ADR-0010 §4)
            involved = {m for k in holding if rules.check_independence(conn, h, k)
                        for m in conflicts.principal_members(conn, k["author"])}
            avoid: dict[str, Any] = {"avoid_lineage": sorted(lines)}
            if gen is None or gen >= PACK_GEN_ARTIFACTS:
                avoid["avoid_artifacts"] = sorted(
                    {a for k in holding for a in rules._artifact_shas(conn, k["method"])})
            add("INDEPENDENT_DERIVATION",
                f"Check {h} independently of {', '.join(sorted(lines))}", avoid,
                why=("all holding checks come from one method lineage" if len(lines) == 1
                     else "all holding checks come from one identity" if len(principals) == 1
                     else "no two independent derivation paths: holding checks by principals "
                          "involved before them or asserting the claim (ADR-0011)"),
                excluded=sorted(set(excl) | involved
                                | ({m for a in authors
                                    for m in conflicts.principal_members(conn, a)}
                                   if len(principals) == 1 else set())))
        # ADR-0011 E3: a formal statement nobody independent has confirmed faithful yet
        for k in primary:
            st = states.get(k["handle"])
            if (st is None or st["suspended"] or not k["formalization_sha"]
                    or k["result"] not in ("holds", "witness_against")):
                continue
            text_author = conn.execute(
                "SELECT author FROM checks WHERE claim=? AND formalization_sha=? ORDER BY seq "
                "LIMIT 1", (h, k["formalization_sha"])).fetchone()[0]
            barred = {conflicts.principal(conn, x)
                      for x in {k["author"], text_author, *conflicts.claim_authors(conn, h)}}
            if any(conflicts.principal(conn, a) not in barred
                   for a in st["formalization_confirmed_by"]):
                continue
            add("FORMALIZATION_CHECK",
                f"Confirm whether the formal statement of {k['handle']} renders {h} faithfully",
                {"check": k["handle"], "formalization_sha": k["formalization_sha"],
                 "formalization": json.loads(k["data_json"]).get("formalization")},
                why=f"{k['handle']} has a formal statement no independent principal has "
                    "confirmed (needed before it can verify)",
                excluded=sorted(set(excl) | {m for x in barred
                                             for m in conflicts.principal_members(conn, x)}))
        if holding and [k for k in primary if k["result"] == "witness_against"]:
            add("CHECK_CONFLICT", f"Resolve contradicting check results on {h}",
                {"checks": [k["handle"] for k in primary
                            if k["result"] in ("holds", "witness_against")]},
                why="a check holds and another reports a counterexample", priority=3,
                excluded=excl)

    # ── methods: fitness as its own object of examination (ADR-0010 E2)
    from .conflicts import node_author

    for m in conn.execute(
        "SELECT DISTINCT n.handle FROM nodes n JOIN links l ON l.src=n.handle WHERE "
        "n.type='method' AND l.rel='TESTS' AND l.state!='retired' "
        "AND json_extract(n.data_json, '$.check_kind') IS NOT NULL ORDER BY n.created_seq"
    ):
        exam = rules.method_examination(conn, m["handle"])
        if exam["status"] == "unexamined":
            author = node_author(conn, m["handle"])
            out.append(_derived(
                "METHOD_EXAMINATION", None, None,
                f"Examine whether {m['handle']} is fit for the claims it is linked to",
                {"method": m["handle"]}, excluded=[author] if author else [], priority=2,
                reason="method linked to claims, fitness not examined by another identity"))

    # ── open research questions
    for q in conn.execute(
        "SELECT handle, text FROM nodes WHERE type='question' AND state IN "
        f"({','.join('?' * len(_LIVE))}) ORDER BY created_seq", _LIVE
    ):
        answers = conn.execute("SELECT * FROM links WHERE dst=? AND rel='ANSWERS' AND "
                               "state!='retired' ORDER BY created_seq", (q["handle"],)).fetchall()
        if any(a["state"] == "active" and _link_live(conn, a) for a in answers):
            continue
        attempts = [{"attempt": a["handle"], "text": a["text"]} for a in conn.execute(
            "SELECT handle, text FROM nodes WHERE type='attempt' AND "
            "json_extract(data_json, '$.target')=? ORDER BY created_seq", (q["handle"],))]
        pack = {"question": q["handle"], "text": q["text"], "failed_attempts": attempts}
        pending = [lk["handle"] for lk in access.visible_links(conn, [
            a for a in answers if a["state"] != "active" and _link_live(conn, a)])]
        if pending:
            pack["pending_answers"] = pending   # F-14: proposed, not yet accepted
        out.append(_derived(
            "OPEN_QUESTION", None, None, f"Work on {q['handle']}: {q['text']}", pack,
            priority=0, reason="open question without an accepted answer" + (
                f"; proposed answer {', '.join(pending)} not yet accepted" if pending else "")))
    return _persisting(conn, out)


# Needs that end with the work being done, not with a change of state: a reassessment after a
# changed premise is the re-check itself. Every other research need is derived from the state
# and must stay visible while it holds (F-14).
CLOSED_BY_COMPLETION = frozenset({"REASSESSMENT"})


def _persisting(conn: sqlite3.Connection, out: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """F-14: a done task never hides a need that still holds. When a derived need has the key of
    a task already done (its result changed nothing the derivation sees — a proposed link, an
    annotation), the need is derived again with the earlier results as prior work, under a new
    key. Cancelled tasks stay hidden: cancelling is a deliberate decision."""
    done: dict[str, list[dict[str, Any]]] = {}
    for r in conn.execute(
        "SELECT t.task_key, t.handle, e.result_ref FROM tasks t JOIN task_events e ON "
        "e.task=t.handle AND e.kind='submit' WHERE t.cancelled_seq IS NULL ORDER BY e.seq"
    ):
        done.setdefault(r["task_key"], []).append({"task": r["handle"],
                                                   "result": r["result_ref"]})
    res = []
    for d in out:
        prior: list[dict[str, Any]] = []
        while d["task_type"] not in CLOSED_BY_COMPLETION and d["task_key"] in done:
            prior = prior + done[d["task_key"]]
            refs = ", ".join(x["result"] or x["task"] for x in prior)
            d = _derived(d["task_type"], d["target_claim"], d["target_version"],
                         d["research_question"], {**d["input"], "prior_results": prior},
                         eligible_agents=d["eligible_agents"] or None,
                         excluded=d["excluded_reviewers"], priority=d["priority"],
                         visibility=d["visibility"],
                         reason=f"{d.get('reason') or 'still open'}; earlier results: {refs}")
        res.append(d)
    return res


def _round_for(conn: sqlite3.Connection, claim: str, version: str) -> bool:
    """A review round about this version of the claim exists (any phase but aborted)."""
    for r in conn.execute("SELECT packet_json FROM rounds WHERE claim=? AND phase!='aborted'",
                          (claim,)):
        if json.loads(r[0])["claim"].get("claim_id") == version:
            return True
    return False


def _source_checked(conn: sqlite3.Connection, claim: str, authors: list[str]) -> bool:
    """Someone other than the claim's authors gave evidential support, or objected that the
    evidence does not carry the claim."""
    for r in conn.execute("SELECT actor, via_json, link FROM support_events WHERE claim=? AND "
                          "evidential=1", (claim,)):
        via = json.loads(r["via_json"] or "[]")
        if (via[-1] if via else r["actor"]) in authors:
            continue
        # F-15: support counts only while its evidence link and the evidence behind it hold
        if _link_live(conn, conn.execute("SELECT * FROM links WHERE handle=?",
                                         (r["link"],)).fetchone()):
            return True
    from . import rules

    # only an objection still in force: not withdrawn, not dismissed, not answered
    return any(o["kind"] in ("evidence_gap", "extraction") and o["raised_by"] not in authors
               and not o["against"] and o["state"] in ("open", "sustained")
               for o in rules._objections(conn, claim))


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
