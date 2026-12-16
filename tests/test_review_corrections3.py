"""Regression tests for findings F-6, F-7 and F-8 (independent review of b23604d, ADR-0005 §1-2).

Synthetic data only. Each test fails on b23604d (see docs/findings/regression_on_b23604d.out).
"""

from __future__ import annotations

import json

import pytest

from layer9db import Layer9, OpError, engine, query, tasks
from layer9db.cli import main as cli_main

from . import test_tasks as _t
from .conftest import World, make_clock, run_round

# fixtures and helpers shared with the task tests
tw, claim = _t.tw, _t.claim
accept, as_, proposed, submit = _t.accept, _t.as_, _t.proposed, _t.submit


def _llm_claim(w: World, author: str, text: str = "the synthetic series converges") -> str:
    a = w.assumption()
    c = w.db.submit("claim", {"statement": text, "category": "MODEL", "modality": "hypothesis",
                              "assumptions": [a]}, actor=w.human, via=[author]).handle
    w.op("accept", {"target": c})
    return c


# ═══ F-6: no self-review, also outside task management ═══════════════════════════════════════

def test_f6_author_cannot_be_planned_as_reviewer(w):
    c = _llm_claim(w, w.claude)
    with pytest.raises(OpError, match="self_review"):
        w.open(c, [w.claude, w.gpt])
    # without the author the round opens normally
    assert w.open(c, [w.gpt, w.gemini]).handle.startswith("R-")


def test_f6_human_author_is_excluded_too(w):
    c = w.claim("a synthetic claim asserted directly by the administrator",
                assumptions=[w.assumption()]).handle      # a human claim is active at once
    with pytest.raises(OpError, match="self_review"):
        w.open(c, [w.human, w.gpt])


def test_f6_co_asserter_is_excluded(w):
    c = _llm_claim(w, w.claude)
    a = w.db.conn.execute("SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON'",
                          (c,)).fetchone()[0]
    r = w.db.submit("claim", {"statement": "the synthetic series converges", "category": "MODEL",
                              "modality": "hypothesis", "assumptions": [a]},
                    actor=w.human, via=[w.gpt])
    assert r.handle == c                                     # a co-assertion, not a new claim
    with pytest.raises(OpError, match="self_review"):
        w.open(c, [w.gpt, w.gemini])


def test_f6_direct_submit_review_rechecks_authorship(w):
    """A co-assertion made after the round opened is caught at submission, not only at opening."""
    c = _llm_claim(w, w.claude)
    rnd = w.open(c, [w.gpt, w.gemini]).handle
    a = w.db.conn.execute("SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON'",
                          (c,)).fetchone()[0]
    w.db.submit("claim", {"statement": "the synthetic series converges", "category": "MODEL",
                          "modality": "hypothesis", "assumptions": [a]},
                actor=w.human, via=[w.gpt])
    with pytest.raises(OpError, match="self_review"):
        w.review(rnd, w.gpt)
    w.review(rnd, w.gemini)


def test_f6_prior_reviewers_are_recorded_as_contaminated(w):
    c = _llm_claim(w, w.claude, "a synthetic claim reviewed twice")
    run_round(w, c, {w.gpt: {}, w.gemini: {}})
    rnd = w.open(c, [w.gpt, w.gemini]).handle
    r = w.db.submit("submit_review", {
        "round": rnd, "stage": "initial", "verdict": "support", "packet_hash": w.packet_hash(rnd),
        "rationale": "the second pass of the synthetic derivation holds",
        "independence_statement": "fresh session",
        "derivation": {"kind": "own", "steps": ["second pass step 1", "second pass step 2"]},
    }, actor=w.human, via=[w.gpt])
    assert any("involved before" in n and "contaminated" in n for n in r.notes)
    ind = w.db.conn.execute("SELECT independence FROM reviews WHERE round=? AND reviewer=?",
                            (rnd, w.gpt)).fetchone()[0]
    assert ind == "contaminated"          # a declaration cannot override prior involvement
    w.review(rnd, w.gemini)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    w.revise(rnd, w.gpt)
    w.revise(rnd, w.gemini)
    w.op("advance_review", {"round": rnd, "to": "closed"})
    assert w.status(c) != "validated"     # re-review by the same reviewers never validates


