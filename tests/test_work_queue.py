"""ADR-0010: the work queue derived from the research inventory — checkability classification,
method finding and fitness, derived tasks for every situation of the assignment (§4), and the
acceptance criteria of §11. Synthetic data only."""

from __future__ import annotations

import collections
import hashlib
import json

import pytest

from layer9db import OpError, query, tasks
from layer9db.research.check_plan import check_plan

from .test_verification import _check, _examined, _faithful, _method, _ref


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _tool(w, label):
    return w.op("register_identity", {"kind": "tool", "label": label}).handle


@pytest.fixture
def tools(w):
    return _tool(w, "runner-a"), _tool(w, "runner-b"), _tool(w, "runner-c")


def _source(w):
    return w.op("create", {"type": "source", "kind": "note", "title": "synthetic manuscript",
                           "url": "https://example.org/manuscript.pdf"}).handle


def _extracted_claim(w, i, src, *, evidence=True):
    """A model claim as the import made them: extracted by an LLM (gpt), with an assumption, a
    scope and a located passage."""
    a = w.op("create", {"type": "assumption", "statement": f"synthetic model {i}"},
             via=[w.gpt]).handle
    c = w.db.submit("claim", {"statement": f"synthetic statement number {i} holds",
                              "category": "MODEL", "modality": "hypothesis",
                              "assumptions": [a], "scope": f"synthetic model {i}"},
                    actor=w.human, via=[w.gpt]).handle
    if evidence:
        e = w.db.submit("create", {"type": "evidence", "source": src,
                                   "locator": f"https://example.org/manuscript.pdf#page={i}"},
                        actor=w.human, via=[w.gpt]).handle
        w.db.submit("link", {"src": c, "rel": "HAS_EVIDENCE", "dst": e}, actor=w.human,
                    via=[w.gpt])
    return c


def _queue(w, claim=None, ttype=None):
    return [t for t in tasks.list_tasks(w.db.conn) if t["status"] == "open"
            and (claim is None or t["target_claim"] == claim)
            and (ttype is None or t["task_type"] == ttype)]


def _types(w, claim):
    return sorted(t["task_type"] for t in _queue(w, claim))


def _classify(w, who, claim, routes, **extra):
    payload = {"target": claim, "routes": [
        {"route": r, "reach": reach, "reason": f"synthetic: {r} applies to the statement",
         "domain": "the synthetic model as stated"} for r, reach in routes], **extra}
    return w.db.submit("classify_check", payload, actor=w.human, via=[who])


def _take(w, who, task_key, op, payload):
    """Claim a derived task and submit its result through the task layer."""
    t = w.db.submit("task_claim", {"task": task_key}, actor=w.human, via=[who]).handle
    row = tasks.find(w.db.conn, t)
    w.db.submit("task_submit", {"task": t, "input_hash": row["input_hash"],
                                "request_id": f"{who}-{t}",
                                "result": {"op": op, "payload": payload}},
                actor=w.human, via=[who])
    return t


# ── §11.1–§11.3: 52 unchecked model claims, no duplicates, identical after rebuild ──────────────

def test_52_unchecked_model_claims_yield_a_reasoned_queue(w):
    src = _source(w)
    claims = [_extracted_claim(w, i, src) for i in range(1, 53)]
    assert {w.status(c) for c in claims} == {"unchecked"}
    q = _queue(w)
    count = collections.Counter(t["task_type"] for t in q)
    assert count["CHECK_CLASSIFICATION"] == 52 and count["EXTRACTION_CHECK"] == 52
    assert all(t["reason"] for t in q)
    # the extractor and the claim's authors may not take checking tasks
    assert all(w.gpt in t["excluded_reviewers"] for t in q)
    # no jury by default: the planner asks for a classification first
    plan = check_plan(w.db.conn, claims[0])
    assert plan["jury"]["role"] == "not_planned"
    assert plan["next_steps"][0] == {"task": "CHECK_CLASSIFICATION"}


