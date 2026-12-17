"""F-11 / F-12 (cross-review of 2a1af16): a task result must match what the task asks for —
the claim, and also the method and its version, the check, the question, the link. Checked
before the result is journaled; a refusal changes neither journal nor task state; the
behaviour survives a SQLite rebuild. Generation 7; older journals replay unchanged."""

from __future__ import annotations

import pytest

from layer9db import OpError, query, tasks

from .test_verification import _check, _method, _ref
from .test_work_queue import _classify, _extracted_claim, _queue, _source, _take, _tool


@pytest.fixture
def tools(w):
    return _tool(w, "runner-a"), _tool(w, "runner-b"), _tool(w, "runner-c")


def _journal_len(w) -> int:
    return w.db.conn.execute("SELECT value FROM meta WHERE key='seq'").fetchone()[0]


def _refused(w, who, task_key, op, payload, match):
    """Claim the task, submit a mismatching result; nothing but the claim may be journaled and
    the task stays open (claimed), also after a rebuild."""
    t = w.db.submit("task_claim", {"task": task_key}, actor=w.human, via=[who]).handle
    row = tasks.find(w.db.conn, t)
    seq = _journal_len(w)
    with pytest.raises(OpError, match=match):
        w.db.submit("task_submit", {"task": t, "input_hash": row["input_hash"],
                                    "request_id": f"bad-{t}",
                                    "result": {"op": op, "payload": payload}},
                    actor=w.human, via=[who])
    assert _journal_len(w) == seq
    assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t))["status"] == "claimed"
    w.db.rebuild()
    assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t))["status"] == "claimed"
    return t


def _two_method_claim(w, tools):
    a, b, _ = tools
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("symbolic_derivation", "general")])
    m1 = _method(w, "symbolic", artifact="cas1.py", actor=a)
    m2 = _method(w, "symbolic", artifact="cas2.py", actor=b)
    for m in (m1, m2):
        w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    return c, m1, m2


def _run(c, m, **extra):
    return {"target": c, "method": m, "result": "holds", "scope": "general",
            "description": "synthetic run of the routine", "formalization": "tr(R | V) = 28",
            "input": _ref("in-1"), "output": _ref("out-1"), **extra}


# ── F-11 ──────────────────────────────────────────────────────────────────────────────────────

def test_f11_run_check_with_another_method_is_refused(w, tools):
    c, m1, m2 = _two_method_claim(w, tools)
    run1 = next(t for t in _queue(w, c, "RUN_CHECK") if t["research_question"].startswith(
        f"Run {m1} "))
    t = _refused(w, tools[2], run1["task_key"], "record_check", _run(c, m2), "wrong_method")
    # the right method closes it, and it stays closed after a rebuild
    row = tasks.find(w.db.conn, t)
    w.db.submit("task_submit", {"task": t, "input_hash": row["input_hash"], "request_id": "ok",
                                "result": {"op": "record_check", "payload": _run(c, m1)}},
                actor=w.human, via=[tools[2]])
    w.db.rebuild()
    assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t))["status"] == "done"
    assert [x["research_question"] for x in _queue(w, c, "RUN_CHECK")] == [
        f"Run {m2} on {c} (symbolic_derivation)"]


def test_f11_a_newer_version_of_the_method_does_not_fulfil_the_task(w, tools):
    c, m1, _ = _two_method_claim(w, tools)
    run1 = next(t for t in _queue(w, c, "RUN_CHECK") if f"Run {m1} " in t["research_question"])
    newer = _method(w, "symbolic", artifact="cas1b.py", actor=tools[0])
    # the version link is made after the task was taken: the task asks for m1 exactly
    t = w.db.submit("task_claim", {"task": run1["task_key"]}, actor=w.human,
                    via=[tools[2]]).handle
    w.op("link", {"src": newer, "rel": "SUPERSEDES", "dst": m1})
    row = tasks.find(w.db.conn, t)
    with pytest.raises(OpError, match="wrong_method"):
        w.db.submit("task_submit", {"task": t, "input_hash": row["input_hash"],
                                    "request_id": "v2",
                                    "result": {"op": "record_check",
                                               "payload": _run(c, newer)}},
                    actor=w.human, via=[tools[2]])


def test_f11_reproduction_must_repeat_the_named_check(w, tools):
    a, b, c3 = tools
    c, m1, m2 = _two_method_claim(w, tools)
    k1 = _check(w, a, c, m1, formalization="tr(R | V) = 28").handle
    k2 = _check(w, a, c, m2, formalization="tr(R | V) = 28").handle
    rep1 = next(t for t in _queue(w, c, "CHECK_REPRODUCTION")
                if t["research_question"].startswith(f"Reproduce {k1} "))
    # another check of the same claim, or no reproduction at all, does not fulfil it
    _refused(w, b, rep1["task_key"], "record_check", _run(c, m2, reproduces=k2),
             "wrong_check")
    t = tasks.find(w.db.conn, rep1["task_key"])
    with pytest.raises(OpError, match="wrong_check"):
        w.db.submit("task_submit", {"task": t["handle"], "input_hash": t["input_hash"],
                                    "request_id": "plain",
                                    "result": {"op": "record_check", "payload": _run(c, m1)}},
                    actor=w.human, via=[b])
    w.db.submit("task_submit", {"task": t["handle"], "input_hash": t["input_hash"],
                                "request_id": "ok",
                                "result": {"op": "record_check",
                                           "payload": _run(c, m1, reproduces=k1)}},
                actor=w.human, via=[b])
    assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t["handle"]))["status"] == "done"


