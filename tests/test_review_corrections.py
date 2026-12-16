"""Regression tests for the independent review of e9d856c (ADR-0002). Synthetic data only.

F-1  validation without substantive justification
F-2  blind review leaked through regular reads; disclosure after a single review
F-3  claim identity ignored assumptions
plus §4 (substantive anti-Delphi) and §5 (claimed < documented < verified < reproduced).

These tests use only ``Layer9.submit`` and the read API, so they can also be run against the
old engine to show that they fail there (docs/findings/regression_on_e9d856c.out).
"""

from __future__ import annotations

import pytest

from layer9db import OpError, metrics, packets, query

from .conftest import run_round

SHA = "ab" * 32


def _claim(w, text="x = x + 1", premise="x > 0"):
    return w.claim(text, assumptions=[w.assumption(premise)]).handle


def _levels(w, c):
    return query.get(w.db.conn, c)["evidence_levels"]


# ═══ F-1: justification and documented derivation ═══════════════════════════════════════════

def test_f1_original_reproduction_is_refused(w):
    """The reviewer's case: x = x + 1 with x > 0, two families, empty rationale, kind=own."""
    c = _claim(w)
    rnd = w.open(c, [w.claude, w.gpt]).handle
    for llm in (w.claude, w.gpt):
        with pytest.raises(OpError, match="missing_justification"):
            w.review(rnd, llm, rationale="", derivation={"kind": "own"})
    assert w.status(c) == "in_review"


@pytest.mark.parametrize("rationale,code", [
    ("", "missing_justification"),
    ("   \n\t ", "missing_justification"),
    ("stimmt", "bare_justification"),
    ("Stimmt.", "bare_justification"),
    ("LGTM!", "bare_justification"),
    ("support", "bare_justification"),
])
def test_f1_rationale_must_be_a_justification(w, rationale, code):
    c = _claim(w)
    rnd = w.open(c, [w.claude]).handle
    with pytest.raises(OpError, match=code):
        w.review(rnd, w.claude, rationale=rationale)


def test_f1_short_but_real_reason_is_not_rejected_by_length(w):
    # no minimum length: a terse substantive reason passes; its weight comes from the work product
    c = _claim(w)
    rnd = w.open(c, [w.claude]).handle
    assert w.review(rnd, w.claude, rationale="0 = 1 follows").handle


