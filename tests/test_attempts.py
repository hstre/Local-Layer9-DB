"""ADR-0001 §7: hypothesis vs solution attempt. Test case 9 (synthetic data only)."""

from __future__ import annotations

import pytest

from layer9db import OpError, metrics, query


def test_failed_attempt_leaves_hypothesis_open(w):
    h = w.claim("the synthetic invariant is preserved",
                assumptions=[w.assumption("synthetic: the map is continuous")]).handle
    m = w.op("create", {"type": "method", "title": "induction on cells"}).handle
    before = w.status(h)
    with pytest.raises(OpError, match="failure_cause"):
        w.op("record_attempt", {"target": h, "method": m, "result": "failure",
                                "description": "proof by induction"})
    r = w.op("record_attempt", {
        "target": h, "method": m, "result": "failure",
        "description": "proof by induction on cells",
        "failure_cause": "the gluing step is not cellular",
        "negative_scope": "induction over this cell structure only",
        "alternatives": ["homology argument", "covering space argument"],
    })
    t = r.handle
    assert t.startswith("T-")
    assert any("does not refute" in n for n in r.notes)
    assert w.status(h) == before == "unchecked"
    ends = query.dead_ends(w.db.conn, h)
    assert [e["handle"] for e in ends] == [t]
    assert ends[0]["alternatives"] == ["homology argument", "covering space argument"]

    # repeating the documented dead end is detected, not forbidden
    r2 = w.op("record_attempt", {"target": h, "method": m, "result": "failure",
                                 "description": "induction again",
                                 "failure_cause": "same obstruction"}, via=[w.gpt])
    assert any(t in n for n in r2.notes)
    assert metrics.contributions(w.db.conn)["repeated_failed_attempts"] == [r2.handle]

    # a successful attempt is a solution path, not a validation either
    w.op("record_attempt", {"target": h, "result": "success",
                            "description": "covering space argument"})
    assert w.status(h) == "unchecked"
