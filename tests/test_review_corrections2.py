"""Regression tests for the second review round (ADR-0003, findings F-4 and F-5).

All data is synthetic. Each test states the requirement it checks; the reproductions of the
original findings are in ``docs/findings/repro_8cb1416.py``.
"""

from __future__ import annotations

import json

import pytest

from layer9db import Layer9, OpError, engine, metrics, packets, query
from layer9db.canonical import spl_compat_id
from layer9db.journal import Journal, seal_record

from .conftest import make_clock

# ── F-4: claim identity must not destroy scientific distinctions ───────────────────────────────

DISTINCT = [
    ("1 mW = 0.001 W", "1 MW = 0.001 W"),            # milli vs mega
    ("the mass is 2 m", "the mass is 2 M"),          # metre vs molar
    ("p < 0.05 for the effect", "P < 0.05 for the effect"),  # p-value vs pressure/probability
    ("G = 6.674e-11 in SI units", "g = 6.674e-11 in SI units"),  # gravitational const vs accel.
    ("Co binds to the site", "CO binds to the site"),  # cobalt vs carbon monoxide
    ("f(x) is continuous", "f(y) is continuous"),    # different argument
    ("x₁ > 0", "x₂ > 0"),                            # different index
    ("a_{ij} = a_{ji}", "a_{ii} = a_{ji}"),          # different index
    ("x^2 > 0", "x_2 > 0"),                          # power vs index
    ("x² > 0", "x2 > 0"),                            # superscript is not folded (no NFKC)
    ("the bound holds (for n > 2)", "the bound holds"),  # parentheses carry meaning
    ("a - b > 0", "a-b > 0"),                        # hyphen spacing: conservative, kept apart
]


@pytest.mark.parametrize("first,second", DISTINCT)
def test_f4_scientifically_different_statements_are_different_claims(w, first, second):
    a = w.claim(first, assumptions=[w.assumption()]).handle
    r = w.claim(second, assumptions=[w.assumption()])
    assert r.handle != a
    assert not any("co-assertion" in n for n in r.notes)


def test_f4_original_reproduction(w):
    """The reviewer's cases: mW/MW and x/X were merged into one claim, x>0/X>0 into one
    assumption."""
    p = w.assumption("SI units")
    assert w.claim("1 mW = 0.001 W", assumptions=[p]).handle != \
        w.claim("1 MW = 0.001 W", assumptions=[p]).handle
    assert w.claim("x > 0", assumptions=[p]).handle != w.claim("X > 0", assumptions=[p]).handle
    assert w.assumption("x > 0") != w.assumption("X > 0")


def test_f4_case_only_difference_is_reported_as_possible_duplicate_but_not_merged(w):
    p = w.assumption()
    a = w.claim("Co binds to the site", assumptions=[p]).handle
    r = w.claim("CO binds to the site", assumptions=[p])
    assert r.handle != a
    assert any("possible duplicate of " + a in n and "NOT merged" in n for n in r.notes)
    assert query.get(w.db.conn, r.handle)["possible_duplicates"] == [a]
    # the hint is symmetric in the view, and it is only a hint: no shared status, no link
    assert query.get(w.db.conn, a)["possible_duplicates"] == [r.handle]
    for h in (a, r.handle):
        assert {lk["rel"] for lk in query.get(w.db.conn, h)["links"]} == {"DEPENDS_ON"}


def test_f4_assumptions_with_meaningful_capitalisation_stay_separate(w):
    lo, hi = w.assumption("x > 0"), w.assumption("X > 0")
    assert lo != hi
    a = w.claim("h is smooth", assumptions=[lo]).handle
    b = w.claim("h is smooth", assumptions=[hi]).handle
    c = w.claim("h is smooth", assumptions=[{"new": "X > 0"}]).handle
    assert a != b and c == b
    # same proposition, different premises: registered separately and said so
    assert query.get(w.db.conn, a)["same_proposition"] == [b]


def test_f4_definitions_and_scope_keep_case(w):
    t_lo = w.op("create", {"type": "concept", "label": "t", "definition": "time"}).handle
    t_hi = w.op("create", {"type": "concept", "label": "T", "definition": "temperature"}).handle
    assert t_lo != t_hi
    p = w.assumption()
    a = w.claim("q is conserved", assumptions=[p], definitions=[t_lo]).handle
    b = w.claim("q is conserved", assumptions=[p], definitions=[t_hi]).handle
    assert a != b
    k = w.claim("r is finite", assumptions=[p], scope={"unit": "K"}).handle
    kk = w.claim("r is finite", assumptions=[p], scope={"unit": "k"}).handle
    assert k != kk


