"""F-14 (cross-review of 8656798): a done task must never hide a need that still holds. And the
routes without a recorded method (expert review, anti-Delphi, source check) get their own tasks
(generation 8). Synthetic data only; every case is checked again after a SQLite rebuild."""

from __future__ import annotations

import pytest

from layer9db import OpError, tasks

from .test_verification import _check, _method
from .test_work_queue import _classify, _extracted_claim, _queue, _source, _take, _tool


@pytest.fixture
def tools(w):
    return _tool(w, "runner-a"), _tool(w, "runner-b"), _tool(w, "runner-c")


def _open_q(w, q):
    return [t for t in tasks.list_tasks(w.db.conn) if t["task_type"] == "OPEN_QUESTION"
            and t["status"] == "open" and t["research_question"].startswith(f"Work on {q}:")]


def _both(w, check):
    check()
    w.db.rebuild()
    check()


# ── F-14: open questions stay visible until they are answered ──────────────────────────────────

def test_f14_proposed_blocks_link_does_not_remove_the_question(w):
    q1 = w.op("create", {"type": "question", "text": "which filling realises the cone?"}).handle
    q2 = w.op("create", {"type": "question", "text": "is the anomaly cancelled?"}).handle
    (t1,) = _open_q(w, q1)
    _take(w, w.gemini, t1["task_key"], "link", {"src": q1, "rel": "BLOCKS", "dst": q2})
    assert w.db.conn.execute("SELECT state FROM links WHERE rel='BLOCKS'").fetchone()[0] \
        == "proposed"

    def check():
        (again,) = _open_q(w, q1)
        pack = tasks.task_pack(w.db.conn, again["task_key"])["input"]
        assert pack["prior_results"] and again["task_key"] != t1["task_key"]
    _both(w, check)


def test_f14_a_proposed_answer_keeps_the_question_open_until_accepted(w):
    q1 = w.op("create", {"type": "question", "text": "which filling realises the cone?"}).handle
    ans = w.claim("the cone is realised by the A1 filling plus four pieces").handle
    (t1,) = _open_q(w, q1)
    _take(w, w.gemini, t1["task_key"], "link", {"src": ans, "rel": "ANSWERS", "dst": q1})
    proposed = w.db.conn.execute("SELECT handle, state FROM links WHERE dst=? AND "
                                 "rel='ANSWERS'", (q1,)).fetchone()
    assert proposed["state"] != "active"

    def check():
        (again,) = _open_q(w, q1)
        pack = tasks.task_pack(w.db.conn, again["task_key"])["input"]
        assert pack["pending_answers"] == [proposed["handle"]]
        assert "not yet accepted" in again["reason"]
    _both(w, check)
    # an accepted answer closes it (the old rule, unchanged)
    w.op("accept", {"target": proposed["handle"]})
    assert w.db.conn.execute("SELECT 1 FROM links WHERE dst=? AND rel='ANSWERS' AND "
                             "state='active'", (q1,)).fetchone()
    _both(w, lambda: _open_q(w, q1) == [] or pytest.fail("answered question remains"))


def test_a_done_task_never_hides_a_persisting_need_of_any_type(w):
    """The same principle for every research task: an annotation does not give a claim a scope;
    the need reappears with the earlier result as prior work."""
    bare = w.claim("a statement without any assumption", via=[w.gpt]).handle
    (sc,) = _queue(w, bare, "SCOPE_CLARIFICATION")
    _take(w, w.gemini, sc["task_key"], "annotate",
          {"target": bare, "text": "proposed scope: the flat Klein bottle only"})

    def check():
        (again,) = _queue(w, bare, "SCOPE_CLARIFICATION")
        assert tasks.task_pack(w.db.conn, again["task_key"])["input"]["prior_results"]
    _both(w, check)