def test_recomputing_the_queue_never_duplicates_and_writes_nothing(w):
    src = _source(w)
    for i in range(1, 6):
        _extracted_claim(w, i, src)
    head = w.db.conn.execute("SELECT COUNT(*) FROM task_events").fetchone()[0]
    first = [t["task_key"] for t in tasks.list_tasks(w.db.conn)]
    second = [t["task_key"] for t in tasks.list_tasks(w.db.conn)]
    assert first == second and len(first) == len(set(first))
    assert w.db.conn.execute("SELECT COUNT(*) FROM task_events").fetchone()[0] == head
    assert w.db.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_queue_is_identical_after_rebuild(w, tools):
    src = _source(w)
    c1 = _extracted_claim(w, 1, src)
    _extracted_claim(w, 2, src)
    _classify(w, w.gemini, c1, [("symbolic_derivation", "general")])
    m = _method(w, "symbolic", artifact="cas.py", actor=tools[0])
    w.op("link", {"src": m, "rel": "TESTS", "dst": c1})
    before = tasks.list_tasks(w.db.conn)
    w.db.rebuild()
    assert tasks.list_tasks(w.db.conn) == before


# ── §11.4: missing methods yield development tasks, never a jury ───────────────────────────────

def test_missing_method_yields_a_development_task(w, tools):
    src = _source(w)
    c = _extracted_claim(w, 1, src)
    other = _method(w, "enumeration", artifact="enum.py", actor=tools[0])
    _classify(w, w.gemini, c, [("finite_enumeration", "general"), ("anti_delphi", "judgement")],
              formalization="forall x in the finite set X, P x")
    dev = _queue(w, c, "METHOD_DEVELOPMENT")
    assert len(dev) == 1 and other in tasks.task_pack(w.db.conn, dev[0]["task_key"])[
        "input"]["candidates"]
    plan = check_plan(w.db.conn, c)
    assert plan["feature_source"] == "classification"
    assert plan["jury"]["role"] == "not_planned"            # no method is no reason for a jury
    assert {"task": "METHOD_DEVELOPMENT", "kind": "enumeration", "candidates": [other]} in \
        plan["next_steps"]
    # finding the method = linking it; the development task disappears, the next stages appear
    _take(w, w.claude, dev[0]["task_key"], "link", {"src": other, "rel": "TESTS", "dst": c})
    assert not _queue(w, c, "METHOD_DEVELOPMENT")
    assert _queue(w, c, "RUN_CHECK") and _queue(w, None, "METHOD_EXAMINATION")


def test_judgement_only_classification_makes_the_jury_primary(w):
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("expert_review", "judgement")])
    assert check_plan(w.db.conn, c)["jury"]["role"] == "primary"
    assert not _queue(w, c, "METHOD_DEVELOPMENT")


# ── §11.5: changed assumptions lead to re-checking ────────────────────────────────────────────

def test_changed_assumption_marks_dependents_for_reassessment(w):
    # a claim imported through an LLM chain (proposed links): the task layer asks for a re-check
    c = _extracted_claim(w, 1, _source(w))
    a = w.db.conn.execute("SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON'",
                          (c,)).fetchone()[0]
    assert "REASSESSMENT" not in _types(w, c)
    w.op("deprecate", {"target": a, "reason": "the model was restated with another metric"})
    (t,) = _queue(w, c, "REASSESSMENT")
    assert a in t["reason"] and w.gpt in t["excluded_reviewers"]
    # a human-asserted claim (active links): the status rule itself marks it
    a2 = w.assumption("synthetic flat metric")
    c2 = w.claim("a second synthetic statement", assumptions=[a2]).handle
    w.op("deprecate", {"target": a2, "reason": "restated"})
    assert w.status(c2) == "needs_rereview"
    assert len(_queue(w, c2, "REASSESSMENT")) == 1           # one task, not two


# ── §11.6: a sample never yields a general proof status ───────────────────────────────────────

def test_a_sample_cannot_reach_a_general_status(w, tools):
    a, b, c3 = tools
    c = _extracted_claim(w, 1, _source(w))
    with pytest.raises(OpError, match="exceeds"):
        _classify(w, w.gemini, c, [("numerical_sample", "general")])
    with pytest.raises(OpError, match="exceeds"):
        _classify(w, w.gemini, c, [("numerical_reproduction", "bounded")])
    _classify(w, w.gemini, c, [("numerical_sample", "bounded")])
    m = _method(w, "numerical", actor=a)
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    _examined(w, c3, m)
    with pytest.raises(OpError, match="scope"):
        _check(w, a, c, m, scope="general")
    chk = _check(w, a, c, m, scope="bounded", bound="1000 random points").handle
    _check(w, b, c, m, scope="bounded", bound="1000 random points", reproduces=chk)
    assert not {"FORMALLY_VERIFIED", "FORMAL_PROOF_CHECKED", "SYMBOLICALLY_VERIFIED",
                "EXHAUSTIVELY_ENUMERATED"} & w.flags(c)
    assert w.status(c) != "validated"


