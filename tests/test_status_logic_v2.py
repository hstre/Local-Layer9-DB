"""ADR-0007: status logic 2 — the meaning of an objection comes from its kind, not its severity.

Each scenario runs twice: under the historical rule set (rs-2, status_logic 1), where the old
result must stay exactly as it was (replay stability), and under rs-3 (status_logic 2).
"""

from __future__ import annotations

import pytest

from layer9db import query, rules
from layer9db.engine import OpError

from .conftest import World


def _setup(w: World, logic: int) -> str:
    if logic == 2:
        w.op("set_ruleset", {"version": "rs-3", "params": {"status_logic": 2}})
    return w.claim("a synthetic claim about a finite structure",
                   assumptions=[w.assumption()]).handle


def _owed(w: World, rnd: str, who: str) -> list[dict]:
    out = []
    for o in w.db.conn.execute("SELECT * FROM objections WHERE round=? AND raised_by!=? "
                               "ORDER BY seq", (rnd, who)):
        if rules.objection_state(w.db.conn, o["handle"]) != "open":
            continue
        if w.db.conn.execute("SELECT 1 FROM objection_responses WHERE objection=? AND "
                             "responder=?", (o["handle"], who)).fetchone():
            continue
        out.append(dict(o))
    return out


def _scenario(w: World, logic: int, initial: dict, final: dict, stance=None,
              withdraw: tuple = ()) -> str:
    """initial / final: reviewer -> (verdict, extra body). ``stance(objection, who)`` decides
    rebut or concede for owed objections (default: concede)."""
    c = _setup(w, logic)
    rv = [w.claude, w.gpt, w.gemini]
    rnd = w.open(c, rv).handle
    for who in rv:
        verdict, body = initial[who]
        w.review(rnd, who, verdict, **body)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    for who in rv:
        verdict, body = final.get(who, (initial[who][0], {}))
        responses = [{"objection": o["handle"],
                      "stance": (stance(o, who) if stance else "concede"),
                      "reason": f"{who}: re-checked {o['handle']}"}
                     for o in _owed(w, rnd, who)]
        responses += [{"objection": h, "stance": "withdraw", "reason": "my verdict changed"}
                      for h in withdraw if w.db.conn.execute(
                          "SELECT 1 FROM objections WHERE handle=? AND raised_by=?",
                          (h, who)).fetchone()]
        extra = dict(body)
        if verdict != w.db.conn.execute("SELECT verdict FROM reviews WHERE handle=?",
                                        (w.latest(rnd, who),)).fetchone()[0]:
            extra.setdefault("change_reason", f"{who}: synthetic change after cross-examination")
        w.revise(rnd, who, verdict, responses=responses, **extra)
    w.op("advance_review", {"round": rnd, "to": "closed"})
    return c


INSUFF = ("insufficient_evidence", {})
SUPPORT = ("support", {})


def _gap(sev):
    return {"objections": [{"kind": "evidence_gap", "severity": sev,
                            "text": "the composition of the urn is not given"}]}


def _cex(text="n = 2 satisfies every assumption and violates the claim", sev="critical"):
    return {"counterexamples": [{"text": text, "severity": sev}]}


# ── 1 / 2: unanimous insufficient information with a critical evidence gap ────────────────────

@pytest.mark.parametrize("logic,expected", [(1, "contested"), (2, "open_insufficient_evidence")])
def test_1_open_critical_evidence_gap_with_unanimous_insufficiency(w, logic, expected):
    c = _scenario(w, logic,
                  {w.claude: ("insufficient_evidence", _gap("critical")),
                   w.gpt: INSUFF, w.gemini: INSUFF}, {},
                  stance=lambda o, who: "rebut")
    assert w.status(c) == expected


@pytest.mark.parametrize("logic,expected", [(1, "refuted"), (2, "open_insufficient_evidence")])
def test_2_sustained_critical_evidence_gap_never_refutes(w, logic, expected):
    c = _scenario(w, logic,
                  {w.claude: ("insufficient_evidence", _gap("critical")),
                   w.gpt: INSUFF, w.gemini: INSUFF}, {})
    assert w.status(c) == expected


# ── 3: unanimous agreement does not undo a confirmed counterexample ──────────────────────────

@pytest.mark.parametrize("logic", [1, 2])
def test_3_confirmed_counterexample_beats_unanimous_support(w, logic):
    c = _scenario(w, logic,
                  {w.claude: ("refute", _cex()), w.gpt: SUPPORT, w.gemini: SUPPORT},
                  {w.claude: SUPPORT, w.gpt: SUPPORT, w.gemini: SUPPORT})
    assert w.status(c) == "refuted"
    if logic == 2:
        assert "VERDICT_OBJECTION_CONFLICT" in w.flags(c)


# ── 4: a flawed proof of a true statement does not refute the statement ──────────────────────