TYPOGRAPHIC = [
    ("f(x) > 0", ["f(x)>0", "  f(x)  >  0 ", "f (x) > 0", "f(x)\u00a0>\u00a00",
                  "f(x)\u2009>\u20090"]),
    ("-1 < x", ["\u22121 < x"]),                       # minus sign vs hyphen-minus
    ("say 'yes'", ["say \u2018yes\u2019"]),             # curly vs straight quotes
    ("1 μm is small", ["1 \u00b5m is small"]),           # micro sign vs Greek mu
    ("the field is finite", ["the \ufb01eld is finite"]),  # ligature
    ("g(x, y) = g(y, x)", ["g(x,y)=g(y,x)"]),
]


@pytest.mark.parametrize("base,variants", TYPOGRAPHIC)
def test_f4_purely_typographic_variants_are_the_same_claim(w, base, variants):
    p = w.assumption()
    a = w.claim(base, assumptions=[p]).handle
    for v in variants:
        r = w.claim(v, assumptions=[p], via=[w.claude])
        assert r.handle == a, v
        assert any("co-assertion" in n for n in r.notes)


def test_f4_typographic_variants_of_assumptions_are_the_same_assumption(w):
    assert w.assumption("x > 0") == w.assumption("x>0") == w.assumption(" x\u00a0>\u00a00 ")


def test_f4_spl_mapping_is_kept_and_documented(w):
    # the SPL gateway id (spl-gw-1) is still computable for every claim, separately from claim_id
    assert spl_compat_id("1 mW = 0.001 W") == spl_compat_id("1 MW = 0.001 W")
    a = w.claim("1 mW = 0.001 W", assumptions=[w.assumption()]).handle
    view = query.get(w.db.conn, a)
    assert view["canonicalization_lineage"][0]["spl_version"] == "l9-canon-2+l9-claim-2"
    assert view["identity"]["v"] == "l9-claim-2"


def _legacy_journal(root):
    """A journal as written before ADR-0003: records carry neither ``idv`` nor ``gen``."""
    j = Journal(root / "journal" / "ops.jsonl")
    j.path.parent.mkdir(parents=True, exist_ok=True)
    head = "0" * 64
    ops = [
        ("register_identity", None, {"kind": "human", "label": "admin"}),
        ("create", "I-1", {"type": "assumption", "statement": "x > 0"}),
        ("create", "I-1", {"type": "assumption", "statement": "X > 0"}),
        ("claim", "I-1", {"statement": "1 mW = 0.001 W", "category": "MODEL",
                          "modality": "hypothesis", "assumptions": ["A-1"]}),
        ("claim", "I-1", {"statement": "1 MW = 0.001 W", "category": "MODEL",
                          "modality": "hypothesis", "assumptions": ["A-1"]}),
    ]
    for i, (op, actor, payload) in enumerate(ops, 1):
        rec = seal_record({"seq": i, "ts": f"2026-01-01T00:00:00.{i:06d}Z", "op": op,
                           "actor": actor, "via": [], "session": None,
                           "auth": {"level": "declared"}, "payload": payload, "stripped": []},
                          head)
        j.append(rec)
        head = rec["hash"]
    return j


def test_f4_existing_journal_events_replay_unchanged_under_the_legacy_function(tmp_path):
    root = tmp_path / "l9"
    j = _legacy_journal(root)
    before = j.path.read_bytes()
    db = Layer9(root, clock=make_clock())
    try:
        # the old records reproduce exactly the state they produced (incl. the F-4 merges) …
        assert db.conn.execute("SELECT COUNT(*) FROM nodes WHERE type='claim'").fetchone()[0] == 1
        assert db.conn.execute(
            "SELECT COUNT(*) FROM nodes WHERE type='assumption'").fetchone()[0] == 1
        assert query.get(db.conn, "C-1")["canonicalization_lineage"] == [
            {"spl_version": "spl-gw-1+l9-claim-1",
             "claim_id": query.get(db.conn, "C-1")["claim_id"]}]
        # … the journal is untouched and still verifies …
        db.verify()
        assert j.path.read_bytes() == before
        # … and new records use the corrected function: MW is now a separate claim, with a hint
        r = db.submit("claim", {"statement": "1 MW = 0.001 W", "category": "MODEL",
                                "modality": "hypothesis", "assumptions": [{"new": "SI"}]},
                      actor="I-1")
        assert r.handle == "C-2"
        assert any("possible duplicate of C-1" in n for n in r.notes)
        last = json.loads(j.path.read_text().splitlines()[-1])
        assert (last["idv"], last["gen"]) == ("l9-claim-2", engine.ENGINE_GENERATION)
        db.rebuild()
        assert [x[0] for x in db.conn.execute(
            "SELECT handle FROM nodes WHERE type='claim' ORDER BY handle")] == ["C-1", "C-2"]
    finally:
        db.close()