# ── §11.7: an unexamined method cannot validate; no method confirms itself ─────────────────────

def test_unexamined_method_cannot_verify(w, tools):
    a, b, c3 = tools
    c = _extracted_claim(w, 1, _source(w))
    m = _method(w, "formal_proof", artifact="P.lean", actor=a)
    chk = _check(w, a, c, m, inp="P.lean").handle
    _check(w, b, c, m, reproduces=chk, inp="P.lean")
    _faithful(w, b, chk, via=[w.gemini])
    st = query.checks_of(w.db.conn, c)[0]["derived"]
    assert st["method_status"] == "unexamined" and not st["verifies"]
    assert "FORMALLY_VERIFIED" not in w.flags(c)
    with pytest.raises(OpError, match="own fitness"):
        _examined(w, a, m)                                   # the method's author
    _examined(w, c3, m, verdict="unfit")
    assert query.method_status(w.db.conn, m)["status"] == "suspended"   # objection raised
    assert "FORMALLY_VERIFIED" not in w.flags(c)


def test_a_method_cannot_confirm_its_own_correctness(w, tools):
    a, b, _ = tools
    m = _method(w, "symbolic", artifact="cas.py", actor=a)
    about = w.claim("the CAS routine of the method computes traces correctly").handle
    w.op("link", {"src": about, "rel": "CONCERNS_METHOD", "dst": m})
    with pytest.raises(OpError, match="own correctness"):
        _check(w, a, about, m)
    newer = _method(w, "symbolic", artifact="cas2.py", actor=a)
    w.op("link", {"src": newer, "rel": "SUPERSEDES", "dst": m})
    with pytest.raises(OpError, match="own correctness"):
        _check(w, b, about, newer)                           # nor a version of it


# ── §11.8: completed tasks close, the next stage appears ──────────────────────────────────────

