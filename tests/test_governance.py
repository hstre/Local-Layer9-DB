"""EPC boundary: LLMs propose, only humans govern; controlled fields are stripped."""

from __future__ import annotations

import pytest

from layer9db import OpError, query


def test_llm_mediated_claim_is_only_proposed(w):
    r = w.claim("claude thinks so", via=[w.claude], assumptions=[{"new": "a new premise"}])
    c, a = r.handles[0], r.handles[1]
    assert query.get(w.db.conn, c)["state"] == "proposed"
    assert query.get(w.db.conn, a)["state"] == "proposed"
    assert c in query.open_items(w.db.conn)["proposed"]


def test_status_fields_from_llm_are_stripped_and_journalled(w):
    r = w.claim("validated by fiat", via=[w.claude], state="active",
                epistemic_status="validated", flags=4095)
    assert r.stripped == ["epistemic_status", "flags", "state"]
    view = query.get(w.db.conn, r.handle)
    assert (view["state"], view["epistemic_status"], view["flags"]) == (
        "proposed", "unchecked", [])
    last = list(w.db.journal.records())[-1]
    assert last["stripped"] == ["epistemic_status", "flags", "state"]


@pytest.mark.parametrize("op", ["accept", "deprecate", "open_review", "release",
                                "record_external_confirmation", "amend_source", "set_ruleset"])
def test_llm_cannot_govern(w, op):
    c = w.claim("x").handle
    with pytest.raises(OpError, match="forbidden"):
        w.db.submit(op, {"target": c, "reason": "r"}, actor=w.human, via=[w.claude])


def test_llm_cannot_be_the_actor(w):
    with pytest.raises(OpError, match="bad_chain"):
        w.db.submit("claim", {"statement": "s", "category": "MODEL", "modality": "hypothesis"},
                    actor=w.claude)


def test_unknown_identity_is_refused(w):
    with pytest.raises(OpError, match="unknown_identity"):
        w.db.submit("create", {"type": "assumption", "statement": "s"}, actor="I-99")


def test_accept_activates_claim_with_its_new_assumption(w):
    r = w.claim("proposal", via=[w.claude], assumptions=[{"new": "premise p"}])
    c, a = r.handles[0], r.handles[1]
    w.op("accept", {"target": c})
    view = query.get(w.db.conn, c)
    assert view["state"] == "active"
    assert query.get(w.db.conn, a)["state"] == "active"
    assert all(lk["state"] == "active" for lk in view["links"])


def test_reject_deprecates_proposal_and_retires_its_links(w):
    r = w.claim("bad proposal", via=[w.claude], assumptions=[{"new": "premise q"}])
    w.op("reject", {"target": r.handle, "reason": "not what we mean"})
    view = query.get(w.db.conn, r.handle)
    assert view["state"] == "deprecated"
    assert query.links_of(w.db.conn, r.handle) == []


def test_reject_only_applies_to_proposals(w):
    c = w.claim("human claim").handle
    with pytest.raises(OpError, match="use deprecate"):
        w.op("reject", {"target": c, "reason": "r"})


@pytest.mark.parametrize("op", ["validate", "seal", "flag", "unflag"])
def test_status_setting_ops_no_longer_exist(w, op):
    c = w.claim("x").handle
    with pytest.raises(OpError, match="unknown_op"):
        w.op(op, {"target": c})