# ── F-5: the information state of a blind round is frozen ──────────────────────────────────────

def _blind_setup(w, reviewers=None):
    p = w.assumption()
    c = w.claim("the synthetic map is injective", assumptions=[p]).handle
    reviewers = reviewers or [w.claude, w.gpt]
    rnd = w.open(c, reviewers).handle
    return c, rnd


def _public(w, c, reader=None):
    """Everything a reader can learn about claim ``c`` from the API: the claim view, the views,
    the overview lists and the statistics."""
    conn = w.db.conn
    return {
        "get": query.get(conn, c, reader=reader),
        "objections_md": packets.objections_md(conn, c, reader=reader),
        "deps_md": packets.dependencies_md(conn, c),
        "report_md": packets.validation_report_md(conn, c),
        "open_items": query.open_items(conn),
        "objection_outcomes": metrics.objection_outcomes(conn),
        "contributions": metrics.contributions(conn),
        "history": [tuple(r) for r in conn.execute(
            "SELECT field, old, new FROM status_history WHERE handle=? ORDER BY id", (c,))],
    }


def _disclose(w, rnd, reviewers):
    for who in reviewers:
        if not w.db.conn.execute("SELECT 1 FROM reviews WHERE round=? AND reviewer=?",
                                 (rnd, who)).fetchone():
            w.review(rnd, who, "support")
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})


def test_f5_original_reproduction_free_objection_by_participant(w):
    c, rnd = _blind_setup(w)
    w.review(rnd, w.claude, "refute", rationale="synthetic counterexample found",
             counterexamples=[{"text": "sealed case"}])
    before = {r: _public(w, c, r) for r in (None, w.gpt, w.gemini, w.human)}
    r = w.op("raise_objection", {"target": c, "kind": "counterexample", "severity": "critical",
                                 "text": "the same case, raised outside the round"},
             via=[w.claude])
    o = r.handles[0]
    assert any("embargoed" in n for n in r.notes)
    # accepted and journaled …
    assert w.db.conn.execute("SELECT 1 FROM objections WHERE handle=?", (o,)).fetchone()
    # … but nothing any other reader can see has changed: view, status, flags, statistics
    for reader, snap in before.items():
        assert _public(w, c, reader) == snap, reader
    assert w.status(c) == "in_review"
    # its author sees it
    assert o in [x["handle"] for x in query.get(w.db.conn, c, reader=w.claude)["objections"]]
    # after disclosure it is visible and effective
    _disclose(w, rnd, [w.claude, w.gpt])
    assert o in [x["handle"] for x in query.get(w.db.conn, c)["objections"]]
    assert w.status(c) == "contested"


def test_f5_free_objection_by_non_participant(w):
    c, rnd = _blind_setup(w)
    before = _public(w, c)
    o = w.op("raise_objection", {"target": c, "kind": "counterexample", "severity": "critical",
                                 "text": "outsider counterexample"}, via=[w.gemini]).handles[0]
    w.op("challenge", {"target": c, "reason": "outsider doubt, free challenge"},
         via=[w.gemini])
    assert _public(w, c) == before
    assert _public(w, c, w.claude) == _public(w, c, w.gpt) == _public(w, c)
    _disclose(w, rnd, [w.claude, w.gpt])
    assert o in [x["handle"] for x in query.get(w.db.conn, c)["objections"]]


