"""ADR-0011 (generation 10, approved 2026-12-17 with four precisions):

1. status stays ``validated``; its route is always stated (``validation`` in the status record);
2. identities with the same fingerprint (cih) are one principal; model families are documented,
   never excluded wholesale;
3. mathematics: two independent derivation paths as the rule, one machine-checked formal proof
   with an independently confirmed formalisation as the exception;
4. a documented rule change (adopt_ruleset) re-evaluates every claim from its position on; the
   evaluations before it are kept.

Synthetic data only. Every state is also checked after a SQLite rebuild."""

from __future__ import annotations

import json

import pytest

from layer9db import OpError, conflicts, engine, rules, tasks

from .conftest import run_round
from .test_status_logic_v2 import _owed
from .test_verification import _check, _examined, _faithful, _method, _ref, _tool


@pytest.fixture
def t(w):
    return [_tool(w, f"ci-runner-{i}") for i in range(8)]


def _claim(w, text="every n in 1..10 satisfies P", **kw):
    return w.claim(text, assumptions=[w.assumption("synthetic: n ranges over 1..10")],
                   **kw).handle


def _classified(w, c, who):
    w.db.submit("classify_check", {"target": c, "routes": [
        {"route": "symbolic_derivation", "reach": "general", "reason": "synthetic: a closed "
         "form exists", "domain": "the stated range"}]}, actor=who)


def _path(w, claim, *, author, reproducer, examiner, confirmer, kind="symbolic",
          artifact="a.py", inp="in-1", out="out-1", runner=None):
    """One derivation path: method (author), run (runner or author), reproduction by another
    principal, method examined, formalisation confirmed."""
    m = _method(w, kind, artifact=artifact, actor=author)
    w.op("link", {"src": m, "rel": "TESTS", "dst": claim})
    c = _check(w, runner or author, claim, m, inp=inp, out=out).handles[0]
    _check(w, reproducer, claim, m, inp=inp, out=out, reproduces=c)
    _examined(w, examiner, m)
    _faithful(w, confirmer, c)
    return m, c


def _adopt(w, version="rs-3"):
    w.op("set_ruleset", {"version": version, "params": {"status_logic": 4}})
    return w.op("adopt_ruleset", {"version": version, "reason": "ADR-0011: deterministic "
                                  "validation route for mathematically checkable claims"})


def _validation(w, c):
    row = w.db.conn.execute("SELECT status_json FROM nodes WHERE handle=?", (c,)).fetchone()
    return json.loads(row[0]).get("validation")


def _both(w, c, status, mode=None):
    for _ in range(2):
        assert w.status(c) == status
        v = _validation(w, c)
        if status == "validated":
            assert v is not None and (mode is None or v.get("mode", v["route"]) == mode)
        else:
            assert v is None
        w.db.rebuild()


# ── precision 3 and 1: the rule, two independent derivation paths ────────────────────────────

def test_two_independent_paths_validate_after_the_rule_change_and_name_their_route(w, t):
    c = _claim(w)
    _, u1 = _path(w, c, author=t[0], reproducer=t[1], examiner=t[2], confirmer=t[2])
    _, u2 = _path(w, c, author=t[3], reproducer=t[4], examiner=t[5], confirmer=t[5],
                  artifact="b.py", inp="in-2", out="out-2")
    # before a documented rule change, checks alone never validate (historical rule)
    assert w.status(c) == "unchecked" and _validation(w, c) is None
    adopt = _adopt(w)
    _both(w, c, "validated", "two_derivations")
    v = _validation(w, c)
    assert v["route"] == "deterministic" and v["checks"] == [u1, u2] and v["ruleset"] == "rs-3"
    # families are documented for every link of the chain
    assert v["families"] == ["tool:ci-runner-0", "tool:ci-runner-3"]
    assert v["chain"][0]["method_examined_by"][0]["family"] == "tool:ci-runner-2"
    # the change is documented: status history at the adoption, earlier evaluation kept
    hist = w.db.conn.execute("SELECT old, new, seq FROM status_history WHERE handle=? "
                             "ORDER BY id DESC LIMIT 1", (c,)).fetchone()
    assert tuple(hist) == ("unchecked", "validated", adopt.seq)
    before = w.db.conn.execute("SELECT status, ruleset FROM reevaluations WHERE handle=? "
                               "AND seq=?", (c, adopt.seq)).fetchone()
    assert tuple(before) == ("unchecked", None)


