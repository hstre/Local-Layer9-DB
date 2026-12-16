"""The journal is the source of truth: hash chain, tamper detection, deterministic rebuild."""

from __future__ import annotations

import json
import shutil

import pytest

from layer9db import JournalError, Layer9, OpError, query
from layer9db.engine import Layer9 as _L9

from .conftest import make_clock


def _snapshot(db: _L9) -> dict:
    handles = [r[0] for r in db.conn.execute("SELECT handle FROM nodes ORDER BY handle")]
    return {h: query.get(db.conn, h) for h in handles}


def _populate(w):
    a = w.assumption()
    c1 = w.claim("orientation is undefined", assumptions=[a]).handle
    c2 = w.claim("orientation is defined", assumptions=[a]).handle
    w.op("challenge", {"target": c1, "against": c2, "reason": "direct opposite"})
    p = w.claim("a proposal from claude", via=[w.claude]).handle
    w.op("accept", {"target": p})
    return c1, c2


def test_chain_verifies_and_counts(w):
    _populate(w)
    n, head = w.db.verify()
    assert n == len(list(w.db.journal.records()))
    assert head == w.db.journal.head()[1]


def test_tampering_is_detected(w):
    _populate(w)
    lines = w.db.journal.path.read_text().splitlines()
    rec = json.loads(lines[4])
    rec["payload"]["statement"] = "something else"
    lines[4] = json.dumps(rec)
    w.db.journal.path.write_text("\n".join(lines) + "\n")
    with pytest.raises(JournalError, match="record 5"):
        w.db.journal.verify()


def test_rebuild_reproduces_identical_state(w):
    _populate(w)
    before = _snapshot(w.db)
    w.db.rebuild()
    assert _snapshot(w.db) == before


def test_deleted_cache_is_rebuilt_on_open(w, tmp_path):
    _populate(w)
    before = _snapshot(w.db)
    w.db.close()
    shutil.rmtree(w.root / ".cache")
    db2 = Layer9(w.root, clock=make_clock())
    assert _snapshot(db2) == before
    db2.close()


def test_stale_cache_is_rebuilt_when_journal_moved_on(w, tmp_path):
    _populate(w)
    copy = tmp_path / "copy"
    shutil.copytree(w.root, copy)
    w.claim("written after the copy")
    w.db.close()
    shutil.copy(w.db.journal.path, copy / "journal" / "ops.jsonl")  # cache in copy is stale
    db2 = Layer9(copy)
    assert query.search(db2.conn, "written after the copy")
    db2.close()


def test_refused_operation_writes_nothing(w):
    n_before = len(list(w.db.journal.records()))
    with pytest.raises(OpError):
        w.claim("bad", category="NORMATIVE", predicate="CAUSES", subject="a", object="b")
    assert len(list(w.db.journal.records())) == n_before
    assert w.db.conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 0


def test_timestamps_must_be_monotonic(tmp_path):
    times = iter(["2026-01-02T00:00:00.000000Z", "2026-01-01T00:00:00.000000Z"])
    db = Layer9(tmp_path / "t", clock=lambda: next(times))
    db.submit("register_identity", {"kind": "human", "label": "h"}, actor=None)
    with pytest.raises(OpError, match="precedes"):
        db.submit("create", {"type": "assumption", "statement": "x"}, actor="I-1")
    db.close()


# ── 12: deterministic rebuild with the review procedure ────────────────────────────────────

def _governance_tables(db) -> dict:
    out = {}
    for t, key in (("nodes", "handle"), ("rounds", "handle"), ("reviews", "handle"),
                   ("objections", "handle"), ("objection_responses", "id"),
                   ("assurance_events", "id"), ("releases", "id"), ("review_basis", "review"),
                   ("status_history", "id"), ("rulesets", "version")):
        out[t] = [dict(r) for r in db.conn.execute(f"SELECT * FROM {t} ORDER BY {key}, rowid")]
    return out


def test_rebuild_reproduces_flags_and_status(w):
    from .conftest import run_round

    a = w.assumption("synthetic premise")
    c = w.claim("rebuild target", assumptions=[a]).handle
    d = w.claim("derived", assumptions=[a]).handle
    w.op("link", {"src": d, "rel": "DERIVED_FROM", "dst": c})
    s = w.op("create", {"type": "source", "title": "S", "kind": "paper",
                        "publication_status": "peer_reviewed"}).handle
    w.op("support", {"target": c, "evidence": s})
    run_round(w, c, {w.claude: {"basis": [s]}, w.gpt: {}, w.expert: {}})
    w.op("release", {"target": c, "level": "publication"})
    w.op("raise_objection", {"target": d, "kind": "logical_gap", "severity": "minor",
                             "text": "step unclear"}, via=[w.gemini])
    w.op("record_external_confirmation", {"target": c, "verdict": "confirm",
                                          "expert": "synthetic expert", "evidence": "letter"})
    w.op("deprecate", {"target": a, "reason": "synthetic: premise dropped"})
    before = _governance_tables(w.db)
    assert w.status(c) == "needs_rereview"
    assert w.status(d) == "needs_rereview"
    w.db.rebuild()
    assert _governance_tables(w.db) == before
    w.db.verify()
