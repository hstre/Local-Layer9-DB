"""ADR-0007 reproduction: the status derivation of aac0a80 on synthetic scenarios.

Run against a checkout: ``PYTHONPATH=<tree>/src:<tree> python repro_aac0a80.py``. Uses only API
that exists at aac0a80 (no rs-3, no ``against``, no ``report_review_failure``).
"""

import sys
import tempfile
from pathlib import Path

from tests.conftest import World

from layer9db import query, rules
from layer9db.engine import OpError


def owed(w, rnd, who):
    out = []
    for o in w.db.conn.execute("SELECT * FROM objections WHERE round=? AND raised_by!=?",
                               (rnd, who)):
        if rules.objection_state(w.db.conn, o["handle"]) == "open" and not w.db.conn.execute(
                "SELECT 1 FROM objection_responses WHERE objection=? AND responder=?",
                (o["handle"], who)).fetchone():
            out.append(o["handle"])
    return out


def scenario(name, initial, final, stance="concede", close=True, n_initial=3):
    w = World(Path(tempfile.mkdtemp()) / "l9")
    c = w.claim("a synthetic claim", assumptions=[w.assumption()]).handle
    rv = [w.claude, w.gpt, w.gemini]
    rnd = w.open(c, rv).handle
    for who in rv[:n_initial]:
        v, body = initial[rv.index(who)]
        w.review(rnd, who, v, **body)
    try:
        w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    except OpError as exc:
        print(f"{name:58s} -> {w.status(c):28s} ({exc.code}: stuck in the blind phase)")
        return
    for i, who in enumerate(rv[:n_initial]):
        v = final[i] if final else initial[i][0]
        prev = w.db.conn.execute("SELECT verdict FROM reviews WHERE handle=?",
                                 (w.latest(rnd, who),)).fetchone()[0]
        extra = {"change_reason": "synthetic change"} if v != prev else {}
        w.revise(rnd, who, v, responses=[{"objection": h, "stance": stance, "reason": "checked"}
                                         for h in owed(w, rnd, who)], **extra)
    w.op("advance_review", {"round": rnd, "to": "closed"})
    finals = [w.db.conn.execute("SELECT verdict FROM reviews WHERE handle=?",
                                (w.latest(rnd, x),)).fetchone()[0] for x in rv[:n_initial]]
    print(f"{name:58s} -> {w.status(c):28s} finals={finals}")
    print(f"{'':58s}    reasons: {query.get(w.db.conn, c)['status_reasons']}")


gap = {"objections": [{"kind": "evidence_gap", "severity": "critical",
                       "text": "the composition of the urn is not given"}]}
cex = {"counterexamples": [{"text": "n = 0 (claim stated for n >= 1)", "severity": "critical"}]}
lgap = {"objections": [{"kind": "logical_gap", "severity": "critical",
                        "text": "the proof in the material is circular"}]}
INS, S, R = "insufficient_evidence", "support", "refute"

print(f"python {sys.version.split()[0]}")
scenario("1 unanimous insufficient, open critical evidence_gap",
         [(INS, gap), (INS, {}), (INS, {})], None, stance="rebut")
scenario("2 unanimous insufficient, sustained critical evidence_gap",
         [(INS, gap), (INS, {}), (INS, {})], None)
scenario("3 confirmed counterexample, unanimous final support",
         [(R, cex), (S, {}), (S, {})], [S, S, S])
scenario("4 flawed proof (material) of a true statement",
         [(S, lgap), (S, {}), (S, {})], None)
scenario("6 out-of-scope counterexample, rebutted, raiser now supports",
         [(R, cex), (S, {}), (S, {})], [S, S, S], stance="rebut")
scenario("7 one reviewer gives no answer (technical failure)",
         [(S, {}), (S, {}), (S, {})], None, n_initial=2)
scenario("9 information gap and confirmed counterexample",
         [(R, {**gap, **cex}), (INS, {}), (INS, {})], [R, R, R])
