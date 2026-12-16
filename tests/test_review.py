"""ADR-0001 review procedure: blind phase, anti-Delphi, lines, objections, release.

Synthetic data only. Test cases 1–5, 10, 11 of the assignment (ADR-0001 §9)."""

from __future__ import annotations

import pytest

from layer9db import OpError, packets, query
from layer9db.rules import flag_names

from .conftest import run_round


def _claim(w, text="the glued surface is non-orientable"):
    return w.claim(text, assumptions=[w.assumption("synthetic: the gluing is a homeomorphism")]
                   ).handle


def _paper(w, title="Synthetic paper A", **extra):
    return w.op("create", {"type": "source", "title": title, "kind": "paper", **extra}).handle


# ── baseline: what a validation needs ──────────────────────────────────────────────────────

def test_three_families_own_derivations_validate(w):
    c = _claim(w)
    rnd = run_round(w, c, {w.claude: {}, w.gpt: {}, w.gemini: {}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "validated"
    assert view["alexandria_status"] == "VALIDATED"
    assert {"LLM_REVIEWED", "MULTI_FAMILY_REVIEWED", "BLIND_REVIEW_COMPLETED",
            "ANTI_DELPHI_COMPLETED", "INDEPENDENT_DERIVATION"} <= set(view["flags"])
    assert "HUMAN_REVIEWED" not in view["flags"]
    assert rnd in view["flag_evidence"]["ANTI_DELPHI_COMPLETED"]
    # independence of hosted chat models is only declared, never enforced
    assert {r[0] for r in w.db.conn.execute("SELECT independence FROM reviews")} == {"declared"}


def test_unanimity_of_one_family_is_not_enough(w):
    claude2 = w.op("register_identity", {"kind": "llm", "label": "claude code",
                                         "model_family": "Anthropic"}).handle
    c = _claim(w)
    run_round(w, c, {w.claude: {}, claude2: {}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "provisionally_supported"
    assert any("model families" in r for r in view["status_reasons"])


def test_majority_does_not_validate(w):
    c = _claim(w)
    run_round(w, c, {w.claude: {}, w.gpt: {}, w.gemini: {"verdict": "undecided"}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "cross_model_checked"
    assert any("majority" in r for r in view["status_reasons"])


def test_claim_without_assumption_cannot_validate(w):
    c = w.claim("no premises at all").handle
    run_round(w, c, {w.claude: {}, w.gpt: {}})
    assert w.status(c) == "cross_model_checked"


# ── 1: three LLMs, one shared source ────────────────────────────────────────────────────────

def test_shared_source_blocks_validation(w):
    c = _claim(w)
    s = _paper(w)
    basis = {"basis": [s], "derivation": {"kind": "none"}}
    run_round(w, c, {w.claude: basis, w.gpt: basis, w.gemini: basis})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "cross_model_checked"
    assert view["flag_evidence"]["SHARED_DEPENDENCY"] == [s]
    assert any(s in r and "independent of it" in r for r in view["status_reasons"])
    assert c in query.open_items(w.db.conn)["shared_dependency"]

    # a new round in which one derivation does not rest on S validates; it needs reviewers
    # without prior involvement (F-6: the first round's reviewers count as contaminated)
    run_round(w, c, {w.llm("anthropic"): {"basis": [s]}, w.llm("openai"): {"basis": [s]},
                     w.llm("google"): {}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "validated"
    assert "SHARED_DEPENDENCY" not in view["flags"]


def test_adopted_derivation_is_not_an_independent_line(w):
    c = _claim(w)
    rnd = w.open(c, [w.claude], min_reviews=1).handle
    v1 = w.review(rnd, w.claude).handle
    # gpt is not a planned reviewer of this round
    with pytest.raises(OpError, match="not_planned"):
        w.review(rnd, w.gpt, derivation={"kind": "adopted", "from": v1})
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    w.revise(rnd, w.claude)
    w.op("advance_review", {"round": rnd, "to": "closed"})

    rnd2 = w.open(c, [w.claude, w.gpt]).handle
    w.review(rnd2, w.claude)
    w.review(rnd2, w.gpt, derivation={"kind": "adopted", "from": v1})
    w.op("advance_review", {"round": rnd2, "to": "anti_delphi"})
    w.revise(rnd2, w.claude)
    w.revise(rnd2, w.gpt)
    w.op("advance_review", {"round": rnd2, "to": "closed"})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "cross_model_checked"
    assert any("independent derivation lines" in r for r in view["status_reasons"])
    assert "SHARED_DEPENDENCY" in view["flags"]


# ── 2: counterexample ───────────────────────────────────────────────────────────────────────

def _counterexample_round(w):
    c = _claim(w)
    rnd = w.open(c, [w.claude, w.gemini, w.gpt]).handle
    w.review(rnd, w.claude)
    w.review(rnd, w.gemini)
    w.review(rnd, w.gpt, "refute",
             counterexamples=[{"text": "synthetic gluing g0 yields an orientable surface"}])
    o = w.db.conn.execute("SELECT handle FROM objections WHERE claim=?", (c,)).fetchone()[0]
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    return c, rnd, o


def test_counterexample_conceded_refutes(w):
    c, rnd, o = _counterexample_round(w)
    assert w.status(c) == "contested"  # after disclosure: open critical objection
    for r in (w.claude, w.gemini):
        w.revise(rnd, r, "refute", change_reason="g0 is a valid counterexample",
                 rationale="the counterexample holds",
                 responses=[{"objection": o, "stance": "concede", "reason": "checked g0"}])
    assert w.status(c) == "refuted"  # sustained critical objection, even before closing
    w.revise(rnd, w.gpt, "refute")
    w.op("advance_review", {"round": rnd, "to": "closed"})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "refuted"
    assert view["alexandria_status"] == "DEPRECATED"
    assert view["objections"][0]["state"] == "sustained"


def test_counterexample_rebutted_stays_contested(w):
    c, rnd, o = _counterexample_round(w)
    w.revise(rnd, w.claude, responses=[
        {"objection": o, "stance": "rebut", "reason": "g0 is not a homeomorphism"}])
    w.revise(rnd, w.gemini, responses=[
        {"objection": o, "stance": "concede", "reason": "g0 looks valid"}])
    w.revise(rnd, w.gpt, "refute")
    w.op("advance_review", {"round": rnd, "to": "closed"})
    view = query.get(w.db.conn, c)
    # no majority verdict: one rebuttal keeps the objection open; the dissent stays stored
    assert view["epistemic_status"] == "contested"
    assert view["objections"][0]["state"] == "open"
    assert "OPEN_OBJECTION" in view["flags"]


def test_refute_without_reason_is_inadmissible(w):
    c = _claim(w)
    rnd = w.open(c, [w.gpt]).handle
    with pytest.raises(OpError, match="unreasoned_dissent"):
        w.review(rnd, w.gpt, "refute")


def test_revision_must_answer_every_open_objection(w):
    c, rnd, o = _counterexample_round(w)
    with pytest.raises(OpError, match="response_required"):
        w.revise(rnd, w.claude)


# ── 3: looking into another review ──────────────────────────────────────────────────────────

def test_blind_phase_read_and_write_guards(w):
    c = _claim(w)
    rnd = w.open(c, [w.claude, w.gpt, w.gemini]).handle
    v1 = w.review(rnd, w.claude).handle
    # regular disclosure only when every planned initial review is in
    with pytest.raises(OpError, match="reviews_outstanding"):
        w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    # write guard: an initial review may not refer to another review of the round
    with pytest.raises(OpError, match="blind_violation"):
        w.review(rnd, w.gpt, rationale=f"I agree with {v1}")
    with pytest.raises(OpError, match="blind_violation"):
        w.review(rnd, w.gpt, derivation={"kind": "adopted", "from": v1})
    with pytest.raises(OpError, match="packet_mismatch"):
        w.review(rnd, w.gpt, packet_hash="sha256:00")
    with pytest.raises(OpError, match="duplicate"):
        w.review(rnd, w.claude)
    # read guard
    with pytest.raises(packets.BlindViolation):
        packets.read_review(w.db.conn, v1, reader=w.gpt)
    assert packets.read_review(w.db.conn, v1, reader=w.claude)["handle"] == v1
    with pytest.raises(packets.BlindViolation):
        packets.anti_delphi_packet(w.db.conn, rnd)
    overview = packets.round_overview(w.db.conn, rnd)
    assert "body" not in overview["submitted"][0]
    # a reviewer who saw other material is recorded as contaminated, not blind
    v2 = w.review(rnd, w.gpt, prior_exposure="read the chat with claude").handle
    w.review(rnd, w.gemini)
    with pytest.raises(OpError, match="bad_transition"):
        w.op("advance_review", {"round": rnd, "to": "closed"})  # anti-Delphi is never skipped
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    assert packets.read_review(w.db.conn, v1, reader=w.gpt)["handle"] == v1
    for r in (w.claude, w.gpt, w.gemini):
        w.revise(rnd, r)
    w.op("advance_review", {"round": rnd, "to": "closed"})
    view = query.get(w.db.conn, c)
    assert v2 not in view["flag_evidence"]["BLIND_REVIEW_COMPLETED"]
    assert view["epistemic_status"] == "validated"  # two clean blind reviews remain


# ── 4: change of rationale ──────────────────────────────────────────────────────────────────

def test_revision_requires_change_reason_and_keeps_history(w):
    c = _claim(w)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    v1 = w.review(rnd, w.claude).handle
    w.review(rnd, w.gpt)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    with pytest.raises(OpError, match="change_reason"):
        w.revise(rnd, w.claude, "undecided")
    with pytest.raises(OpError, match="change_reason"):
        w.revise(rnd, w.claude, rationale="a different argument")
    with pytest.raises(OpError, match="revises must name"):
        w.review(rnd, w.claude, stage="revision", revises="V-99", rationale="a reason given")
    first = w.db.conn.execute("SELECT * FROM reviews WHERE handle=?", (v1,)).fetchone()
    v3 = w.revise(rnd, w.claude, "undecided", rationale="a different argument",
                  change_reason="gpt's framing shows a gap in step 2").handle
    again = w.db.conn.execute("SELECT * FROM reviews WHERE handle=?", (v1,)).fetchone()
    assert dict(first) == dict(again)  # the initial review is immutable
    assert w.db.conn.execute("SELECT revises FROM reviews WHERE handle=?",
                             (v3,)).fetchone()[0] == v1
    from layer9db import metrics
    changes = metrics.verdict_changes(w.db.conn)
    assert changes == [{"review": v3, "round": rnd, "reviewer": w.claude, "family": "anthropic",
                        "from": "support", "to": "undecided",
                        "change_reason": "gpt's framing shows a gap in step 2"}]


# ── 5: release without review ───────────────────────────────────────────────────────────────

def test_release_is_not_a_review(w):
    c = _claim(w)
    r = w.op("release", {"target": c, "level": "internal"})
    view = query.get(w.db.conn, c)
    assert view["release_state"] == "internal"
    assert view["epistemic_status"] == "unchecked"
    assert "HUMAN_REVIEWED" not in view["flags"]
    assert any("without validation" in n for n in r.notes)
    with pytest.raises(OpError, match="override_required"):
        w.op("release", {"target": c, "level": "publication"})
    w.op("release", {"target": c, "level": "publication",
                     "override_reason": "synthetic: preprint draft, flagged as unvalidated"})
    rel = query.get(w.db.conn, c)["releases"]
    assert [x["status_at_release"] for x in rel] == ["unchecked", "unchecked"]
    assert rel[-1]["auth"] == "declared"


def test_human_review_is_a_review_with_a_human_author(w):
    c = _claim(w)
    rnd = run_round(w, c, {w.expert: {}, w.claude: {}})
    view = query.get(w.db.conn, c)
    assert "HUMAN_REVIEWED" in view["flags"]
    assert view["epistemic_status"] == "validated"  # families: human + anthropic
    fam = {r[0] for r in w.db.conn.execute("SELECT family FROM reviews WHERE round=?", (rnd,))}
    assert fam == {"human", "anthropic"}


# ── 10: an LLM declares a human or external review ──────────────────────────────────────────

def test_llm_cannot_declare_human_or_external_review(w):
    c = _claim(w)
    rnd = w.open(c, [w.claude]).handle
    r = w.review(rnd, w.claude, reviewer_kind="human", human_reviewed=True,
                 external_expert="Prof. Synthetic", reviewer=w.expert, independence="enforced")
    assert set(r.stripped) == {"reviewer_kind", "human_reviewed", "external_expert", "reviewer",
                               "independence"}
    row = w.db.conn.execute("SELECT * FROM reviews WHERE handle=?", (r.handle,)).fetchone()
    assert (row["reviewer"], row["reviewer_kind"], row["independence"]) == (
        w.claude, "llm", "declared")
    assert "HUMAN_REVIEWED" not in w.flags(c)
    with pytest.raises(OpError, match="forbidden"):
        w.db.submit("record_external_confirmation",
                    {"target": c, "verdict": "confirm", "expert": "X", "evidence": "mail"},
                    actor=w.human, via=[w.claude])
    with pytest.raises(OpError, match="bad_chain"):
        w.db.submit("submit_review", {"round": rnd, "verdict": "support"}, actor=w.claude)
    with pytest.raises(OpError, match="unsupported"):
        w.db.submit("release", {"target": c, "level": "internal"}, actor=w.human,
                    auth={"level": "verified"})


def test_harness_registration_does_not_fake_enforcement(w):
    # ADR-0002 §2 (supersedes the ADR-0001 test "harness enforces independence"): registering
    # a tool as harness is an organisational declaration, not attested access separation.
    harness = w.op("register_identity", {"kind": "tool", "label": "blind-harness",
                                         "harness": True}).handle
    c = _claim(w)
    rnd = w.open(c, [w.gemini]).handle
    v = w.db.submit("submit_review", {
        "round": rnd, "verdict": "support", "packet_hash": w.packet_hash(rnd),
        "derivation": {"kind": "own"}, "rationale": "isolated context"},
        actor=harness, via=[w.gemini]).handle
    row = w.db.conn.execute("SELECT * FROM reviews WHERE handle=?", (v,)).fetchone()
    assert (row["reviewer"], row["family"], row["independence"]) == (
        w.gemini, "google", "declared")


# ── 11: a premise is lost ───────────────────────────────────────────────────────────────────

def test_lost_assumption_triggers_rereview(w):
    a = w.assumption("synthetic premise P")
    c = w.claim("follows from P", assumptions=[a]).handle
    d = w.claim("follows from c", assumptions=[a]).handle
    w.op("link", {"src": d, "rel": "DERIVED_FROM", "dst": c})
    run_round(w, c, {w.claude: {}, w.gpt: {}})
    assert w.status(c) == "validated"
    w.op("deprecate", {"target": a, "reason": "synthetic: P turned out false"})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "needs_rereview"
    assert any(a in r for r in view["status_reasons"])
    # propagation along DERIVED_FROM
    assert w.status(d) == "needs_rereview"
    assert {c, d} <= set(query.open_items(w.db.conn)["needs_rereview"])


def test_refuted_premise_propagates(w):
    a = w.assumption()
    c = w.claim("premise claim", assumptions=[a]).handle
    d = w.claim("consequence", assumptions=[a]).handle
    w.op("link", {"src": d, "rel": "DERIVED_FROM", "dst": c})
    o = w.op("raise_objection", {"target": c, "kind": "counterexample", "severity": "critical",
                                 "text": "synthetic counterexample"}).handle
    w.db.submit("respond_objection", {"objection": o, "stance": "concede", "reason": "holds"},
                actor=w.human, via=[w.gpt])
    assert w.status(c) == "refuted"
    assert w.status(d) == "needs_rereview"


def test_dismissal_is_administrative(w):
    c = _claim(w)
    o = w.op("raise_objection", {"target": c, "kind": "other", "severity": "major",
                                 "text": "off-topic"}, via=[w.gpt]).handle
    assert w.status(c) == "contested"
    r = w.op("dismiss_objection", {"objection": o, "reason": "concerns a different claim"})
    assert any("administrative" in n for n in r.notes)
    assert w.status(c) == "unchecked"
    assert query.objections(w.db.conn, c)[0]["state"] == "dismissed"


def test_rule_set_is_versioned_and_bound_per_round(w):
    c = _claim(w)
    w.op("set_ruleset", {"version": "rs-3", "params": {"min_families": 3}})
    with pytest.raises(OpError, match="duplicate"):
        w.op("set_ruleset", {"version": "rs-3", "params": {}})
    with pytest.raises(OpError, match="unknown rule parameters"):
        w.op("set_ruleset", {"version": "rs-4", "params": {"majority_wins": True}})
    rnd = run_round(w, c, {w.claude: {}, w.gpt: {}})
    assert w.db.conn.execute("SELECT ruleset FROM rounds WHERE handle=?",
                             (rnd,)).fetchone()[0] == "rs-3"
    assert w.status(c) == "cross_model_checked"


def test_views_render(w):
    c = _claim(w)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    assert w.packet_hash(rnd) in packets.blind_packet_md(w.db.conn, rnd)
    w.review(rnd, w.claude)
    w.review(rnd, w.gpt, "refute", objections=[{"kind": "logical_gap", "severity": "major",
                                                 "text": "step 2 skips a case"}])
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    md = packets.anti_delphi_md(w.db.conn, rnd, reader=w.claude)
    assert "Antwortpflicht" in md and "O-1" in md
    assert "O-1" in packets.objections_md(w.db.conn, c)
    assert "Annahmen" in packets.dependencies_md(w.db.conn, c)
    report = packets.validation_report_md(w.db.conn, c)
    assert "contested" in report and "keine Wahrheitsgarantie" in report
    assert flag_names(0) == []