def test_f1_claimed_own_derivation_does_not_validate(w):
    c = _claim(w, "synthetic claimed-only claim")
    r = run_round(w, c, {w.claude: {"derivation": {"kind": "own"}},
                         w.gpt: {"derivation": {"kind": "own"}}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "cross_model_checked"
    assert "INDEPENDENT_DERIVATION" not in view["flags"]
    assert view["evidence_levels"]["INDEPENDENT_DERIVATION"] == "claimed"
    assert any("claimed derivation does not count" in x for x in view["status_reasons"])
    levels = {x[0] for x in w.db.conn.execute(
        "SELECT derivation_level FROM reviews WHERE round=? AND stage='initial'", (r,))}
    assert levels == {"claimed"}


def test_f1_derivation_steps_must_not_be_bare(w):
    c = _claim(w)
    rnd = w.open(c, [w.claude]).handle
    with pytest.raises(OpError, match="bare_justification"):
        w.review(rnd, w.claude, derivation={"kind": "own", "steps": ["ok"]})
    with pytest.raises(OpError, match="artifact needs uri and a sha256"):
        w.review(rnd, w.claude, derivation={"kind": "own", "artifact": {"uri": "x"}})
    v = w.review(rnd, w.claude, derivation={"kind": "own", "artifact": {
        "uri": "synthetic/proof.pdf", "sha256": SHA}}).handle
    assert w.db.conn.execute("SELECT derivation_level FROM reviews WHERE handle=?",
                             (v,)).fetchone()[0] == "documented"


def test_f1_two_families_with_identical_documented_argument_are_one_line(w):
    c = _claim(w, "synthetic copied argument")
    steps = {"kind": "own", "steps": ["Assume x > 0.", "Then the statement follows."]}
    run_round(w, c, {w.claude: {"derivation": steps}, w.gpt: {"derivation": steps}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "cross_model_checked"
    assert "SHARED_DEPENDENCY" in view["flags"]
    assert any("independent derivation lines" in x for x in view["status_reasons"])


def test_f1_two_families_adopting_the_same_argument_are_one_line(w):
    c = _claim(w, "synthetic adopted argument")
    r1 = run_round(w, c, {w.gemini: {}})
    origin = w.latest(r1, w.gemini)
    adopted = {"kind": "adopted", "from": origin}
    run_round(w, c, {w.claude: {"derivation": adopted}, w.gpt: {"derivation": adopted}})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "cross_model_checked"
    assert "SHARED_DEPENDENCY" in view["flags"]


# ═══ §4: substantive anti-Delphi ════════════════════════════════════════════════════════════

def _disclosed(w):
    c = _claim(w, "synthetic anti-delphi claim")
    rnd = w.open(c, [w.claude, w.gpt]).handle
    v_claude = w.review(rnd, w.claude).handle
    w.review(rnd, w.gpt)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    return c, rnd, v_claude


def test_unchanged_agreement_without_cross_examination_is_refused(w):
    c, rnd, _ = _disclosed(w)
    with pytest.raises(OpError, match="cross_examination_required"):
        w.revise(rnd, w.gpt, cross_examination=None)


def test_cross_examination_must_cover_every_other_review_and_every_field(w):
    c, rnd, v_claude = _disclosed(w)
    cx = w.cross_examination(rnd, w.gpt)
    with pytest.raises(OpError, match="every other initial review"):
        w.revise(rnd, w.gpt, cross_examination={**cx, "examined": []})
    with pytest.raises(OpError, match="missing: common_failure_modes"):
        w.revise(rnd, w.gpt, cross_examination={
            k: v for k, v in cx.items() if k != "common_failure_modes"})
    with pytest.raises(OpError, match="weaknesses_sought must list"):
        w.revise(rnd, w.gpt, cross_examination={**cx, "weaknesses_sought": []})
    with pytest.raises(OpError, match="bare_justification"):
        w.revise(rnd, w.gpt, cross_examination={**cx, "verdict_reason": "passt"})
    with pytest.raises(OpError, match="bare_justification"):
        w.revise(rnd, w.gpt, cross_examination={**cx, "examined": [
            {"review": v_claude, "finding": "holds", "note": "ok"}]})
    # finding no error is allowed, if the check is documented
    assert w.revise(rnd, w.gpt).handle


def test_anti_delphi_level_needs_every_reviewer(w):
    c, rnd, _ = _disclosed(w)
    w.revise(rnd, w.gpt)
    r = w.op("advance_review", {"round": rnd, "to": "closed"})
    assert any("did not revise" in n for n in r.notes)
    view = query.get(w.db.conn, c)
    assert view["evidence_levels"]["ANTI_DELPHI_COMPLETED"] == "claimed"
    assert "ANTI_DELPHI_COMPLETED" not in view["flags"]
    assert view["epistemic_status"] != "validated"


# ═══ §5: evidence levels ═══════════════════════════════════════════════════════════════════

def test_derivation_levels_documented_verified_reproduced(w):
    c = _claim(w, "synthetic level claim")
    rnd = w.open(c, [w.claude, w.gpt]).handle
    w.review(rnd, w.claude)
    w.review(rnd, w.gpt, derivation={"kind": "none"}, basis=[])
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    assert _levels(w, c)["INDEPENDENT_DERIVATION"] == "documented"
    w.revise(rnd, w.gpt)        # examines claude's derivation: holds
    assert _levels(w, c)["INDEPENDENT_DERIVATION"] == "verified"
    w.revise(rnd, w.claude)
    w.op("advance_review", {"round": rnd, "to": "closed"})
    assert w.status(c) == "cross_model_checked"  # one documented line only
    # a second line by reviewers without prior involvement (gemini is new; claude is not)
    run_round(w, c, {w.llm("anthropic"): {}, w.gemini: {}})
    assert _levels(w, c)["INDEPENDENT_DERIVATION"] == "reproduced"
    assert w.status(c) == "validated"


def test_computation_levels(w):
    c = _claim(w, "synthetic computation claim")
    rnd = w.open(c, [w.claude, w.gpt, w.gemini]).handle
    v0 = w.review(rnd, w.claude, computation={"work": {"steps": ["evaluate f at 3: 7"]},
                                              "result": "7"}).handle
    w.review(rnd, w.gpt)
    w.review(rnd, w.gemini)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    w.revise(rnd, w.gpt, computation={"reproduces": v0, "matches": True})
    assert _levels(w, c)["COMPUTATION_REPRODUCED"] == "claimed"
    assert "COMPUTATION_REPRODUCED" not in w.flags(c)
    w.revise(rnd, w.gemini, computation={"reproduces": v0, "matches": True,
                                         "work": {"steps": ["own evaluation of f at 3 gives 7"]}})
    assert _levels(w, c)["COMPUTATION_REPRODUCED"] == "reproduced"
    assert "COMPUTATION_REPRODUCED" in w.flags(c)


def test_human_review_and_external_confirmation_levels(w):
    c = _claim(w, "synthetic human claim")
    rnd = w.open(c, [w.expert, w.claude]).handle
    w.review(rnd, w.expert, derivation={"kind": "none"})
    assert _levels(w, c)["HUMAN_REVIEWED"] == "none"  # sealed: does not exist yet
    w.review(rnd, w.claude)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    assert _levels(w, c)["HUMAN_REVIEWED"] == "claimed"
    assert "HUMAN_REVIEWED" not in w.flags(c)
    w.revise(rnd, w.expert)  # a documented cross-examination is a work product
    assert _levels(w, c)["HUMAN_REVIEWED"] == "documented"

    w.op("record_external_confirmation", {"target": c, "verdict": "confirm",
                                          "expert": "synthetic expert", "evidence": "phone call"})
    assert _levels(w, c)["EXTERNAL_EXPERT_CONFIRMED"] == "claimed"
    assert "EXTERNAL_EXPERT_CONFIRMED" not in w.flags(c)
    assert metrics.error_rate(w.db.conn)["value"] is None  # a claimed judgement is no reference
    w.op("record_external_confirmation", {
        "target": c, "verdict": "confirm", "expert": "synthetic expert",
        "evidence": {"ref": "synthetic/statement.pdf", "sha256": SHA}})
    assert _levels(w, c)["EXTERNAL_EXPERT_CONFIRMED"] == "documented"
    assert "EXTERNAL_EXPERT_CONFIRMED" in w.flags(c)


# ═══ F-2: blind review ═════════════════════════════════════════════════════════════════════

def _sealed_counterexample(w):
    c = _claim(w, "synthetic sealed claim")
    rnd = w.open(c, [w.claude, w.gpt]).handle
    r = w.review(rnd, w.claude, "refute",
                 counterexamples=[{"text": "SECRET synthetic counterexample"}])
    o = [h for h in r.handles if h.startswith("O-")][0]
    return c, rnd, r.handle, o


def test_f2_original_reproduction_nothing_leaks(w):
    c, rnd, v, o = _sealed_counterexample(w)
    conn = w.db.conn
    view = query.get(conn, c)
    assert view["objections"] == []                          # no text, author, severity, round
    assert view["epistemic_status"] == "in_review"           # no derived status change
    assert "OPEN_OBJECTION" not in view["flags"]
    assert "LLM_REVIEWED" not in view["flags"]
    assert all("O-" not in x for x in view["status_reasons"])
    assert query.get(conn, c, reader=w.gpt)["objections"] == []
    assert query.get(conn, c, reader=w.claude)["objections"][0]["handle"] == o  # own: visible
    assert o not in query.open_items(conn)["open_objections"]
    assert "SECRET" not in packets.objections_md(conn, c)
    assert "SECRET" not in packets.validation_report_md(conn, c)
    assert query.search(conn, "SECRET") == []
    assert metrics.objection_outcomes(conn) == {}
    assert metrics.contributions(conn)["reviews_by_family"] == {}
    hist = [r[0] for r in conn.execute(
        "SELECT new FROM status_history WHERE handle=? AND field='epistemic_status'", (c,))]
    assert "contested" not in hist
    with pytest.raises(packets.BlindViolation):
        packets.read_review(conn, v, reader=w.gpt)
    # after regular disclosure everything is visible
    w.review(rnd, w.gpt)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    assert query.get(conn, c)["objections"][0]["text"] == "SECRET synthetic counterexample"
    assert w.status(c) == "contested"


def test_f2_disclosure_after_single_review_is_refused(w):
    c, rnd, _, _ = _sealed_counterexample(w)
    with pytest.raises(OpError, match="reviews_outstanding.*I-3"):
        w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    # dropout rule 'abort' (default): premature disclosure is not available
    with pytest.raises(OpError, match="dropout rule 'abort'"):
        w.op("advance_review", {"round": rnd, "to": "anti_delphi", "premature": True,
                                "reason": "gpt unavailable"})
    w.op("abort_review", {"round": rnd, "reason": "synthetic: gpt unavailable"})
    view = query.get(w.db.conn, c)
    assert view["objections"] == []           # aborted before disclosure: stays sealed
    assert view["epistemic_status"] == "unchecked"
    assert view["review_rounds"][0]["aborted_reason"] == "synthetic: gpt unavailable"


def test_f2_premature_disclosure_is_documented_and_not_a_complete_blind_review(w):
    c = _claim(w, "synthetic premature claim")
    rnd = w.open(c, [w.claude, w.gpt, w.gemini], min_reviews=2,
                 dropout_rule="premature_disclosure").handle
    w.review(rnd, w.claude)
    with pytest.raises(OpError, match="only 1 of the required 2"):
        w.op("advance_review", {"round": rnd, "to": "anti_delphi", "premature": True,
                                "reason": "synthetic"})
    w.review(rnd, w.gpt)
    r = w.op("advance_review", {"round": rnd, "to": "anti_delphi", "premature": True,
                                "reason": "synthetic: gemini did not answer"})
    assert any("does not count as a completed blind review" in n for n in r.notes)
    w.revise(rnd, w.claude)
    w.revise(rnd, w.gpt)
    w.op("advance_review", {"round": rnd, "to": "closed"})
    view = query.get(w.db.conn, c)
    assert view["evidence_levels"]["BLIND_REVIEW_COMPLETED"] == "claimed"
    assert "BLIND_REVIEW_COMPLETED" not in view["flags"]
    assert view["epistemic_status"] == "cross_model_checked"
    assert view["review_rounds"][0]["premature_reason"].startswith("synthetic")


def test_f2_round_configuration_is_binding(w):
    c = _claim(w, "synthetic config claim")
    with pytest.raises(OpError, match="required families not covered.*google"):
        w.open(c, [w.claude, w.gpt], required_families=["anthropic", "google"])
    with pytest.raises(OpError, match="reviewers must not repeat"):
        w.open(c, [w.claude, w.claude])
    with pytest.raises(OpError, match="missing_field"):
        w.op("open_review", {"target": c})
    rnd = w.open(c, [w.claude, w.gpt]).handle
    with pytest.raises(OpError, match="not_planned"):
        w.review(rnd, w.gemini)
    cfg = packets.round_overview(w.db.conn, rnd)["config"]
    assert cfg["reviewers"] == [w.claude, w.gpt]
    assert cfg["families"] == {w.claude: "anthropic", w.gpt: "openai"}
    assert cfg["packet_hash"] == w.packet_hash(rnd) and cfg["dropout_rule"] == "abort"


def test_f2_independence_levels(w):
    c = _claim(w, "synthetic independence claim")
    rnd = w.open(c, [w.claude, w.gpt]).handle
    v1 = w.review(rnd, w.claude, independence_statement=None).handle
    v2 = w.review(rnd, w.gpt, prior_exposure="saw the earlier chat").handle
    ind = dict(w.db.conn.execute("SELECT handle, independence FROM reviews").fetchall())
    assert (ind[v1], ind[v2]) == ("unknown", "contaminated")
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    w.revise(rnd, w.claude)
    w.revise(rnd, w.gpt)
    w.op("advance_review", {"round": rnd, "to": "closed"})
    view = query.get(w.db.conn, c)
    assert view["evidence_levels"]["BLIND_REVIEW_COMPLETED"] == "claimed"
    assert view["epistemic_status"] != "validated"
    assert "enforced" not in {r[0] for r in w.db.conn.execute("SELECT independence FROM reviews")}


# ═══ F-3: claim identity ═══════════════════════════════════════════════════════════════════

def test_f3_original_reproduction_different_premises_are_different_claims(w):
    a = w.claim("f(x) is positive", assumptions=[w.assumption("x > 0")])
    b = w.claim("f(x) is positive", assumptions=[w.assumption("x < 0")])
    assert a.handle != b.handle
    va, vb = query.get(w.db.conn, a.handle), query.get(w.db.conn, b.handle)
    assert va["claim_id"] != vb["claim_id"]
    assert va["proposition_id"] == vb["proposition_id"]
    assert vb["same_proposition"] == [a.handle]
    assert any("same proposition under different premises" in n for n in b.notes)
    assert va["assumptions"] != vb["assumptions"]


def test_f3_identical_statement_and_premises_is_a_co_assertion(w):
    p = w.assumption("x > 0")
    a = w.claim("f(x) is positive", assumptions=[p])
    # ADR-0003 (F-4): only typography is normalised; case is significant ("X" ≠ "x")
    b = w.claim("f(x)  is  positive", assumptions=[{"new": "x>0"}])
    assert b.handle == a.handle
    assert any("co-assertion" in n for n in b.notes)


def test_f3_contradictory_premises_stay_separate(w):
    a = w.claim("g is bounded", assumptions=[w.assumption("x > 0")]).handle
    b = w.claim("g is bounded", assumptions=[w.assumption("not x > 0")]).handle
    assert a != b
    # they share no premise: not a contradiction but an assumption mismatch (Annex F.3)
    with pytest.raises(OpError, match="assumption_mismatch"):
        w.op("challenge", {"target": a, "against": b, "reason": "r"})


def test_f3_order_and_duplicates_of_premises_do_not_matter(w):
    p, q = w.assumption("p holds"), w.assumption("q holds")
    a = w.claim("h is smooth", assumptions=[p, q]).handle
    assert w.claim("h is smooth", assumptions=[q, p]).handle == a
    assert w.claim("h is smooth", assumptions=[q, p, q]).handle == a
    assert w.claim("h is smooth", assumptions=[{"new": "q  holds"}, p]).handle == a


def test_f3_additional_restriction_is_a_separate_claim(w):
    p = w.assumption("x > 0")
    a = w.claim("k converges", assumptions=[p]).handle
    b = w.claim("k converges", assumptions=[p], scope={"x": "< 1"}).handle
    c = w.claim("k converges", assumptions=[p, w.assumption("x is rational")]).handle
    assert len({a, b, c}) == 3
    props = {query.get(w.db.conn, h)["proposition_id"] for h in (a, b, c)}
    assert len(props) == 1


def test_f3_different_approximations_and_definitions(w):
    p = w.assumption("small oscillations")
    a = w.claim("the period is independent of amplitude", assumptions=[p],
                conditions={"model": "pendulum", "approximation": "small-angle"}).handle
    b = w.claim("the period is independent of amplitude", assumptions=[p],
                conditions={"model": "pendulum", "approximation": "harmonic, second order"}
                ).handle
    assert a != b
    assert query.get(w.db.conn, a)["same_proposition"] == [b]
    k1 = w.op("create", {"type": "concept", "label": "period",
                         "definition": "time between two zero crossings"}).handle
    k2 = w.op("create", {"type": "concept", "label": "period (full)",
                         "definition": "time of a full cycle"}).handle
    d1 = w.claim("the period is independent of amplitude", assumptions=[p],
                 definitions=[k1]).handle
    d2 = w.claim("the period is independent of amplitude", assumptions=[p],
                 definitions=[k2]).handle
    assert len({a, b, d1, d2}) == 4


def test_f3_changing_a_premise_needs_a_new_version(w):
    p = w.assumption("x > 0")
    c = w.claim("m is monotone", assumptions=[p]).handle
    run_round(w, c, {w.claude: {}, w.gpt: {}})
    assert w.status(c) == "validated"
    q = w.assumption("x > 1")
    with pytest.raises(OpError, match="premise_change"):
        w.op("link", {"src": c, "rel": "DEPENDS_ON", "dst": q})
    dep = [lk["handle"] for lk in query.links_of(w.db.conn, c) if lk["rel"] == "DEPENDS_ON"][0]
    with pytest.raises(OpError, match="premise_change"):
        w.op("unlink", {"target": dep, "reason": "drop it"})
    v2 = w.op("refine", {"target": c, "statement": "m is monotone", "category": "MODEL",
                         "modality": "hypothesis", "assumptions": [q]}).handle
    assert v2 != c
    assert w.status(v2) == "unchecked"           # no validation is carried over
    assert w.status(c) == "validated"            # valid only under its own premises
    w.op("deprecate", {"target": p, "reason": "synthetic: premise withdrawn"})
    assert w.status(c) == "needs_rereview"


# ═══ deterministic rebuild including the new evidence levels ═══════════════════════════════

def test_rebuild_reproduces_levels_sealed_and_aborted_rounds(w):
    c = _claim(w, "synthetic rebuild claim")
    run_round(w, c, {w.claude: {}, w.gpt: {"derivation": {"kind": "own"}}})
    rnd = w.open(c, [w.claude, w.gemini]).handle
    w.review(rnd, w.claude, "refute", counterexamples=[{"text": "sealed synthetic case"}])
    d = _claim(w, "synthetic aborted claim")
    r2 = w.open(d, [w.gpt, w.gemini]).handle
    w.review(r2, w.gpt)
    w.op("abort_review", {"round": r2, "reason": "synthetic dropout"})
    w.op("record_external_confirmation", {"target": d, "verdict": "confirm", "expert": "e",
                                          "evidence": {"ref": "synthetic", "sha256": SHA}})

    def snap():
        out = {}
        for t in ("nodes", "rounds", "reviews", "objections", "status_history", "rulesets"):
            out[t] = [dict(r) for r in w.db.conn.execute(f"SELECT * FROM {t} ORDER BY rowid")]
        return out

    before = snap()
    assert query.get(w.db.conn, c)["objections"] == []
    w.db.rebuild()
    assert snap() == before
    w.db.verify()