def test_one_path_is_not_enough(w, t):
    c = _claim(w)
    _path(w, c, author=t[0], reproducer=t[1], examiner=t[2], confirmer=t[2])
    _adopt(w)
    _both(w, c, "unchecked")
    reasons = rules.derive(w.db.conn, c).reasons
    assert any("deterministic route" in r and "only one independent" in r for r in reasons)


def test_a_path_by_someone_who_saw_the_first_result_is_not_independent(w, t):
    """t[1] reproduced the first check (same output hash: it knew the result); its own later
    derivation is not an independent path — derived from the journal, nothing declared."""
    c = _claim(w)
    _path(w, c, author=t[0], reproducer=t[1], examiner=t[2], confirmer=t[2])
    _path(w, c, author=t[1], reproducer=t[4], examiner=t[5], confirmer=t[5],
          artifact="b.py", inp="in-2", out="out-2")
    _adopt(w)
    _both(w, c, "unchecked")
    assert any("recorded check" in r for r in rules.derive(w.db.conn, c).reasons)


def test_two_paths_of_one_principal_under_two_handles_are_one_path(w, t):
    """Precision 2: the same fingerprint is one principal, whatever the handle."""
    c = _claim(w)
    twin = w.db.submit("register_identity", {
        "kind": "llm", "label": "claude, second handle", "model_family": "anthropic",
        "declared_model": "claude-opus-5-5"}, actor=w.human).handle
    assert conflicts.same_principal(w.db.conn, twin, w.claude)
    m1 = _method(w, "symbolic", artifact="a.py", actor=t[0])
    m2 = _method(w, "symbolic", artifact="b.py", actor=t[3])
    for m in (m1, m2):
        w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    u1 = w.op("record_check", {"target": c, "method": m1, "result": "holds",
                               "scope": "general", "description": "synthetic run",
                               "formalization": "forall n in [1, 10], P n",
                               "input": _ref("in-1"), "output": _ref("out-1")},
              via=[w.claude]).handles[0]
    u2 = w.op("record_check", {"target": c, "method": m2, "result": "holds",
                               "scope": "general", "description": "synthetic run",
                               "formalization": "forall n in [1, 10], P n",
                               "input": _ref("in-2"), "output": _ref("out-2")},
              via=[twin]).handles[0]
    for m, u, i in ((m1, u1, 1), (m2, u2, 2)):
        _check(w, t[4], c, m, inp=f"in-{i}", out=f"out-{i}", reproduces=u)
        _examined(w, t[5], m)
        _faithful(w, t[6], u)
    _adopt(w)
    _both(w, c, "unchecked")


def test_numerical_agreement_alone_never_validates(w, t):
    c = _claim(w)
    for i in range(2):
        m = _method(w, "numerical", artifact=f"num{i}.py", actor=t[3 * i])
        w.op("link", {"src": m, "rel": "TESTS", "dst": c})
        u = _check(w, t[3 * i], c, m, scope="bounded", bound="n = 1..10, floats",
                   inp=f"in-{i}", out=f"out-{i}").handles[0]
        _check(w, t[3 * i + 1], c, m, scope="bounded", bound="n = 1..10, floats",
               inp=f"in-{i}", out=f"out-{i}", reproduces=u)
        _examined(w, t[3 * i + 2], m)
    _adopt(w)
    _both(w, c, "unchecked")
    assert any("no verifying check" in r for r in rules.derive(w.db.conn, c).reasons)


# ── precision 3: the exception, one machine-checked formal proof ─────────────────────────────

def test_a_machine_checked_proof_with_independently_confirmed_formalisation_suffices(w, t):
    c = _claim(w)
    _adopt(w)
    _, u = _path(w, c, kind="formal_proof", author=t[0], reproducer=t[1], examiner=t[2],
                 confirmer=t[3], artifact="Proof.lean")
    _both(w, c, "validated", "formal_proof")
    assert _validation(w, c)["checks"] == [u]