@pytest.mark.parametrize("logic,expected", [(1, "refuted"), (2, "validated")])
def test_4_flawed_proof_of_true_statement(w, logic, expected):
    gap = {"objections": [{"kind": "logical_gap", "severity": "critical",
                           "text": "the proof in the material assumes what it proves"}]}
    c = _scenario(w, logic, {w.claude: ("support", gap), w.gpt: SUPPORT, w.gemini: SUPPORT}, {})
    assert w.status(c) == expected
    if logic == 2:
        reasons = " ".join(query.get(w.db.conn, c)["status_reasons"])
        assert "failed derivation path" in reasons


# ── 5: right conclusion from inadmissible assumptions: that derivation does not count ────────

def test_5_right_conclusion_from_inadmissible_assumptions(w):
    c = _setup(w, 2)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    w.review(rnd, w.claude, "support")
    v_gpt = w.review(rnd, w.gpt, "support").handles[0]
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    w.db.submit("raise_objection", {
        "target": c, "round": rnd, "kind": "logical_gap", "severity": "major",
        "against": v_gpt, "text": "the derivation uses an assumption the claim does not make"},
        actor=w.human, via=[w.claude])
    for who in (w.claude, w.gpt):
        w.revise(rnd, who, "support", responses=[
            {"objection": o["handle"], "stance": "concede", "reason": "the assumption is not "
             "admissible; the conclusion may still hold"} for o in _owed(w, rnd, who)])
    w.op("advance_review", {"round": rnd, "to": "closed"})
    status = w.status(c)
    assert status not in ("refuted", "validated")
    assert status == "provisionally_supported"       # one remaining derivation line


def test_5b_against_must_name_a_review_of_the_claim(w):
    c = _setup(w, 2)
    other = w.claim("another synthetic claim", assumptions=[w.assumption("x")]).handle
    rnd = w.open(other, [w.claude, w.gpt]).handle
    v = w.review(rnd, w.claude, "support").handles[0]
    with pytest.raises(OpError, match="against"):
        w.db.submit("raise_objection", {"target": c, "kind": "logical_gap", "severity": "major",
                                        "against": v, "text": "synthetic"},
                    actor=w.human, via=[w.gpt])


# ── 6: counterexample outside the claim's scope ──────────────────────────────────────────────

def test_6_out_of_scope_counterexample_rebutted_and_withdrawn(w):
    cex = _cex("n = 0, but the claim is stated for n >= 1 only")
    c = _scenario(w, 2, {w.claude: ("refute", cex), w.gpt: SUPPORT, w.gemini: SUPPORT},
                  {w.claude: SUPPORT}, stance=lambda o, who: "rebut",
                  withdraw=("O-1",))
    assert w.status(c) == "validated"


def test_6b_out_of_scope_counterexample_kept_alive_is_not_a_refutation(w):
    cex = _cex("n = 0, but the claim is stated for n >= 1 only")
    c = _scenario(w, 2, {w.claude: ("refute", cex), w.gpt: SUPPORT, w.gemini: SUPPORT},
                  {w.claude: SUPPORT}, stance=lambda o, who: "rebut")
    assert w.status(c) == "contested"
    assert "VERDICT_OBJECTION_CONFLICT" in w.flags(c)


# ── 7: technical failure of a reviewer ───────────────────────────────────────────────────────

def _bot(w):
    return w.db.submit("register_identity", {"kind": "tool", "label": "automation",
                                             "automation": True}, actor=w.human).handle


def test_7_technical_failure_is_no_position(w):
    c = _setup(w, 2)
    rv = [w.claude, w.gpt, w.gemini]
    rnd = w.open(c, rv).handle
    w.review(rnd, w.claude, "support")
    w.review(rnd, w.gpt, "support")
    bot = _bot(w)
    with pytest.raises(OpError, match="reviews_outstanding"):
        w.db.submit("auto_advance", {"round": rnd, "to": "anti_delphi"}, actor=bot)
    w.db.submit("report_review_failure", {"round": rnd, "reviewer": w.gemini,
                                          "reason": "provider returned an empty answer twice"},
                actor=bot)
    w.db.submit("auto_advance", {"round": rnd, "to": "anti_delphi"}, actor=bot)
    for who in (w.claude, w.gpt):
        w.revise(rnd, who, "support")
    w.db.submit("auto_advance", {"round": rnd, "to": "closed"}, actor=bot)
    assert w.status(c) == "incomplete_review"
    assert not w.db.conn.execute("SELECT 1 FROM reviews WHERE reviewer=?",
                                 (w.gemini,)).fetchone()


def test_7b_failure_reporting_needs_status_logic_2_and_a_missing_review(w):
    c = _setup(w, 1)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    bot = _bot(w)
    with pytest.raises(OpError, match="status_logic"):
        w.db.submit("report_review_failure", {"round": rnd, "reviewer": w.gpt,
                                              "reason": "synthetic"}, actor=bot)


def test_7c_an_llm_cannot_report_a_failure(w):
    c = _setup(w, 2)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    with pytest.raises(OpError):
        w.db.submit("report_review_failure", {"round": rnd, "reviewer": w.gpt,
                                              "reason": "synthetic"}, actor=w.human,
                    via=[w.claude])