def test_stale_check_closes_by_state_once_rerun_with_the_current_method(w, tools):
    a, b, c3 = tools
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("numerical_reproduction", "instance")])
    m = _method(w, "numerical", actor=a)
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    _check(w, a, c, m, scope="instance")
    newer = _method(w, "numerical", artifact="num2.py", actor=a)
    w.op("link", {"src": newer, "rel": "SUPERSEDES", "dst": m})
    assert _queue(w, c, "STALE_CHECK")
    _check(w, b, c, newer, scope="instance", inp="in-2")
    _both(w, lambda: _queue(w, c, "STALE_CHECK") == [] or pytest.fail("stale remains"))


# ── routes without a recorded method ─────────────────────────────────────────────────────────

def test_judgement_only_route_offers_a_review_round(w):
    # an imported (proposed) claim must be accepted before any round: the offer says so
    imported = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, imported, [("expert_review", "judgement")])
    (rr0,) = _queue(w, imported, "REVIEW_ROUND")
    assert "accept it first" in tasks.task_pack(w.db.conn, rr0["task_key"])["input"]["next_step"]
    c = w.claim("a statement only an expert can judge",
                assumptions=[w.assumption("synthetic premise")]).handle
    _classify(w, w.gemini, c, [("expert_review", "judgement")])

    def check():
        (rr,) = _queue(w, c, "REVIEW_ROUND")
        pack = tasks.task_pack(w.db.conn, rr["task_key"])
        assert pack["input"]["supplementary"] is False and pack["result_ops"] == []
        assert "no model is called" in pack["input"]["next_step"]
        assert rr["priority"] == 1
    _both(w, check)
    # it is an offer to the administrator: no participant can take it as a task
    (rr,) = _queue(w, c, "REVIEW_ROUND")
    with pytest.raises(OpError, match="administrative"):
        w.db.submit("task_claim", {"task": rr["task_key"]}, actor=w.human, via=[w.claude])
    # a human opens a round: the offer closes by state
    w.open(c, [w.claude, w.gemini])
    _both(w, lambda: _queue(w, c, "REVIEW_ROUND") == [] or pytest.fail("offer remains"))


def test_supplementary_review_is_offered_with_lower_priority_and_anti_delphi_too(w):
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("symbolic_derivation", "general"),
                               ("anti_delphi", "judgement")])
    (rr,) = _queue(w, c, "REVIEW_ROUND")
    pack = tasks.task_pack(w.db.conn, rr["task_key"])["input"]
    assert pack["supplementary"] is True and pack["routes"] == ["anti_delphi"]
    assert pack["deterministic_routes"] == ["symbolic_derivation"]
    assert rr["priority"] == 0
    # the deterministic route keeps its own, higher-priority work
    assert _queue(w, c, "METHOD_DEVELOPMENT")[0]["priority"] > rr["priority"]


def test_source_check_route_yields_a_task_that_closes_on_independent_evidence(w):
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("source_check", "provenance")])
    (sc,) = _queue(w, c, "SOURCE_CHECK")
    other = w.claim("an unrelated statement").handle
    t = w.db.submit("task_claim", {"task": sc["task_key"]}, actor=w.human, via=[w.claude]).handle
    row = tasks.find(w.db.conn, t)
    with pytest.raises(OpError, match="bad_result"):
        w.db.submit("task_submit", {"task": t, "input_hash": row["input_hash"], "request_id": "x",
                                    "result": {"op": "link", "payload": {
                                        "src": c, "rel": "DEPENDS_ON", "dst": other}}},
                    actor=w.human, via=[w.claude])
    lit = w.op("create", {"type": "source", "kind": "paper", "title": "the cited table",
                          "url": "https://example.org/table.pdf"}).handle
    w.db.submit("task_submit", {"task": t, "input_hash": row["input_hash"], "request_id": "ok",
                                "result": {"op": "support", "payload": {
                                    "target": c, "evidence": lit,
                                    "note": "table 2 lists the same three numbers"}}},
                actor=w.human, via=[w.claude])
    _both(w, lambda: _queue(w, c, "SOURCE_CHECK") == [] or pytest.fail("source check remains"))
