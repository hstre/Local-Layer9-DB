"""Generation 9 (F-15b, approved): a withdrawn source or evidence no longer counts as support;
the remaining valid evidence is evaluated as it stands; if the withdrawn item carried the
status, the claim needs re-review; the loss of evidence never refutes; historical journals
(withdrawals before generation 9) derive as before. Each case also after a SQLite rebuild."""

from __future__ import annotations

from layer9db import engine, query, rules

from .conftest import run_round


def _paper(w, title="Synthetic paper A"):
    return w.op("create", {"type": "source", "title": title, "kind": "paper",
                           "url": f"https://example.org/{title.replace(' ', '_')}.pdf"}).handle


def _supported(w, *titles):
    c = w.claim("the glued surface is non-orientable",
                assumptions=[w.assumption("synthetic: the gluing is a homeomorphism")]).handle
    papers = [_paper(w, t) for t in titles]
    for p in papers:
        w.op("support", {"target": c, "evidence": p, "note": "states it in section 2"})
    return c, papers


def _state(w, c):
    return (query.lit_status(w.db.conn, c), query.support_counts(w.db.conn, c), w.status(c))


def _both(w, c, expected):
    assert _state(w, c) == expected
    w.db.rebuild()
    assert _state(w, c) == expected


def test_sole_withdrawn_source_no_longer_counts_and_marks_rereview(w):
    c, (p,) = _supported(w, "Synthetic paper A")
    assert _state(w, c) == ("supported", (1, 0), "provisionally_supported")
    w.op("deprecate", {"target": p, "reason": "the paper was retracted by its authors"})
    _both(w, c, ("none", (0, 0), "needs_rereview"))
    assert any("withdrawn evidence" in r for r in rules.derive(w.db.conn, c).reasons)


def test_remaining_valid_evidence_carries_on_without_rereview(w):
    c, (p, _) = _supported(w, "Synthetic paper A", "Synthetic paper B")
    w.op("deprecate", {"target": p, "reason": "the paper was retracted by its authors"})
    _both(w, c, ("supported", (1, 0), "provisionally_supported"))


def test_withdrawn_source_of_evidence_counts_as_withdrawn(w):
    c = w.claim("the glued surface is non-orientable",
                assumptions=[w.assumption("synthetic: the gluing is a homeomorphism")]).handle
    p = _paper(w)
    ev = w.op("create", {"type": "evidence", "source": p,
                         "locator": "https://example.org/a.pdf#page=2"}).handle
    w.op("support", {"target": c, "evidence": ev, "note": "page 2 states it"})
    assert _state(w, c)[0] == "supported"
    w.op("deprecate", {"target": p, "reason": "the paper was retracted by its authors"})
    _both(w, c, ("none", (0, 0), "needs_rereview"))


def test_validated_claim_loses_its_basis_needs_rereview_never_refuted(w):
    c, (p,) = _supported(w, "Synthetic paper A")
    run_round(w, c, {w.claude: {}, w.gpt: {}, w.gemini: {}})
    assert w.status(c) == "validated"
    w.op("deprecate", {"target": p, "reason": "the paper was retracted by its authors"})
    assert w.status(c) == "needs_rereview"
    assert any("basis of the review changed" in r for r in rules.derive(w.db.conn, c).reasons)
    w.db.rebuild()
    assert w.status(c) == "needs_rereview"


def test_withdrawal_before_generation_9_derives_as_before(w, monkeypatch):
    """Replay of a historical journal: a withdrawal journaled by generation 8 is not recorded,
    so the status stays what it was (byte-identical replay, ADR-0009 P7)."""
    c, (p,) = _supported(w, "Synthetic paper A")
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 8)
    w.op("deprecate", {"target": p, "reason": "the paper was retracted by its authors"})
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 9)
    _both(w, c, ("supported", (1, 0), "provisionally_supported"))
    assert w.db.conn.execute("SELECT COUNT(*) FROM withdrawals").fetchone()[0] == 0


def test_withdrawn_contradicting_source_no_longer_counts(w):
    """Withdrawal applies in both directions: a retracted paper that contradicted the claim no
    longer contests it; what remains is evaluated as it stands."""
    c, _ = _supported(w, "Synthetic paper A")
    q = _paper(w, "Synthetic paper Q")
    w.op("challenge", {"target": c, "against": q, "reason": "states the opposite in section 3"})
    assert query.lit_status(w.db.conn, c) == "contested"
    w.op("deprecate", {"target": q, "reason": "the paper was retracted by its authors"})
    assert query.lit_status(w.db.conn, c) == "supported"
    w.db.rebuild()
    assert query.lit_status(w.db.conn, c) == "supported"


def test_loss_of_evidence_never_refutes(w):
    """Every evidential item withdrawn, from a validated and from a provisional claim: never
    refuted or contradicted, only needs_rereview."""
    c1, papers1 = _supported(w, "Synthetic paper A", "Synthetic paper B")
    run_round(w, c1, {w.claude: {}, w.gpt: {}, w.gemini: {}})
    c2 = w.claim("the glued surface has Euler characteristic zero",
                 assumptions=[w.assumption("synthetic: the gluing is a homeomorphism")]).handle
    p = _paper(w, "Synthetic paper C")
    w.op("support", {"target": c2, "evidence": p, "note": "states it in section 4"})
    for h in [*papers1, p]:
        w.op("deprecate", {"target": h, "reason": "the paper was retracted by its authors"})
    for c in (c1, c2):
        for _ in range(2):
            assert w.status(c) == "needs_rereview"
            assert query.lit_status(w.db.conn, c) == "none"
            assert "refuted" not in w.status(c)
            w.db.rebuild()