def test_a_proof_whose_formalisation_only_its_author_side_confirmed_does_not(w, t):
    """The confirmation must be independent of the check's and the claim's authors: the human
    who asserted the claim cannot supply it (engine) and nothing else stands in."""
    c = _claim(w)
    _adopt(w)
    m = _method(w, "formal_proof", artifact="Proof.lean", actor=t[0])
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    u = _check(w, t[0], c, m).handles[0]
    _check(w, t[1], c, m, reproduces=u)
    _examined(w, t[2], m)
    with pytest.raises(OpError, match="self_review"):
        _faithful(w, w.human, u)
    _both(w, c, "unchecked")


# ── precision 2: principals in the engine (generation 10), unchanged replay before ──────────

def test_the_same_model_under_a_new_handle_is_refused_where_independence_is_required(w, t):
    twin = w.db.submit("register_identity", {
        "kind": "llm", "label": "gpt, second handle", "model_family": "openai",
        "declared_model": "gpt-x"}, actor=w.human).handle
    c = w.claim("every n in 1..10 satisfies Q", via=[w.gpt]).handle      # asserted by gpt
    m = w.op("create", {"type": "method", "title": "gpt's enumeration", "check_kind":
                        "enumeration", "scope": "general", "artifact": _ref("g.py"),
                        "preconditions": ["inputs are integers"],
                        "limits": ["only the stated domain"]}, via=[w.gpt]).handle
    u = _check(w, t[0], c, m, domain="the integers 1..10").handles[0]
    with pytest.raises(OpError, match="asserted"):
        _faithful(w, w.human, u, via=[twin])                  # claim author's principal
    with pytest.raises(OpError, match="self_review"):
        w.op("examine_method", {"method": m, "verdict": "fit", "reason": "synthetic probe "
             "of a method by the same principal", "scope": "C"}, via=[twin])
    v = w.op("record_check", {"target": c, "method": m, "result": "holds", "scope": "general",
                              "description": "run", "domain": "the integers 1..10",
                              "formalization": "forall n in [1, 10], P n",
                              "input": _ref("in-1"), "output": _ref("out-1")},
             via=[w.gemini]).handles[0]
    gem2 = w.db.submit("register_identity", {
        "kind": "llm", "label": "gemini, second handle", "model_family": "google",
        "declared_model": "gemini-x"}, actor=w.human).handle
    with pytest.raises(OpError, match="another principal"):
        w.op("record_check", {"target": c, "method": m, "result": "holds", "scope": "general",
                              "description": "re-run", "domain": "the integers 1..10",
                              "formalization": "forall n in [1, 10], P n", "reproduces": v,
                              "input": _ref("in-1"), "output": _ref("out-1")}, via=[gem2])
    # the model family alone excludes no one: another openai model is a separate principal
    other = w.db.submit("register_identity", {
        "kind": "llm", "label": "another openai model", "model_family": "openai",
        "declared_model": "gpt-y"}, actor=w.human).handle
    assert not conflicts.same_principal(w.db.conn, other, w.gpt)
    _faithful(w, w.human, u, via=[other])


def test_generation_9_journals_keep_handle_level_independence(w, t, monkeypatch):
    twin = w.db.submit("register_identity", {
        "kind": "llm", "label": "gpt, second handle", "model_family": "openai",
        "declared_model": "gpt-x"}, actor=w.human).handle
    c = w.claim("every n in 1..10 satisfies Q", via=[w.gpt]).handle
    m = _method(w, "enumeration", artifact="e.py", actor=t[0])
    u = _check(w, t[0], c, m, domain="the integers 1..10").handles[0]
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 9)
    _faithful(w, w.human, u, via=[twin])          # accepted as it was under generation 9
    with pytest.raises(OpError, match="unknown|unsupported|generation 10"):
        w.op("adopt_ruleset", {"version": "rs-x", "reason": "probe of an old generation"})
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 10)
    w.db.rebuild()
    assert w.db.conn.execute("SELECT COUNT(*) FROM assurance_events WHERE subject=? AND "
                             "kind='formalization_check'", (u,)).fetchone()[0] == 1


# ── precision 4: the documented rule change ──────────────────────────────────────────────────