def test_f6_objection_raiser_is_contaminated_but_own_round_work_is_not(w):
    c = _llm_claim(w, w.claude, "a synthetic claim with an early objection")
    w.db.submit("raise_objection", {"target": c, "kind": "logical_gap", "severity": "minor",
                                    "text": "synthetic: the bound in step 2 is not shown"},
                actor=w.human, via=[w.gemini])
    rnd = w.open(c, [w.gpt, w.gemini]).handle
    w.review(rnd, w.gpt)
    w.review(rnd, w.gemini)
    ind = dict(w.db.conn.execute("SELECT reviewer, independence FROM reviews WHERE round=?",
                                 (rnd,)).fetchall())
    assert ind[w.gemini] == "contaminated"
    assert ind[w.gpt] != "contaminated"   # its own initial review is not "prior involvement"
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    w.revise(rnd, w.gpt)
    assert w.db.conn.execute(
        "SELECT independence FROM reviews WHERE round=? AND reviewer=? AND stage='revision'",
        (rnd, w.gpt)).fetchone()[0] != "contaminated"


def test_f6_checking_task_excludes_a_later_co_asserter(tw, claim):
    t = proposed(tw, tw.expert, target_claim=claim)
    a = tw.db.conn.execute("SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON'",
                           (claim,)).fetchone()[0]
    as_(tw, tw.gemini, "claim", {"statement": "the synthetic sum is finite", "category": "MODEL",
                                 "modality": "hypothesis", "assumptions": [a]})
    with pytest.raises(OpError, match="excluded"):
        as_(tw, tw.gemini, "task_claim", {"task": t})
    as_(tw, tw.gpt, "task_claim", {"task": t})


def test_f6_old_journals_replay_unchanged(tmp_path, monkeypatch):
    """Records written under generation 3 keep their meaning: the self-review they contain is
    replayed (and stays visible as a fact), not retroactively refused."""
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 3)
    w = World(tmp_path / "l9")
    c = _llm_claim(w, w.claude)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    w.review(rnd, w.claude)
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 4)
    w.db.rebuild()
    assert w.db.conn.execute("SELECT COUNT(*) FROM reviews WHERE reviewer=?",
                             (w.claude,)).fetchone()[0] == 1
    w.db.verify()
    # new records follow the new rule
    with pytest.raises(OpError, match="self_review"):
        w.review(rnd, w.claude, stage="initial")
    w.db.close()


# ═══ F-7: a task result must be about the task's target ═════════════════════════════════════

def _other_claim(tw):
    a = tw.assumption()
    c = as_(tw, tw.claude, "claim", {"statement": "an unrelated synthetic product is positive",
                                     "category": "MODEL", "modality": "hypothesis",
                                     "assumptions": [a]}).handles[0]
    accept(tw, c)
    return c


def _objection(target):
    return {"op": "raise_objection", "payload": {
        "target": target, "kind": "counterexample", "severity": "major",
        "text": "synthetic counterexample n = 3"}}


def test_f7_result_about_another_claim_is_refused(tw, claim):
    other = _other_claim(tw)
    t = proposed(tw, tw.expert, target_claim=claim)
    as_(tw, tw.gpt, "task_claim", {"task": t})
    with pytest.raises(OpError, match="wrong_target"):
        submit(tw, tw.gpt, t, _objection(other))
    assert tasks.task_state(tw.db.conn, tasks.find(tw.db.conn, t))["status"] == "claimed"
    assert tw.db.conn.execute("SELECT COUNT(*) FROM objections").fetchone()[0] == 0
    submit(tw, tw.gpt, t, _objection(claim))
    assert tasks.task_state(tw.db.conn, tasks.find(tw.db.conn, t))["status"] == "done"


def test_f7_targets_are_resolved_through_records(tw, claim):
    other = _other_claim(tw)
    t = proposed(tw, tw.expert, target_claim=claim, task_type="REASSESSMENT")
    as_(tw, tw.gpt, "task_claim", {"task": t})
    # an objection handle on the other claim does not make the result about this claim
    o = as_(tw, tw.expert, "raise_objection", {"target": other, "kind": "logical_gap",
                                               "severity": "minor",
                                               "text": "synthetic gap elsewhere"}).handles[0]
    with pytest.raises(OpError, match="wrong_target"):
        submit(tw, tw.gpt, t, {"op": "annotate", "payload": {
            "target": o, "note": "synthetic note on the other claim's objection"}})
    # challenging the target against the other claim is about both: accepted
    submit(tw, tw.gpt, t, {"op": "challenge", "payload": {
        "target": claim, "against": other, "reason": "synthetic: the two cannot both hold"}})