def test_completed_tasks_close_and_the_pipeline_moves_on(w, tools):
    a, b, c3 = tools
    c = _extracted_claim(w, 1, _source(w))
    # an author's own classification is recorded but does not settle the question
    _classify(w, w.gpt, c, [("anti_delphi", "judgement")])
    assert "CHECK_CLASSIFICATION" in _types(w, c)
    (cls,) = _queue(w, c, "CHECK_CLASSIFICATION")
    with pytest.raises(OpError, match="excluded"):
        w.db.submit("task_claim", {"task": cls["task_key"]}, actor=w.human, via=[w.gpt])
    t = _take(w, w.gemini, cls["task_key"], "classify_check", {
        "target": c, "routes": [{"route": "symbolic_derivation", "reach": "general",
                                 "reason": "a closed-form trace identity",
                                 "domain": "the stated representation"}]})
    assert tasks.task_state(w.db.conn, tasks.find(w.db.conn, t))["status"] == "done"
    assert "CHECK_CLASSIFICATION" not in _types(w, c)
    assert {"FORMALIZATION", "METHOD_DEVELOPMENT"} <= set(_types(w, c))
    # formalization and method
    (f,) = _queue(w, c, "FORMALIZATION")
    _take(w, w.claude, f["task_key"], "classify_check", {
        "target": c, "formalization": "tr(R | V) = 28",
        "routes": [{"route": "symbolic_derivation", "reach": "general",
                    "reason": "a closed-form trace identity",
                    "domain": "the stated representation"}]})
    assert "FORMALIZATION" not in _types(w, c)
    m = _method(w, "symbolic", artifact="cas.py", actor=a)
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    assert "RUN_CHECK" in _types(w, c)
    # running the check: the run task closes, a reproduction task appears that hides the output
    (run,) = _queue(w, c, "RUN_CHECK")
    _take(w, a, run["task_key"], "record_check", {
        "target": c, "method": m, "result": "holds", "scope": "general",
        "description": "synthetic run of the CAS routine", "formalization": "tr(R | V) = 28",
        "input": _ref("in-1"), "output": _ref("out-1")})
    assert "RUN_CHECK" not in _types(w, c)
    (rep,) = _queue(w, c, "CHECK_REPRODUCTION")
    pack = tasks.task_pack(w.db.conn, rep["task_key"])["input"]
    assert "output" not in str(pack) and a in rep["excluded_reviewers"]
    chk = pack["check"]
    _take(w, b, rep["task_key"], "record_check", {
        "target": c, "method": m, "result": "holds", "scope": "general", "reproduces": chk,
        "description": "synthetic re-run", "formalization": "tr(R | V) = 28",
        "input": _ref("in-1"), "output": _ref("out-1")})
    assert "CHECK_REPRODUCTION" not in _types(w, c)
    # one method lineage only: an independent derivation is asked for
    assert "INDEPENDENT_DERIVATION" in _types(w, c)
    m2 = _method(w, "enumeration", artifact="enum.py", actor=b)
    w.op("link", {"src": m2, "rel": "TESTS", "dst": c})
    _check(w, a, c, m2, formalization="tr(R | V) = 28", domain="all 9 basis vectors")
    # a second method by the same identity is no independent derivation either
    (ind,) = _queue(w, c, "INDEPENDENT_DERIVATION")
    assert "one identity" in ind["reason"] and a in ind["excluded_reviewers"]
    _check(w, b, c, m2, formalization="tr(R | V) = 28", domain="all 9 basis vectors",
           inp="in-3")
    # ADR-0011 E2: b reproduced a's check before, so it knew the result; its own run is no
    # independent derivation path either (derived from the journal, not declared)
    (ind,) = _queue(w, c, "INDEPENDENT_DERIVATION")
    assert "ADR-0011" in ind["reason"] and b in ind["excluded_reviewers"]
    _check(w, tools[2], c, m2, formalization="tr(R | V) = 28", domain="all 9 basis vectors",
           inp="in-4")
    assert "INDEPENDENT_DERIVATION" not in _types(w, c)


def test_conflicting_and_stale_checks_and_open_questions(w, tools):
    a, b, c3 = tools
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("numerical_reproduction", "instance")])
    m = _method(w, "numerical", actor=a)
    _check(w, a, c, m, scope="instance")
    _check(w, b, c, m, scope="instance", result="witness_against", inp="in-2")
    assert "CHECK_CONFLICT" in _types(w, c)
    newer = _method(w, "numerical", artifact="num2.py", actor=a)
    w.op("link", {"src": newer, "rel": "SUPERSEDES", "dst": m})
    assert {t["input"]["current"] for t in tasks.derived_tasks(w.db.conn)
            if t["task_type"] == "STALE_CHECK"} == {newer}
    q = w.op("create", {"type": "question", "text": "which filling realises the cone?"}).handle
    w.op("record_attempt", {"target": q, "result": "failure",
                            "description": "resolve only the A1 components",
                            "failure_cause": "four further components stay untreated",
                            "negative_scope": "the original quotient only"})
    (open_q,) = [t for t in tasks.derived_tasks(w.db.conn) if t["task_type"] == "OPEN_QUESTION"]
    assert open_q["input"]["failed_attempts"]
    ans = w.claim("the cone is realised by the A1 filling plus four further pieces").handle
    w.op("link", {"src": ans, "rel": "ANSWERS", "dst": q})
    assert not [t for t in tasks.derived_tasks(w.db.conn) if t["task_type"] == "OPEN_QUESTION"]


def test_foundation_gaps_yield_their_tasks(w):
    src = _source(w)
    bare = w.claim("a statement without any assumption", via=[w.gpt]).handle
    assert {"ASSUMPTION_REVIEW", "SCOPE_CLARIFICATION", "EVIDENCE_LOCATION"} <= set(
        _types(w, bare))
    c = _extracted_claim(w, 2, src)
    _classify(w, w.gemini, c, [("anti_delphi", "judgement")],
              assumptions_incomplete="the metric signature is not stated",
              scope_unclear="it is open whether the flux sector is included")
    reasons = {t["task_type"]: t["reason"] for t in _queue(w, c)}
    assert "incomplete" in reasons["ASSUMPTION_REVIEW"]
    assert "unclear" in reasons["SCOPE_CLARIFICATION"]


