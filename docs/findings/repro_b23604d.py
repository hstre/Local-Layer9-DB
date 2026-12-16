"""Reproduction of findings F-6, F-7 and F-8 against commit b23604d (synthetic data only).

Run: PYTHONPATH=src python docs/findings/repro_b23604d.py
"""

import itertools
import tempfile

from layer9db import Layer9, OpError, query, tasks

tick = itertools.count(1)
db = Layer9(tempfile.mkdtemp(), clock=lambda: f"2026-12-17T10:00:00.{next(tick):06d}Z")
S = db.submit
me = S("register_identity", {"kind": "human", "label": "admin"}, actor=None).handle


def llm(label, fam):
    return S("register_identity", {"kind": "llm", "label": label, "model_family": fam},
             actor=me).handle


cl, gp, ge = llm("claude", "anthropic"), llm("gpt", "openai"), llm("gemini", "google")


def claim(text, author):
    a = S("create", {"type": "assumption", "statement": f"premise of {text}"}, actor=me).handle
    c = S("claim", {"statement": text, "category": "MODEL", "modality": "hypothesis",
                    "assumptions": [a]}, actor=me, via=[author]).handle
    S("accept", {"target": c}, actor=me)
    return c


print("== F-6: the author of a claim reviews it directly, outside task management ==")
c = claim("synthetic claim authored by claude", cl)
try:
    r = S("open_review", {"target": c, "reviewers": [cl, gp]}, actor=me).handle
    ph = db.conn.execute("SELECT packet_hash FROM rounds WHERE handle=?", (r,)).fetchone()[0]
    v = S("submit_review", {"round": r, "stage": "initial", "verdict": "support",
                            "packet_hash": ph, "rationale": "the author confirms own claim",
                            "independence_statement": "fresh context",
                            "derivation": {"kind": "own", "steps": ["author step 1",
                                                                    "author step 2"]}},
          actor=me, via=[cl]).handles
    print(f"author {cl} accepted as planned reviewer of {c} and submitted {v}")
    print("independence recorded:", db.conn.execute(
        "SELECT independence FROM reviews WHERE reviewer=?", (cl,)).fetchone()[0])
except OpError as e:
    print("refused:", e)

print("\n== F-7: a task for C-1 is completed by a result about C-2 ==")
c1, c2 = claim("first synthetic claim", ge), claim("second synthetic claim", ge)
t = S("task_create", {"task_type": "COUNTEREXAMPLE_SEARCH", "target_claim": c1,
                      "research_question": "find a counterexample for the first claim"},
      actor=me).handles[0]
S("task_claim", {"task": t}, actor=me, via=[gp])
ih = tasks.find(db.conn, t)["input_hash"]
try:
    r = S("task_submit", {"task": t, "input_hash": ih, "result": {
        "op": "raise_objection", "payload": {"target": c2, "kind": "counterexample",
                                             "severity": "major",
                                             "text": "objection about the OTHER claim"}}},
          actor=me, via=[gp])
    st = tasks.task_state(db.conn, tasks.find(db.conn, t))
    about = [x[0] for x in db.conn.execute(
        "SELECT claim FROM objections WHERE handle=?", (st["result_reference"],))]
    print(f"{t} (target {c1}) status {st['status']}, result {st['result_reference']} "
          f"is about {about}")
except OpError as e:
    print("refused:", e)

print("\n== F-8: an embargoed task is readable via task_pack() ==")
c3 = claim("third synthetic claim", ge)
S("open_review", {"target": c3, "reviewers": [cl, gp]}, actor=me)
t3 = S("task_create", {"task_type": "COUNTEREXAMPLE_SEARCH", "target_claim": c3,
                       "research_question": "LEAK: the author suspects a sign error"},
       actor=me, via=[ge]).handles[0]
listed = [x["task_id"] for x in tasks.list_tasks(db.conn)]
print(f"{t3} in task list for anonymous reader: {t3 in listed}")
try:
    pack = tasks.task_pack(db.conn, t3)
    print("task_pack() returns:", pack["research_question"])
except Exception as e:
    print("task_pack refused:", type(e).__name__, e)
print("status of", c3, query.get(db.conn, c3)["epistemic_status"])