def test_method_examination_must_examine_the_named_method(w, tools):
    c, m1, m2 = _two_method_claim(w, tools)
    ex1 = next(t for t in tasks.list_tasks(w.db.conn) if t["task_type"] == "METHOD_EXAMINATION"
               and m1 in t["research_question"])
    _refused(w, tools[2], ex1["task_key"], "examine_method", {
        "method": m2, "verdict": "fit", "reason": "implements the stated check",
        "scope": "the stated representation"}, "wrong_method")


def test_extraction_and_development_and_formalization_results_must_match(w, tools):
    src = _source(w)
    c1 = _extracted_claim(w, 1, src)
    c2 = _extracted_claim(w, 2, src)
    other = next(lk for lk in w.db.conn.execute(
        "SELECT handle FROM links WHERE src=? AND rel='HAS_EVIDENCE'", (c2,)))[0]
    (ex,) = _queue(w, c1, "EXTRACTION_CHECK")
    # c2's link is refused already as wrong target; a link of c1 not in the pack likewise
    _refused(w, w.gemini, ex["task_key"], "check_extraction",
             {"link": other, "verdict": "faithful"}, "wrong_target")
    _classify(w, w.gemini, c1, [("finite_enumeration", "general")])
    (dev,) = _queue(w, c1, "METHOD_DEVELOPMENT")
    num = _method(w, "numerical", artifact="num.py", actor=tools[0])
    _refused(w, w.claude, dev["task_key"], "link", {"src": num, "rel": "TESTS", "dst": c1},
             "wrong_method")
    (form,) = _queue(w, c1, "FORMALIZATION")
    _refused(w, w.claude, form["task_key"], "classify_check", {
        "target": c1, "routes": [{"route": "finite_enumeration", "reach": "general",
                                  "reason": "a finite set", "domain": "the ten cases"}]},
             "missing_formalization")


# ── F-12 ──────────────────────────────────────────────────────────────────────────────────────

def _questions(w):
    q1 = w.op("create", {"type": "question", "text": "which filling realises the cone?"}).handle
    q2 = w.op("create", {"type": "question", "text": "is the anomaly cancelled?"}).handle
    return q1, q2


def _attempt(q, result="failure"):
    return {"target": q, "result": result, "description": "resolve only the A1 components",
            "failure_cause": "four further components stay untreated",
            "negative_scope": "the original quotient only"}


def _open_q(w, q):
    return [t for t in tasks.list_tasks(w.db.conn) if t["task_type"] == "OPEN_QUESTION"
            and t["status"] == "open" and t["research_question"].startswith(f"Work on {q}:")]


def test_f12_attempt_on_another_question_is_refused(w):
    q1, q2 = _questions(w)
    (t1,) = _open_q(w, q1)
    _refused(w, w.gemini, t1["task_key"], "record_attempt", _attempt(q2), "wrong_target")
    # a new node without any reference to the question does not fulfil it either
    row = tasks.find(w.db.conn, t1["task_key"])
    with pytest.raises(OpError, match="bad_result"):
        w.db.submit("task_submit", {"task": row["handle"], "input_hash": row["input_hash"],
                                    "request_id": "c",
                                    "result": {"op": "claim", "payload": {
                                        "statement": "an unrelated statement"}}},
                    actor=w.human, via=[w.gemini])


def test_f12_a_failed_attempt_neither_answers_the_question_nor_refutes(w):
    q1, _ = _questions(w)
    hyp = w.claim("the cone is realised by the A1 filling alone").handle
    status = query.get(w.db.conn, hyp)["epistemic_status"]
    (t1,) = _open_q(w, q1)
    _take(w, w.gemini, t1["task_key"], "record_attempt", _attempt(q1))
    w.db.rebuild()
    # the question is still open: a new task carries the failed attempt as prior work
    (again,) = _open_q(w, q1)
    assert again["task_key"] != t1["task_key"]
    assert tasks.task_pack(w.db.conn, again["task_key"])["input"]["failed_attempts"]
    assert not w.db.conn.execute(
        "SELECT 1 FROM links WHERE dst=? AND rel='ANSWERS'", (q1,)).fetchone()
    # a failed attempt on a hypothesis is a dead end, never a refutation
    w.op("record_attempt", _attempt(hyp))
    assert query.get(w.db.conn, hyp)["epistemic_status"] == status != "refuted"


# ── the other task types (systematic sweep) ───────────────────────────────────────────────────