# ── 8: final verdicts contradict objections that are still alive ─────────────────────────────

def test_8_conflict_between_final_verdicts_and_live_objection(w):
    c = _scenario(w, 2, {w.claude: ("refute", _cex()), w.gpt: SUPPORT, w.gemini: SUPPORT},
                  {w.claude: SUPPORT}, stance=lambda o, who: "rebut")
    assert "VERDICT_OBJECTION_CONFLICT" in w.flags(c)
    reasons = " ".join(query.get(w.db.conn, c)["status_reasons"])
    assert "final verdicts and objections disagree" in reasons


def test_8b_unanimous_refute_without_confirmed_counterexample_is_flagged(w):
    other = {"objections": [{"kind": "other", "severity": "major",
                             "text": "synthetic: I believe it fails"}]}
    c = _scenario(w, 2, {w.claude: ("refute", other), w.gpt: ("refute", other),
                         w.gemini: ("refute", other)}, {}, stance=lambda o, who: "rebut")
    assert w.status(c) == "contested"
    assert "VERDICT_OBJECTION_CONFLICT" in w.flags(c)


# ── 9: information gap and a valid counterexample at the same time ───────────────────────────

def test_9_counterexample_takes_precedence_over_information_gap(w):
    both = {"objections": _gap("major")["objections"], **_cex()}
    c = _scenario(w, 2, {w.claude: ("refute", both), w.gpt: INSUFF, w.gemini: INSUFF},
                  {w.gpt: ("refute", {}), w.gemini: ("refute", {})})
    assert w.status(c) == "refuted"


# ── versioning ───────────────────────────────────────────────────────────────────────────────

def test_rule_set_hash_of_rs2_is_unchanged():
    """rs-2's parameters (and so every journaled packet hash) must not change."""
    assert "status_logic" not in rules.DEFAULT_PARAMS
    assert rules.ruleset_hash(rules.DEFAULT_PARAMS) == rules.ruleset_hash(
        rules.validate_params({}))


def test_status_logic_2_survives_rebuild(w):
    c = _scenario(w, 2, {w.claude: ("insufficient_evidence", _gap("critical")),
                         w.gpt: INSUFF, w.gemini: INSUFF}, {})
    before = w.status(c), w.flags(c)
    w.db.rebuild()
    assert (w.status(c), w.flags(c)) == before


def test_4b_claim_that_a_proof_is_valid_is_refuted_by_the_confirmed_gap(w):
    """When every reviewer refutes and the gap aimed at the claim itself is confirmed, the gap is
    the counterproof (a claim *about* a proof). Contrast with test 4 (finals support)."""
    gap = {"objections": [{"kind": "logical_gap", "severity": "critical",
                           "text": "the induction step assumes the statement for all n"}]}
    c = _scenario(w, 2, {w.claude: ("refute", gap), w.gpt: ("refute", gap),
                         w.gemini: ("refute", gap)}, {})
    assert w.status(c) == "refuted"
    assert "VERDICT_OBJECTION_CONFLICT" not in w.flags(c)


# ── ADR-0008 §2: one information state per anti-Delphi pass ─────────────────────────────────

def _new_reason(who):
    return {"objections": [{"kind": "other", "severity": "major",
                            "text": f"{who}: on re-reading, the claim's case n = 1 fails"}],
            "change_reason": f"{who}: re-examined the base case"}


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (1, 0, 2)])
def test_revisions_of_one_pass_are_checked_against_the_same_state(w, order):
    c = _setup(w, 2)
    rv = [w.claude, w.gpt, w.gemini]
    rnd = w.open(c, rv).handle
    for who in rv:
        w.review(rnd, who, "support")
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    # two reviewers switch to refute with a new reason, one keeps support: in any order every
    # revision of this pass is accepted, none has to answer an objection it could not see
    plan = {w.claude: ("support", {}), w.gpt: ("refute", _new_reason("gpt")),
            w.gemini: ("refute", _new_reason("gemini"))}
    for i in order:
        who = rv[i]
        verdict, extra = plan[who]
        w.revise(rnd, who, verdict, responses=[], **extra)
    # the next pass must answer them
    with pytest.raises(OpError) as e:
        w.revise(rnd, w.claude, "support", responses=[])
    assert e.value.code == "response_required"
    owed = _owed(w, rnd, w.claude)
    assert len(owed) == 2
    w.revise(rnd, w.claude, "support", responses=[
        {"objection": o["handle"], "stance": "rebut", "reason": "n = 1 satisfies the claim"}
        for o in owed])


def test_status_logic_1_keeps_the_old_order_dependent_check(w):
    c = _setup(w, 1)
    rv = [w.claude, w.gpt, w.gemini]
    rnd = w.open(c, rv).handle
    for who in rv:
        w.review(rnd, who, "support")
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    w.revise(rnd, w.gpt, "refute", responses=[], **_new_reason("gpt"))
    with pytest.raises(OpError) as e:
        w.revise(rnd, w.claude, "support", responses=[])
    assert e.value.code == "response_required"