def test_f7_targeted_task_refuses_untargeted_results(tw, claim):
    t = proposed(tw, tw.expert, target_claim=claim, task_type="LITERATURE_SEARCH")
    as_(tw, tw.gpt, "task_claim", {"task": t})
    with pytest.raises(OpError, match="no determinable target"):
        submit(tw, tw.gpt, t, {"op": "create", "payload": {
            "type": "source", "title": "synthetic source", "kind": "paper"}})


def test_f7_untargeted_task_keeps_creation_results(tw):
    t = proposed(tw, tw.expert, task_type="HYPOTHESIS",
                 research_question="synthetic: propose a bound for the series")
    as_(tw, tw.gpt, "task_claim", {"task": t})
    a = tw.assumption()
    r = submit(tw, tw.gpt, t, {"op": "claim", "payload": {
        "statement": "the synthetic series is bounded by 2", "category": "MODEL",
        "modality": "hypothesis", "assumptions": [a]}})
    assert any(h.startswith("C-") for h in r.handles)


# ═══ F-8: an embargoed task does not exist for anyone but its author ═════════════════════════

def _embargoed(tw, claim):
    accept(tw, claim)
    rnd = tw.open(claim, [tw.gpt, tw.gemini]).handle
    t = proposed(tw, tw.expert, target_claim=claim,
                 research_question="synthetic LEAK: the author suspects a sign error")
    return rnd, t


def test_f8_task_pack_hides_embargoed_task(tw, claim):
    _, t = _embargoed(tw, claim)
    for reader in (None, tw.gpt, tw.human):
        with pytest.raises(KeyError):
            tasks.task_pack(tw.db.conn, t, reader=reader)
    key = tasks.find(tw.db.conn, t)["task_key"]
    with pytest.raises(KeyError):
        tasks.task_pack(tw.db.conn, key)            # by key as well
    assert "LEAK" in tasks.task_pack(tw.db.conn, t, reader=tw.expert)["research_question"]


def test_f8_task_ops_answer_like_for_an_unknown_task(tw, claim):
    _, t = _embargoed(tw, claim)
    with pytest.raises(OpError) as hidden:
        as_(tw, tw.gpt, "task_claim", {"task": t})
    with pytest.raises(OpError) as unknown:
        as_(tw, tw.gpt, "task_claim", {"task": "W-99"})
    assert str(hidden.value).replace(t, "X") == str(unknown.value).replace("W-99", "X")
    with pytest.raises(OpError, match="unknown_handle"):
        tw.op("task_cancel", {"task": t, "reason": "synthetic"})


def test_f8_task_becomes_visible_after_the_freeze(tw, claim):
    rnd, t = _embargoed(tw, claim)
    tw.review(rnd, tw.gpt)
    tw.review(rnd, tw.gemini)
    tw.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    assert "LEAK" in tasks.task_pack(tw.db.conn, t)["research_question"]
    assert t in [x["task_id"] for x in tasks.list_tasks(tw.db.conn)]


def test_f8_cli_task_show_respects_the_embargo(tw, claim, capsys):
    _, t = _embargoed(tw, claim)
    tw.db.close()
    assert cli_main(["--home", str(tw.root), "task", "show", t]) == 1
    out = capsys.readouterr()
    assert "LEAK" not in out.out + out.err
    assert cli_main(["--home", str(tw.root), "task", "show", t, "--reader", tw.expert]) == 0
    assert "LEAK" in json.loads(capsys.readouterr().out)["research_question"]
    tw.db = Layer9(tw.root, clock=make_clock())


def test_status_is_unaffected_by_the_fixes(w):
    c = _llm_claim(w, w.claude, "a synthetic claim with an ordinary round")
    run_round(w, c, {w.gpt: {}, w.gemini: {}, w.expert: {}})
    assert query.get(w.db.conn, c)["epistemic_status"] in ("validated", "cross_model_checked")
