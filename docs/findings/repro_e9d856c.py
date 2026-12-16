"""Reproduction of the three review findings against commit e9d856c (synthetic data only).

Run: PYTHONPATH=src python docs/findings/repro_e9d856c.py
Kept as a development finding (Auftrag "Korrekturen nach unabhängigem Review", §7).
It uses the API of e9d856c; after the fixes it is expected to fail at the first refused step.
"""

import itertools
import json
import tempfile

from layer9db import Layer9, OpError, query

tick = itertools.count(1)
db = Layer9(tempfile.mkdtemp(), clock=lambda: f"2026-12-16T10:00:00.{next(tick):06d}Z")
S = db.submit
me = S("register_identity", {"kind": "human", "label": "admin"}, actor=None).handle
cl = S("register_identity", {"kind": "llm", "label": "claude", "model_family": "anthropic"},
       actor=me).handle
gp = S("register_identity", {"kind": "llm", "label": "gpt", "model_family": "openai"},
       actor=me).handle


def step(name, fn):
    try:
        out = fn()
        print(f"[{name}] -> {out}")
        return out
    except OpError as exc:
        print(f"[{name}] refused: {exc}")
        return None


print("== F-1: validation without substantive justification ==")
a = S("create", {"type": "assumption", "statement": "x > 0"}, actor=me).handle
c = S("claim", {"statement": "x = x + 1", "category": "MODEL", "modality": "hypothesis",
                "assumptions": [a]}, actor=me).handle
r = S("open_review", {"target": c}, actor=me).handle
ph = db.conn.execute("SELECT packet_hash FROM rounds WHERE handle=?", (r,)).fetchone()[0]
for llm in (cl, gp):
    step(f"initial review {llm}", lambda llm=llm: S("submit_review", {
        "round": r, "verdict": "support", "packet_hash": ph, "rationale": "",
        "derivation": {"kind": "own"}}, actor=me, via=[llm]).handle)
S("advance_review", {"round": r, "to": "anti_delphi"}, actor=me)
for llm in (cl, gp):
    last = db.conn.execute("SELECT handle FROM reviews WHERE reviewer=? ORDER BY seq DESC",
                           (llm,)).fetchone()[0]
    step(f"revision {llm}", lambda llm=llm, last=last: S("submit_review", {
        "round": r, "stage": "revision", "revises": last, "verdict": "support",
        "rationale": ""}, actor=me, via=[llm]).handle)
S("advance_review", {"round": r, "to": "closed"}, actor=me)
v = query.get(db.conn, c)
print("status:", v["epistemic_status"], "flags:", v["flags"])

print("\n== F-2: blind phase leaks through query.get; disclosure after one review ==")
a2 = S("create", {"type": "assumption", "statement": "synthetic premise"}, actor=me).handle
c2 = S("claim", {"statement": "synthetic claim two", "category": "MODEL",
                 "modality": "hypothesis", "assumptions": [a2]}, actor=me).handle
r2 = S("open_review", {"target": c2}, actor=me).handle
ph2 = db.conn.execute("SELECT packet_hash FROM rounds WHERE handle=?", (r2,)).fetchone()[0]
S("submit_review", {"round": r2, "verdict": "refute", "packet_hash": ph2, "rationale": "no",
                    "derivation": {"kind": "own"},
                    "counterexamples": [{"text": "SECRET counterexample"}]},
  actor=me, via=[cl])
print("phase:", db.conn.execute("SELECT phase FROM rounds WHERE handle=?", (r2,)).fetchone()[0])
v2 = query.get(db.conn, c2)
print("visible via query.get:", json.dumps(v2["objections"], ensure_ascii=False))
print("status visible via query.get:", v2["epistemic_status"])
step("disclose after a single initial review",
     lambda: S("advance_review", {"round": r2, "to": "anti_delphi"}, actor=me).seq)

print("\n== F-3: same statement, different assumptions -> same claim ==")
pa = S("create", {"type": "assumption", "statement": "x > 0"}, actor=me).handle
pb = S("create", {"type": "assumption", "statement": "x < 0"}, actor=me).handle
ca = S("claim", {"statement": "f(x) is positive", "category": "MODEL", "modality": "hypothesis",
                 "assumptions": [pa]}, actor=me)
cb = S("claim", {"statement": "f(x) is positive", "category": "MODEL", "modality": "hypothesis",
                 "assumptions": [pb]}, actor=me)
print("A:", ca.handle, "B:", cb.handle, "notes B:", cb.notes)
print("assumptions of", ca.handle, ":", query.get(db.conn, ca.handle)["assumptions"])