def test_the_rule_change_is_administrative_named_and_keeps_the_earlier_evaluation(w, t):
    c = _claim(w)
    w.op("set_ruleset", {"version": "rs-3", "params": {"status_logic": 4}})
    with pytest.raises(OpError):
        w.op("adopt_ruleset", {"version": "rs-3", "reason": "a model may not change rules"},
             via=[w.claude])
    with pytest.raises(OpError, match="reason"):
        w.op("adopt_ruleset", {"version": "rs-3"})
    with pytest.raises(OpError, match="does not exist"):
        w.op("adopt_ruleset", {"version": "rs-9", "reason": "unknown rule set"})
    a = w.op("adopt_ruleset", {"version": "rs-3", "reason": "ADR-0011 adopted"})
    with pytest.raises(OpError, match="already"):
        w.op("adopt_ruleset", {"version": "rs-3", "reason": "twice"})
    kept = w.db.conn.execute("SELECT status, status_json FROM reevaluations WHERE handle=? "
                             "AND seq=?", (c, a.seq)).fetchone()
    assert kept["status"] == "unchecked" and json.loads(kept["status_json"])["levels"]
    # an unchecked claim now lists what the deterministic route still lacks
    assert any("deterministic route" in r for r in rules.derive(w.db.conn, c).reasons)
    w.db.rebuild()
    assert w.db.conn.execute("SELECT COUNT(*) FROM reevaluations").fetchone()[0] >= 1


def test_a_review_round_validation_names_its_route_under_the_new_rules(w):
    c = _claim(w)
    run_round(w, c, {w.claude: {}, w.gpt: {}, w.gemini: {}})
    assert w.status(c) == "validated" and _validation(w, c) is None     # historical record
    _adopt(w)
    _both(w, c, "validated", "review_round")
    assert _validation(w, c)["families"] == ["anthropic", "google", "openai"]


def test_a_reasoned_refute_after_deterministic_validation_contests_it(w, t):
    c = _claim(w)
    _adopt(w)
    _path(w, c, kind="formal_proof", author=t[0], reproducer=t[1], examiner=t[2],
          confirmer=t[3], artifact="Proof.lean")
    assert w.status(c) == "validated"
    rv = [w.claude, w.gpt, w.gemini]
    rnd = w.open(c, rv).handle
    w.review(rnd, w.claude, "refute", counterexamples=[
        {"text": "n = 7 seems to violate P under a reading of the definition",
         "severity": "minor"}])
    w.review(rnd, w.gpt)
    w.review(rnd, w.gemini)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    for who in rv:
        verdict = "refute" if who == w.claude else "support"
        w.revise(rnd, who, verdict, responses=[
            {"objection": o["handle"], "stance": "rebut",
             "reason": f"{who}: the machine-checked proof covers n = 7"}
            for o in _owed(w, rnd, who)])
    w.op("advance_review", {"round": rnd, "to": "closed"})
    _both(w, c, "contested")


# ── E2 / E3 in the work queue ────────────────────────────────────────────────────────────────

def _open(w, c, ttype):
    return [x for x in tasks.list_tasks(w.db.conn) if x["status"] == "open"
            and x["target_claim"] == c and x["task_type"] == ttype]


def test_formalization_check_task_bars_check_claim_and_text_authors(w, t):
    c = _claim(w)
    _classified(w, c, t[7])
    m1 = _method(w, "symbolic", artifact="a.py", actor=t[0])
    m2 = _method(w, "symbolic", artifact="b.py", actor=t[3])
    for m in (m1, m2):
        w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    _check(w, t[0], c, m1)
    u2 = _check(w, t[3], c, m2, inp="in-2", out="out-2").handles[0]   # same formal text
    (task,) = [x for x in _open(w, c, "FORMALIZATION_CHECK")
               if tasks.task_pack(w.db.conn, x["task_key"])["input"]["check"] == u2]
    assert {t[0], t[3], w.human} <= set(task["excluded_reviewers"])
    # the text's original author may confirm technically, but that does not close the need
    _faithful(w, t[0], u2)
    assert any(tasks.task_pack(w.db.conn, x["task_key"])["input"]["check"] == u2
               for x in _open(w, c, "FORMALIZATION_CHECK"))
    _faithful(w, t[6], u2)
    assert not any(tasks.task_pack(w.db.conn, x["task_key"])["input"]["check"] == u2
                   for x in _open(w, c, "FORMALIZATION_CHECK"))


