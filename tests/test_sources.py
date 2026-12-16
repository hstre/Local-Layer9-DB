"""ADR-0001 §6: publications, extraction, errata. Test cases 6–8 (synthetic data only)."""

from __future__ import annotations

import pytest

from layer9db import OpError, query

from .conftest import run_round


def _source(w, title, status="peer_reviewed", **extra):
    return w.op("create", {"type": "source", "title": title, "kind": "paper",
                           "publication_status": status, "authors": ["A. Synthetic"],
                           "year": 2020, "version": "v1", **extra}).handle


def _passage(w, src, quote, kind="textual"):
    return w.op("create", {"type": "evidence", "source": src, "quote": quote, "page": 4,
                           "evidence_kind": kind}).handle


def _empirical(w, text):
    return w.claim(text, category="EMPIRICAL", modality="evidence",
                   assumptions=[w.assumption("synthetic: measurements are calibrated")]).handle


def test_source_fields_are_checked(w):
    with pytest.raises(OpError, match="publication_status"):
        _source(w, "x", status="accepted-ish")
    s = _source(w, "y", arxiv="2001.00001")
    with pytest.raises(OpError, match="evidence_kind"):
        _passage(w, s, "q", kind="vibes")
    assert _source(w, "y again", arxiv="2001.00001") == s  # dedupe on arXiv id


# ── 6: an error in a peer-reviewed publication ──────────────────────────────────────────────

def test_peer_reviewed_source_can_still_be_wrong(w):
    s = _source(w, "Synthetic peer-reviewed paper")
    e = _passage(w, s, "we find effect X in all samples")
    # the extraction is relayed from claude: the link remembers who extracted
    c = w.claim("effect X occurs in all samples", category="EMPIRICAL", modality="evidence",
                assumptions=[w.assumption("synthetic: samples are representative")],
                via=[w.claude]).handle
    w.op("accept", {"target": c})
    link = w.op("support", {"target": c, "evidence": e}, via=[w.claude]).handles[0]
    w.op("accept", {"target": link})
    view = query.get(w.db.conn, c)
    assert view["flags"] == ["PEER_REVIEWED_SOURCE"]
    assert view["epistemic_status"] == "provisionally_supported"  # not validated by the venue

    # the extractor cannot verify their own extraction
    with pytest.raises(OpError, match="different identity"):
        w.db.submit("check_extraction", {"link": link, "verdict": "faithful"},
                    actor=w.human, via=[w.claude])
    w.db.submit("check_extraction", {"link": link, "verdict": "faithful"},
                actor=w.human, via=[w.gemini])
    assert "EXTRACTION_VERIFIED" in w.flags(c)

    # a counterexample, raised by a human reviewer, conceded by others: the claim is refuted
    o = w.db.submit("raise_objection", {"target": c, "kind": "counterexample",
                                         "severity": "critical",
                                         "text": "synthetic sample 7 lacks effect X"},
                    actor=w.expert).handle
    w.db.submit("respond_objection", {"objection": o, "stance": "concede",
                                      "reason": "sample 7 data checked"},
                actor=w.human, via=[w.gpt])
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "refuted"
    # provenance survives: the claim keeps its source and the provenance bit
    assert "PEER_REVIEWED_SOURCE" in view["flags"]
    assert any(lk["dst"] == e for lk in view["links"])


def test_unfaithful_extraction_becomes_an_objection(w):
    s = _source(w, "Synthetic paper B")
    e = _passage(w, s, "effect Y in some samples")
    c = _empirical(w, "effect Y in all samples")
    link = w.op("support", {"target": c, "evidence": e}).handles[0]
    r = w.db.submit("check_extraction", {"link": link, "verdict": "unfaithful",
                                         "note": "'some' became 'all'"},
                    actor=w.human, via=[w.gpt])
    assert any(h.startswith("O-") for h in r.handles)
    view = query.get(w.db.conn, c)
    assert view["objections"][0]["kind"] == "extraction"
    assert view["epistemic_status"] == "contested"


# ── 7: a corrected source ───────────────────────────────────────────────────────────────────

def _validated_empirical(w):
    s1, s2 = _source(w, "Synthetic paper C"), _source(w, "Synthetic paper D", status="preprint")
    e1, e2 = _passage(w, s1, "Z holds", "experimental"), _passage(w, s2, "Z holds again")
    c = _empirical(w, "Z holds")
    w.op("support", {"target": c, "evidence": e1})
    w.op("support", {"target": c, "evidence": e2})
    run_round(w, c, {w.claude: {"basis": [e1]}, w.gpt: {"basis": [e2]}, w.gemini: {}})
    assert w.status(c) == "validated"
    return c, s1, e1


def test_correction_triggers_rereview(w):
    c, s1, e1 = _validated_empirical(w)
    assert "EXPERIMENTALLY_SUPPORTED" in w.flags(c)
    w.op("amend_source", {"target": s1, "kind": "correction", "affects": [e1],
                          "note": "synthetic erratum: table 2 values corrected"})
    view = query.get(w.db.conn, c)
    assert view["epistemic_status"] == "needs_rereview"
    assert any(s1 in r and "correction" in r for r in view["status_reasons"])
    # a new round on the corrected basis, by reviewers without prior involvement, restores it
    run_round(w, c, {w.llm("anthropic"): {}, w.llm("openai"): {}})
    assert w.status(c) == "validated"


def test_retraction_removes_experimental_support(w):
    c, s1, _ = _validated_empirical(w)
    w.op("amend_source", {"target": s1, "kind": "retraction", "note": "synthetic retraction"})
    assert query.get(w.db.conn, s1)["publication_status"] == "retracted"
    assert "EXPERIMENTALLY_SUPPORTED" not in w.flags(c)
    assert w.status(c) == "needs_rereview"


# ── 8: same statement, different scope ──────────────────────────────────────────────────────

def test_same_statement_different_scope(w):
    a = w.assumption()
    c2 = w.claim("the surface has no boundary", scope={"dim": 2}, assumptions=[a]).handle
    c4 = w.claim("the surface has no boundary", scope={"dim": 4}, assumptions=[a]).handle
    v2, v4 = query.get(w.db.conn, c2), query.get(w.db.conn, c4)
    assert c2 != c4 and v2["claim_id"] != v4["claim_id"]
    with pytest.raises(OpError, match="assumption_mismatch"):
        w.op("challenge", {"target": c2, "against": c4, "reason": "r"})
    run_round(w, c2, {w.claude: {}, w.gpt: {}})
    assert (w.status(c2), w.status(c4)) == ("validated", "unchecked")
    # identical statement and scope is the same proposition: a co-assertion, no new node
    again = w.claim("the  surface has no boundary", scope={"dim": 2}, assumptions=[a])
    assert again.handle == c2
