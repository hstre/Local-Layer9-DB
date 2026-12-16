"""ADR-0001 §8: no error rate without an independent reference."""

from __future__ import annotations

from layer9db import metrics

from .conftest import run_round


def _claim(w, text):
    return w.claim(text, assumptions=[w.assumption()]).handle


def test_no_reference_no_error_rate(w):
    c = _claim(w, "synthetic c1")
    run_round(w, c, {w.claude: {}, w.gpt: {}})
    r = metrics.error_rate(w.db.conn)
    assert r["value"] is None and "no independent reference" in r["reason"]
    assert metrics.error_correlation(w.db.conn, "anthropic", "openai")["value"] is None


def test_procedure_outcome_is_not_a_reference(w):
    c = _claim(w, "synthetic c2")
    o = w.op("raise_objection", {"target": c, "kind": "counterexample", "severity": "critical",
                                 "text": "synthetic"}).handle
    w.db.submit("respond_objection", {"objection": o, "stance": "concede",
                                      "reason": "synthetic counterexample re-checked"},
                actor=w.human, via=[w.gpt])
    assert w.status(c) == "refuted"
    assert metrics.error_rate(w.db.conn)["value"] is None


def test_error_rate_against_external_reference(w):
    c1, c2 = _claim(w, "synthetic true"), _claim(w, "synthetic false")
    run_round(w, c1, {w.claude: {}, w.gpt: {}})
    run_round(w, c2, {w.claude: {}, w.gpt: {}})
    for c, v in ((c1, "confirm"), (c2, "reject")):
        w.op("record_external_confirmation", {
            "target": c, "verdict": v, "expert": "synthetic expert",
            "evidence": {"ref": "synthetic/letter.pdf", "sha256": "ab" * 32}})
    r = metrics.error_rate(w.db.conn, "anthropic")
    assert (r["value"], r["n"]) == (0.5, 2)
    assert metrics.error_correlation(w.db.conn, "anthropic", "openai")["value"] == 1.0
    assert w.status(c2) == "contested"  # the external rejection is an open objection
    out = metrics.objection_outcomes(w.db.conn)
    assert out == {"free": {"open": 1}}