def test_declared_prior_exposure_only_removes_independence(w, t):
    c = _claim(w)
    _classified(w, c, t[7])
    m = _method(w, "symbolic", artifact="a.py", actor=t[0])
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    with pytest.raises(OpError, match="prior_exposure"):
        _check(w, t[0], c, m, prior_exposure=[])
    u = _check(w, t[0], c, m, prior_exposure=["U-0 of another node"]).handles[0]
    row = w.db.conn.execute("SELECT * FROM checks WHERE handle=?", (u,)).fetchone()
    assert any("prior exposure" in r for r in rules.check_independence(w.db.conn, c, row))
    assert _open(w, c, "INDEPENDENT_DERIVATION")


def test_a_check_author_reviewing_later_is_recorded_contaminated(w, t):
    c = _claim(w)
    m = _method(w, "symbolic", artifact="a.py", actor=t[0])
    w.op("link", {"src": m, "rel": "TESTS", "dst": c})
    w.op("record_check", {"target": c, "method": m, "result": "holds", "scope": "general",
                          "description": "synthetic run", "formalization": "forall n, P n",
                          "input": _ref("in-1"), "output": _ref("out-1")}, via=[w.claude])
    rnd = w.open(c, [w.claude, w.gpt, w.gemini]).handle
    w.review(rnd, w.claude)
    ind = w.db.conn.execute("SELECT independence FROM reviews WHERE round=? AND reviewer=?",
                            (rnd, w.claude)).fetchone()[0]
    assert ind == "contaminated"


def test_the_extraction_must_be_confirmed_by_another_principal(w, t):
    """The chain starts at the source: a claim extracted by gpt needs a faithful extraction
    check by another principal — even while its evidence link is only proposed."""
    src = w.op("create", {"type": "source", "kind": "note", "title": "synthetic manuscript",
                          "url": "https://example.org/m.pdf"}).handle
    c = _claim(w)
    e = w.op("create", {"type": "evidence", "source": src,
                        "locator": "https://example.org/m.pdf#page=2"}).handle
    lk = w.op("link", {"src": c, "rel": "HAS_EVIDENCE", "dst": e}, via=[w.gpt]).handles[0]
    _adopt(w)
    _path(w, c, kind="formal_proof", author=t[0], reproducer=t[1], examiner=t[2],
          confirmer=t[3], artifact="Proof.lean")
    assert w.status(c) == "unchecked"
    assert any("extraction via" in r for r in rules.derive(w.db.conn, c).reasons)
    twin = w.db.submit("register_identity", {
        "kind": "llm", "label": "gpt, second handle", "model_family": "openai",
        "declared_model": "gpt-x"}, actor=w.human).handle
    with pytest.raises(OpError, match="different identity"):
        w.op("check_extraction", {"link": lk, "verdict": "faithful"}, via=[twin])
    w.op("check_extraction", {"link": lk, "verdict": "faithful",
                              "note": "page 2 states it with the same range"}, via=[w.gemini])
    _both(w, c, "validated", "formal_proof")


# ── F-19 (found in the cross-review of 146b0e4): one script under two method handles ─────────

