"""Alexandria v2.2 rules: category purity, uncertainty, contradiction, validation, sealing."""

from __future__ import annotations

import pytest

from layer9db import OpError, policy, query


def test_normative_causes_is_a_formal_error(w):
    with pytest.raises(OpError, match="formal_error"):
        w.claim("ought causes", category="NORMATIVE", predicate="CAUSES", subject="a", object="b")


def test_uncertainty_required_by_h24(w):
    fields = {"category": "EMPIRICAL", "modality": "evidence", "predicate": "CORRELATES_WITH",
              "subject": "a", "object": "b"}
    with pytest.raises(OpError, match="uncertainty_required"):
        w.op("claim", {"statement": "a correlates with b", **fields})
    ok = w.op("claim", {"statement": "a correlates with b", **fields,
                        "uncertainty": {"sigma": 0.1, "n": 40, "type": "sd"}})
    assert ok.handle.startswith("C-")


def test_model_causes_needs_no_uncertainty(w):
    assert w.claim("m causes n", predicate="CAUSES", subject="m", object="n").handle


def test_contradiction_contests_both_and_opens_branch(w):
    a = w.assumption()
    c1 = w.claim("p", assumptions=[a]).handle
    c2 = w.claim("not p", assumptions=[a]).handle
    r = w.op("challenge", {"target": c1, "against": c2, "reason": "opposite"})
    for c in (c1, c2):
        assert query.get(w.db.conn, c)["policy_state"] == "contested"
        assert query.get(w.db.conn, c)["alexandria_status"] == "STABLE_AMBIGUITY"
    branch = [h for h in r.handles if h.startswith("B-")]
    assert branch and branch[0] in query.open_items(w.db.conn)["open_branches"]


def test_contradiction_needs_same_scope(w):
    c1 = w.claim("p", scope={"dim": 2}).handle
    c2 = w.claim("not p", scope={"dim": 3}).handle
    with pytest.raises(OpError, match="assumption_mismatch"):
        w.op("challenge", {"target": c1, "against": c2, "reason": "r"})


def test_contradiction_needs_shared_assumptions(w):
    c1 = w.claim("p", assumptions=[w.assumption("A")]).handle
    c2 = w.claim("not p", assumptions=[w.assumption("B")]).handle
    with pytest.raises(OpError, match="share no assumption"):
        w.op("challenge", {"target": c1, "against": c2, "reason": "r"})
    w.op("link", {"src": c1, "rel": "PARTIALLY_CONTRADICTS", "dst": c2})


def test_llm_contradiction_has_no_effect_until_accepted(w):
    c1 = w.claim("p").handle
    c2 = w.claim("not p").handle
    r = w.op("challenge", {"target": c1, "against": c2, "reason": "r"}, via=[w.gpt])
    assert query.get(w.db.conn, c1)["policy_state"] == "pending"
    w.op("accept", {"target": r.handles[0]})
    assert query.get(w.db.conn, c1)["policy_state"] == "contested"


def test_removing_the_conflict_returns_to_pending_not_validated(w):
    a = w.assumption()
    c1 = w.claim("p", assumptions=[a]).handle
    c2 = w.claim("not p", assumptions=[a]).handle
    w.op("validate", {"target": c1})
    link = w.op("challenge", {"target": c1, "against": c2, "reason": "r"}).handles[0]
    w.op("unlink", {"target": link, "reason": "misread"})
    assert query.get(w.db.conn, c1)["policy_state"] == "pending"


def test_validate_requires_assumptions_and_no_open_challenge(w):
    c = w.claim("p").handle
    with pytest.raises(OpError, match="no_assumptions"):
        w.op("validate", {"target": c})
    c2 = w.claim("q", assumptions=[w.assumption()]).handle
    x = w.op("challenge", {"target": c2, "reason": "why should this hold?"},
             via=[w.claude]).handles[0]
    with pytest.raises(OpError, match="open_challenge"):
        w.op("validate", {"target": c2})
    note = w.op("annotate", {"target": c2, "text": "answer", "answers": x}, via=[w.claude])
    assert any("only a human" in n for n in note.notes)
    w.op("annotate", {"target": c2, "text": "accepted answer", "answers": x})
    w.op("validate", {"target": c2})
    assert query.get(w.db.conn, c2)["policy_state"] == "validated"


def _source(w, kind="paper", **extra):
    return w.op("create", {"type": "source", "title": f"a {kind}", "kind": kind, **extra}).handle


def test_seal_needs_literature_and_chats_do_not_count(w):
    c = w.claim("p", assumptions=[w.assumption()]).handle
    w.op("validate", {"target": c})
    w.op("support", {"target": c, "evidence": _source(w, "chat")})
    with pytest.raises(OpError, match="not_traceable"):
        w.op("seal", {"target": c})
    assert query.get(w.db.conn, c)["lit_status"] == "none"
    w.op("support", {"target": c, "evidence": _source(w, "paper", doi="10.1/x")})
    w.op("seal", {"target": c})
    assert query.get(w.db.conn, c)["policy_state"] == "sealed"


def test_high_impact_seal_needs_two_model_families(w):
    r = w.claim("big", via=[w.claude], impact="high", assumptions=[{"new": "prem"}])
    c = r.handle
    w.op("accept", {"target": c})
    w.op("validate", {"target": c})
    w.op("support", {"target": c, "evidence": _source(w, doi="10.1/y")})
    with pytest.raises(OpError, match="diversity"):
        w.op("seal", {"target": c})
    w.op("support", {"target": c, "note": "independent check"}, via=[w.gpt])
    w.op("seal", {"target": c})
    assert query.get(w.db.conn, c)["policy_state"] == "sealed"


def test_deprecate_with_replacement_supersedes(w):
    old = w.claim("old view").handle
    new = w.claim("new view").handle
    w.op("deprecate", {"target": old, "reason": "refined", "replaced_by": new})
    assert query.get(w.db.conn, old)["state"] == "superseded"
    rels = [(lk["src"], lk["rel"], lk["dst"]) for lk in query.links_of(w.db.conn, old)]
    assert (new, "REPLACES", old) in rels


def test_fork_depth_is_limited(w):
    c = w.claim("root").handle
    for i in range(policy.D_MAX):
        c = w.op("fork", {"target": c, "reason": "variant", "statement": f"variant {i}",
                          "category": "MODEL", "modality": "hypothesis"}).handle
    assert query.get(w.db.conn, c)["branch_depth"] == policy.D_MAX
    with pytest.raises(OpError, match="BRANCH_DEPTH_EXCEEDED"):
        w.op("fork", {"target": c, "reason": "too deep", "statement": "deeper",
                      "category": "MODEL", "modality": "hypothesis"})


def test_resolve_branch_merged_keeps_one_claim(w):
    a = w.assumption()
    c1 = w.claim("p", assumptions=[a]).handle
    c2 = w.claim("not p", assumptions=[a]).handle
    r = w.op("challenge", {"target": c1, "against": c2, "reason": "r"})
    b = [h for h in r.handles if h.startswith("B-")][0]
    w.op("resolve_branch", {"target": b, "outcome": "MERGED", "kept": c1, "reason": "proof"})
    assert query.get(w.db.conn, c2)["state"] == "superseded"
    assert query.get(w.db.conn, c1)["policy_state"] == "pending"
    assert b not in query.open_items(w.db.conn)["open_branches"]