def test_f5_later_source_change_is_embargoed_and_applied_at_disclosure(w):
    s = w.op("create", {"type": "source", "title": "Synthetic paper", "kind": "paper",
                        "publication_status": "peer_reviewed"}).handle
    e = w.op("create", {"type": "evidence", "source": s, "quote": "synthetic passage",
                        "evidence_kind": "experimental"}).handle
    p = w.assumption()
    c = w.claim("the synthetic effect exists", assumptions=[p]).handle
    w.op("support", {"target": c, "evidence": e})
    rnd = w.open(c, [w.claude, w.gpt]).handle
    packet = json.loads(w.db.conn.execute(
        "SELECT packet_json FROM rounds WHERE handle=?", (rnd,)).fetchone()[0])
    assert s in {x["handle"] for x in packet["sources"]}
    before, src_before = _public(w, c), query.get(w.db.conn, s)
    r = w.op("amend_source", {"target": s, "kind": "retraction", "note": "synthetic retraction"})
    assert any("embargoed" in n for n in r.notes)
    assert _public(w, c) == before
    assert query.get(w.db.conn, s) == src_before          # not yet retracted for anyone
    with pytest.raises(OpError, match="basis_frozen"):     # no silent basis change by admin
        w.op("deprecate", {"target": p, "reason": "synthetic"})
    _disclose(w, rnd, [w.claude, w.gpt])
    assert query.get(w.db.conn, s)["publication_status"] == "retracted"
    assert "EXPERIMENTALLY_SUPPORTED" not in w.flags(c)


def test_f5_new_contradicting_claims_and_links_are_embargoed(w):
    c, rnd = _blind_setup(w)
    before = _public(w, c)
    shared = query.get(w.db.conn, c)["assumptions"][0]
    # a human-entered counter-claim with active contradiction links (proposals by an LLM would
    # be 'proposed' and could not contest anything anyway)
    b = w.claim("the synthetic map is not injective", assumptions=[shared]).handle
    w.op("challenge", {"target": b, "against": c, "reason": "two points share an image"})
    w.op("challenge", {"target": c, "against": b, "reason": "mirror link"})
    w.op("annotate", {"target": c, "text": "synthetic comment during the blind phase"},
         via=[w.gemini])
    w.claim("the synthetic map is injective", assumptions=[w.assumption()], via=[w.gemini])
    after = _public(w, c)
    # stated limit (ADR-0003 §2.5): the new claim is a node of its own; it is listed and can be
    # found. Only its relation to the frozen claim is embargoed.
    assert after["open_items"].pop("unchecked") == [b]
    before["open_items"].pop("unchecked")
    assert after == before
    assert b in query.search(w.db.conn, "injective")
    # the new claim itself exists, but its relation to the frozen claim does not move anything
    assert w.status(b) != "contested"
    assert query.get(w.db.conn, b)["links"] == [
        lk for lk in query.get(w.db.conn, b)["links"] if lk["rel"] == "DEPENDS_ON"]
    _disclose(w, rnd, [w.claude, w.gpt])
    assert w.status(b) == "contested" and w.status(c) == "contested"
    assert query.get(w.db.conn, c)["support_social"] == 1
    assert len(query.get(w.db.conn, c)["annotations"]) == 1


def test_f5_no_indirect_disclosure_via_status_or_statistics(w):
    c, rnd = _blind_setup(w)
    o = w.op("raise_objection", {"target": c, "kind": "counterexample", "severity": "minor",
                                 "text": "pre-existing minor remark"}).handles[0]
    w.op("abort_review", {"round": rnd, "reason": "synthetic: restart with the remark known"})
    rnd = w.open(c, [w.claude, w.gpt]).handle
    before = _public(w, c)
    status_rows = w.db.conn.execute("SELECT COUNT(*) FROM status_history").fetchone()[0]
    # responses, dismissals and new objections during the blind phase
    w.db.submit("respond_objection", {"objection": o, "stance": "concede",
                                      "reason": "synthetic concession"},
                actor=w.human, via=[w.gpt])
    w.op("dismiss_objection", {"objection": o, "reason": "synthetic: inadmissible"})
    w.op("raise_objection", {"target": c, "kind": "other", "severity": "critical",
                             "text": "synthetic critical remark"}, via=[w.gemini])
    after = _public(w, c)
    assert after == before
    assert after["get"]["epistemic_status"] == "in_review"
    assert [x["state"] for x in after["get"]["objections"]] == ["open"]
    # status history of the claim gained nothing (only the dismissal's own audit entry exists)
    new = w.db.conn.execute("SELECT handle FROM status_history WHERE id>?",
                            (status_rows,)).fetchall()
    assert c not in {r[0] for r in new}


