"""Reproduction of findings F-4 and F-5 against commit 8cb1416 (synthetic data only).

Run: PYTHONPATH=src python docs/findings/repro_8cb1416.py
"""

import itertools
import tempfile

from layer9db import Layer9, query

tick = itertools.count(1)
db = Layer9(tempfile.mkdtemp(), clock=lambda: f"2026-12-17T10:00:00.{next(tick):06d}Z")
S = db.submit
me = S("register_identity", {"kind": "human", "label": "admin"}, actor=None).handle
cl = S("register_identity", {"kind": "llm", "label": "claude", "model_family": "anthropic"},
       actor=me).handle
gp = S("register_identity", {"kind": "llm", "label": "gpt", "model_family": "openai"},
       actor=me).handle


def claim(text, premise):
    a = S("create", {"type": "assumption", "statement": premise}, actor=me).handle
    c = S("claim", {"statement": text, "category": "MODEL", "modality": "hypothesis",
                    "assumptions": [a]}, actor=me)
    return a, c.handle, c.notes


print("== F-4: case folding destroys scientific identity ==")
for t1, t2 in (("1 mW = 0.001 W", "1 MW = 0.001 W"), ("x > 0", "X > 0")):
    _, c1, _ = claim(t1, "SI units")
    _, c2, n2 = claim(t2, "SI units")
    print(f"{t1!r} -> {c1}   {t2!r} -> {c2}   notes: {n2}")
a1 = S("create", {"type": "assumption", "statement": "x > 0"}, actor=me).handle
a2 = S("create", {"type": "assumption", "statement": "X > 0"}, actor=me)
print(f"assumption 'x > 0' -> {a1}, 'X > 0' -> {a2.handle} notes {a2.notes}")

print("\n== F-5: free objection during a blind round ==")
_, c, _ = claim("synthetic blind claim", "synthetic premise")
r = S("open_review", {"target": c, "reviewers": [cl, gp]}, actor=me).handle
ph = db.conn.execute("SELECT packet_hash FROM rounds WHERE handle=?", (r,)).fetchone()[0]
S("submit_review", {"round": r, "verdict": "refute", "packet_hash": ph,
                    "rationale": "synthetic counterexample found",
                    "independence_statement": "fresh context",
                    "counterexamples": [{"text": "sealed case"}]}, actor=me, via=[cl])
print("status before:", query.get(db.conn, c)["epistemic_status"])
o = S("raise_objection", {"target": c, "kind": "counterexample", "severity": "critical",
                          "text": "LEAK: the same case, raised outside the round"},
      actor=me, via=[cl]).handle
v = query.get(db.conn, c)
print("free objection", o, "visible to everyone:", [x["text"] for x in v["objections"]])
print("status after:", v["epistemic_status"], "flags:", v["flags"])