def test_f19_the_same_artifact_under_two_method_handles_is_one_derivation(w, t):
    c = _claim(w)
    _classified(w, c, t[7])
    _path(w, c, author=t[0], reproducer=t[1], examiner=t[2], confirmer=t[2], artifact="same.py")
    _, u2 = _path(w, c, author=t[3], reproducer=t[4], examiner=t[5], confirmer=t[5],
                  artifact="same.py")
    _adopt(w)
    _both(w, c, "unchecked")
    assert any("run the same artifact" in r for r in rules.derive(w.db.conn, c).reasons)
    # the planner keeps asking for an independent derivation, and the same script again under
    # a third handle cannot answer it
    (ind,) = _open(w, c, "INDEPENDENT_DERIVATION")
    m3 = _method(w, "symbolic", artifact="same.py", actor=t[6])
    w.op("link", {"src": m3, "rel": "TESTS", "dst": c})
    tk = w.db.submit("task_claim", {"task": ind["task_key"]}, actor=t[6]).handle
    row = tasks.find(w.db.conn, tk)
    with pytest.raises(OpError, match="artifact"):
        w.db.submit("task_submit", {"task": tk, "input_hash": row["input_hash"],
                                    "request_id": "t6-f19", "result": {
                                        "op": "record_check", "payload": {
                                            "target": c, "method": m3, "result": "holds",
                                            "scope": "general", "description": "re-run",
                                            "formalization": "forall n in [1, 10], P n",
                                            "input": _ref("in-9"), "output": _ref("out-9")}}},
                    actor=t[6])
    # t[6] linked a method to the claim, so it is involved now; a genuinely different artifact
    # by an uninvolved principal is a second path
    fresh = _tool(w, "ci-runner-fresh")
    _path(w, c, author=fresh, reproducer=t[7], examiner=t[5], confirmer=t[5],
          artifact="other.py", inp="in-2", out="out-2")
    _both(w, c, "validated", "two_derivations")


def test_f19_an_artifact_shared_with_an_earlier_version_counts_too(w, t):
    """The comparison covers the whole lineage: re-using the predecessor's script of the other
    path under a new lineage is still one derivation."""
    c = _claim(w)
    m_old = _method(w, "symbolic", artifact="v1.py", actor=t[0])
    _path(w, c, author=t[0], reproducer=t[1], examiner=t[2], confirmer=t[2], artifact="v2.py")
    m_new = w.db.conn.execute("SELECT handle FROM nodes WHERE type='method' ORDER BY "
                              "created_seq DESC LIMIT 1").fetchone()[0]
    w.op("link", {"src": m_new, "rel": "SUPERSEDES", "dst": m_old})
    _path(w, c, author=t[3], reproducer=t[4], examiner=t[5], confirmer=t[5], artifact="v1.py",
          inp="in-2", out="out-2")
    _adopt(w)
    _both(w, c, "unchecked")
    assert rules.shared_derivation(w.db.conn, m_new, w.db.conn.execute(
        "SELECT handle FROM nodes WHERE type='method' ORDER BY created_seq DESC LIMIT 1"
    ).fetchone()[0])


def test_f20_a_task_taken_at_generation_10_keeps_its_key_and_f19_still_holds(w, t, monkeypatch):
    """F-20: a task taken under generation 10 has the pack (and key) generation 10 built, without
    ``avoid_artifacts``; the rebuild finds it again. Answering it under generation 11 with the
    same script is refused all the same: F-19 is read from the lineages to avoid."""
    c = _claim(w)
    _classified(w, c, t[7])
    _path(w, c, author=t[0], reproducer=t[1], examiner=t[2], confirmer=t[2], artifact="same.py")
    m3 = _method(w, "symbolic", artifact="same.py", actor=t[6])
    w.op("link", {"src": m3, "rel": "TESTS", "dst": c})
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 10)
    (ind,) = [d for d in tasks.derived_tasks(w.db.conn, 10)
              if d["task_type"] == "INDEPENDENT_DERIVATION" and d["target_claim"] == c]
    assert "avoid_artifacts" not in ind["input"]
    assert ind["task_key"] not in {d["task_key"] for d in tasks.derived_tasks(w.db.conn)}
    tk = w.db.submit("task_claim", {"task": ind["task_key"]}, actor=t[6]).handle
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 11)
    row = tasks.find(w.db.conn, tk)
    with pytest.raises(OpError, match="artifact"):
        w.db.submit("task_submit", {"task": tk, "input_hash": row["input_hash"],
                                    "request_id": "t6-f20", "result": {
                                        "op": "record_check", "payload": {
                                            "target": c, "method": m3, "result": "holds",
                                            "scope": "general", "description": "re-run",
                                            "formalization": "forall n in [1, 10], P n",
                                            "input": _ref("in-9"), "output": _ref("out-9")}}},
                    actor=t[6])
    before = w.db.conn.execute("SELECT input_json FROM tasks WHERE handle=?", (tk,)).fetchone()
    w.db.rebuild()
    after = w.db.conn.execute("SELECT input_json FROM tasks WHERE handle=?", (tk,)).fetchone()
    assert tuple(before) == tuple(after)