def test_stale_and_independent_and_conflict_and_classification_results_must_match(w, tools):
    a, b, c3 = tools
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("numerical_reproduction", "instance")])
    m = _method(w, "numerical", actor=a)
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    k1 = _check(w, a, c, m, scope="instance").handle
    k2 = _check(w, b, c, m, scope="instance", result="witness_against", inp="in-2").handle
    # CHECK_CONFLICT: the witness to confirm is one of the two conflicting checks
    (conf,) = _queue(w, c, "CHECK_CONFLICT")
    assert set(tasks.task_pack(w.db.conn, conf["task_key"])["input"]["checks"]) == {k1, k2}
    # INDEPENDENT_DERIVATION: same lineage is refused, a link is no longer a result
    (ind,) = _queue(w, c, "INDEPENDENT_DERIVATION")
    _refused(w, c3, ind["task_key"], "record_check",
             {"target": c, "method": m, "result": "holds", "scope": "instance",
              "description": "same routine again", "input": _ref("in-9"),
              "output": _ref("out-9")}, "wrong_method")
    t = tasks.find(w.db.conn, ind["task_key"])
    with pytest.raises(OpError, match="bad_result"):
        w.db.submit("task_submit", {"task": t["handle"], "input_hash": t["input_hash"],
                                    "request_id": "lk", "result": {"op": "link", "payload": {
                                        "src": m, "rel": "TESTS", "dst": c}}},
                    actor=w.human, via=[c3])
    # STALE_CHECK: the re-run must use the current version
    newer = _method(w, "numerical", artifact="num2.py", actor=a)
    w.op("link", {"src": newer, "rel": "SUPERSEDES", "dst": m})
    stale = _queue(w, c, "STALE_CHECK")[0]
    _refused(w, c3, stale["task_key"], "record_check",
             {"target": c, "method": m, "result": "holds", "scope": "instance",
              "description": "old version", "input": _ref("in-1"), "output": _ref("out-1")},
             "wrong_method")
    # CHECK_CLASSIFICATION: a classification without any route does not fulfil it
    c2 = _extracted_claim(w, 2, _source(w))
    (cls,) = _queue(w, c2, "CHECK_CLASSIFICATION")
    _refused(w, w.claude, cls["task_key"], "classify_check",
             {"target": c2, "routes": [], "unclear": "the statement mixes two models"},
             "missing_routes")


def test_evidence_location_needs_the_evidence_link_of_the_claim(w):
    bare = w.claim("a statement without a located passage", via=[w.gpt]).handle
    other = w.claim("another statement", via=[w.gpt]).handle
    src = _source(w)
    ev = w.op("create", {"type": "evidence", "source": src,
                         "locator": "https://example.org/manuscript.pdf#page=3"}).handle
    (loc,) = _queue(w, bare, "EVIDENCE_LOCATION")
    _refused(w, w.gemini, loc["task_key"], "link",
             {"src": bare, "rel": "DEPENDS_ON", "dst": other}, "wrong_link")
    t = tasks.find(w.db.conn, loc["task_key"])
    w.db.submit("task_submit", {"task": t["handle"], "input_hash": t["input_hash"],
                                "request_id": "ok", "result": {"op": "link", "payload": {
                                    "src": bare, "rel": "HAS_EVIDENCE", "dst": ev}}},
                actor=w.human, via=[w.gemini])
    assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t["handle"]))["status"] == "done"


def test_matching_results_of_examination_and_question_close_their_tasks(w, tools):
    c, m1, _ = _two_method_claim(w, tools)
    ex1 = next(t for t in tasks.list_tasks(w.db.conn) if t["task_type"] == "METHOD_EXAMINATION"
               and m1 in t["research_question"])
    done = _take(w, tools[2], ex1["task_key"], "examine_method", {
        "method": m1, "verdict": "fit", "reason": "implements the stated check",
        "scope": "the stated representation"})
    q1, _ = _questions(w)
    (t1,) = _open_q(w, q1)
    ans = w.claim("the cone is realised by the A1 filling plus four pieces").handle
    closed = _take(w, w.gemini, t1["task_key"], "link", {"src": ans, "rel": "ANSWERS",
                                                         "dst": q1})
    w.db.rebuild()
    for t in (done, closed):
        assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t))["status"] == "done"
    assert query.method_status(w.db.conn, m1)["status"] == "examined"


# ── backward compatibility ────────────────────────────────────────────────────────────────────

def test_a_generation_6_journal_replays_its_old_closure_unchanged(w, tools, monkeypatch):
    """A mismatching result journaled by generation 6 stays as it was on replay: the new check
    applies to new records only (gen gating, CLAUDE.md)."""
    from layer9db import engine

    c, m1, m2 = _two_method_claim(w, tools)
    run1 = next(t for t in _queue(w, c, "RUN_CHECK") if f"Run {m1} " in t["research_question"])
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 6)
    t = _take(w, tools[2], run1["task_key"], "record_check", _run(c, m2))
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 7)
    w.db.rebuild()
    assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t))["status"] == "done"