def test_classification_validates_routes_and_reasons(w):
    c = _extracted_claim(w, 1, _source(w))
    with pytest.raises(OpError, match="routes"):
        w.db.submit("classify_check", {"target": c}, actor=w.human, via=[w.gemini])
    with pytest.raises(OpError, match="route must be"):
        _classify(w, w.gemini, c, [("majority_vote", "general")])
    with pytest.raises(OpError, match="bare_justification|only states a verdict"):
        w.db.submit("classify_check", {"target": c, "routes": [
            {"route": "formal_proof", "reach": "general", "reason": "ok",
             "domain": "all"}]}, actor=w.human, via=[w.gemini])
    z = w.db.submit("classify_check", {"target": c, "unclear": "the statement mixes two "
                                       "models; checkability depends on which is meant"},
                    actor=w.human, via=[w.gemini]).handle
    assert z.startswith("Z-")
    (t,) = _queue(w, c, "CHECK_CLASSIFICATION")
    assert "unclear" in t["reason"]


# ── §11.9: blind phases stay protected ────────────────────────────────────────────────────────

def test_blind_claims_get_no_research_tasks_and_classifications_are_embargoed(w):
    c = w.claim("a synthetic statement under blind review",
                assumptions=[w.assumption("synthetic premise")]).handle
    assert _queue(w, c)
    w.open(c, [w.claude, w.gemini])
    assert not [t for t in tasks.derived_tasks(w.db.conn)
                if t["target_claim"] == c and t["task_type"] not in ("BLIND_REVIEW",)]
    z = _classify(w, w.gemini, c, [("anti_delphi", "judgement")]).handle
    assert query.classifications_of(w.db.conn, c) == []
    assert [x["handle"] for x in query.classifications_of(w.db.conn, c, reader=w.gemini)] == [z]


def test_method_inventory_fields_are_validated(w, tools):
    m = _method(w, "symbolic", artifact="chars.py", actor=tools[0],
                principle="characters of tensor representations from eigenvalues",
                inputs="a signed permutation matrix", outputs="three traces",
                routes=["symbolic_derivation", "analytic_counterexample"],
                location={"repo": "example/repo", "commit": "0" * 40, "path": "chars.py"})
    data = json.loads(w.db.conn.execute("SELECT data_json FROM nodes WHERE handle=?",
                                        (m,)).fetchone()[0])
    assert data["routes"] == ["symbolic_derivation", "analytic_counterexample"]
    with pytest.raises(OpError, match="belongs to the check kind"):
        _method(w, "symbolic", artifact="x.py", routes=["numerical_sample"])
    with pytest.raises(OpError, match="location"):
        _method(w, "symbolic", artifact="y.py", location={"repo": "r"})


# ── §8: WORK_QUEUE.md, the derived public view ────────────────────────────────────────────────

def test_work_queue_view_is_deterministic_and_survives_rebuild(w, tools):
    from layer9db import work_queue

    src = _source(w)
    c1 = _extracted_claim(w, 1, src)
    _classify(w, w.gemini, c1, [("symbolic_derivation", "general")])
    _, head = w.db.verify()
    md = work_queue.render(w.db.conn, head)
    assert md == work_queue.render(w.db.conn, head)
    assert head in md and f"### {c1}" in md and "CHECK_CLASSIFICATION" not in md.split(
        f"### {c1}")[1].split("###")[0]
    w.db.rebuild()
    assert work_queue.render(w.db.conn, head) == md


def test_work_queue_view_hides_blind_claims_and_embargoed_work(w):
    from layer9db import work_queue

    c = w.claim("a synthetic statement under blind review",
                assumptions=[w.assumption("synthetic premise")]).handle
    w.open(c, [w.claude, w.gemini])
    z = _classify(w, w.gemini, c, [("anti_delphi", "judgement")]).handle
    md = work_queue.render(w.db.conn, "head")
    assert f"### {c}" not in md and z not in md
    assert "blinden Runde" in md and c in md.split("blinden Runde")[1].splitlines()[0]