def test_f5_two_parallel_rounds(w):
    c1, r1 = _blind_setup(w)
    o_mid = w.op("raise_objection", {"target": c1, "kind": "other", "severity": "minor",
                                     "text": "c1 remark after R1 opened"}).handles[0]
    p = w.assumption("second premise")
    c2 = w.claim("the second synthetic claim", assumptions=[p]).handle
    o_c2_known = w.op("raise_objection", {"target": c2, "kind": "other", "severity": "minor",
                                          "text": "c2 remark before R2"}).handles[0]
    r2 = w.open(c2, [w.gpt, w.gemini]).handle
    o_c2_late = w.op("raise_objection", {"target": c2, "kind": "other", "severity": "major",
                                         "text": "c2 remark during R2"},
                     via=[w.claude]).handles[0]
    known = json.loads(w.db.conn.execute(
        "SELECT packet_json FROM rounds WHERE handle=?", (r2,)).fetchone()[0]
    )["information_state"]["known_objections"]
    assert [x["handle"] for x in known] == [o_c2_known]
    seen = lambda c: {x["handle"] for x in query.get(w.db.conn, c)["objections"]}  # noqa: E731
    assert o_mid not in seen(c1) and o_c2_known in seen(c2) and o_c2_late not in seen(c2)
    st2 = _public(w, c2)
    _disclose(w, r1, [w.claude, w.gpt])
    assert o_mid in seen(c1)
    assert _public(w, c2)["get"] == st2["get"]        # R1's disclosure does not unfreeze R2
    _disclose(w, r2, [w.gpt, w.gemini])
    assert o_c2_late in seen(c2)


def test_f5_all_planned_reviewers_get_the_identical_information_state(w):
    c, rnd = _blind_setup(w, [w.claude, w.gpt, w.gemini])
    conn = w.db.conn
    md = packets.blind_packet_md(conn, rnd)
    ph = w.packet_hash(rnd)
    packet = json.loads(conn.execute("SELECT packet_json FROM rounds WHERE handle=?",
                                     (rnd,)).fetchone()[0])
    st = packet["information_state"]
    assert packet["packet_version"] == 2
    assert st["claim_version"] == query.get(conn, c)["claim_id"]
    assert st["status_at_opening"] == "unchecked" and st["known_objections"] == []
    assert set(st) >= {"frozen_at_seq", "journal_head", "flags_at_opening", "dependent_claims"}
    assert packets.packet_hash(packet) == ph
    views = {who: query.get(conn, c, reader=who) for who in (w.claude, w.gpt, w.gemini)}
    assert views[w.claude] == views[w.gpt] == views[w.gemini]
    # later information, from inside and outside the round, changes none of it
    w.op("raise_objection", {"target": c, "kind": "other", "severity": "major",
                             "text": "late remark"}, via=[w.gemini])
    w.op("annotate", {"target": c, "text": "late comment"}, via=[w.claude])
    assert packets.blind_packet_md(conn, rnd) == md and w.packet_hash(rnd) == ph
    for who in (w.claude, w.gpt, w.gemini):
        w.review(rnd, who, "support", packet_hash=ph)   # accepted only with the frozen hash
    assert conn.execute("SELECT COUNT(*) FROM reviews WHERE round=?", (rnd,)).fetchone()[0] == 3


def test_f5_basis_change_needs_documented_abort_and_reopen(w):
    c, rnd = _blind_setup(w)
    p = query.get(w.db.conn, c)["assumptions"][0]
    with pytest.raises(OpError, match="basis_frozen"):
        w.op("deprecate", {"target": p, "reason": "premise turned out wrong"})
    with pytest.raises(OpError, match="basis_frozen"):
        w.op("deprecate", {"target": c, "reason": "withdrawn"})
    w.op("abort_review", {"round": rnd, "reason": "synthetic: premise under doubt, reopen"})
    w.op("deprecate", {"target": p, "reason": "premise turned out wrong"})
    assert w.status(c) == "needs_rereview"


def test_f5_embargo_is_rebuilt_deterministically(w):
    c, rnd = _blind_setup(w)
    w.op("raise_objection", {"target": c, "kind": "other", "severity": "critical",
                             "text": "embargoed remark"}, via=[w.gemini])
    snap = _public(w, c)
    w.db.rebuild()
    assert _public(w, c) == snap
    _disclose(w, rnd, [w.claude, w.gpt])
    snap = _public(w, c)
    w.db.rebuild()
    assert _public(w, c) == snap
