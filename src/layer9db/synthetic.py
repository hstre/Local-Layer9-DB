"""Synthetic end-to-end research run (ADR-0005 §5). Simulated model answers, no API calls.

From the creation of the tasks to the final epistemic status:

1. a simulated author model proposes a claim; the administrator accepts it and opens a *sealed*
   review round with three reviewers of different model families;
2. the round yields one BLIND_REVIEW task per reviewer; each simulated reviewer claims its task,
   writes its review from the task pack alone, seals it (HPKE + commitment) and hands it in;
3. the automation identity decrypts in memory, verifies every commitment and discloses;
4. the ANTI_DELPHI tasks follow; each reviewer cross-examines the others and revises;
5. the automation closes the round; the status is derived by the rules, as always.

Everything is synthetic: the claim, the reviews, the model identities and the key pair (made
in memory for the run, never stored). Scenarios:

* ``agree`` — three supporting reviews;
* ``dissent`` — one reviewer refutes with an objection, the others rebut it;
* ``corrupt`` — one reviewer's ciphertext is damaged in transit; the reveal fails, the round
  stays sealed, a human authorises a premature disclosure, and the result cannot validate;
* ``wrong_key`` — one reviewer encrypts to a foreign key; same consequence as ``corrupt``.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from . import access, automation, query, sealing, tasks
from .engine import Layer9

SCENARIOS = ("agree", "dissent", "corrupt", "wrong_key")


class JournalClock:
    """Deterministic journal time: one microsecond per record, explicit jumps for waiting."""

    def __init__(self, start: str = "2026-12-16T09:00:00"):
        self.now = datetime.fromisoformat(start)

    def __call__(self) -> str:
        self.now += timedelta(microseconds=1)
        return self.now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    def advance(self, hours: float) -> None:
        self.now += timedelta(hours=hours)


class SimulatedModel:
    """A deterministic stand-in for a model behind the task interface. It sees only what the
    task pack and the access rules give it, exactly like a real agent would."""

    def __init__(self, db: Layer9, relay: str, handle: str, family: str):
        self.db, self.relay, self.handle, self.family = db, relay, handle, family

    def submit(self, op: str, payload: dict[str, Any]):
        return self.db.submit(op, payload, actor=self.relay, via=[self.handle])

    def initial_review(self, pack: dict[str, Any], verdict: str) -> dict[str, Any]:
        claim = pack["input"]
        review: dict[str, Any] = {
            "round": claim["round"], "stage": "initial", "verdict": verdict,
            "packet_hash": claim["packet_hash"],
            "rationale": f"{self.family} (simulated): checked the statement against its "
                         "premises and the boundary case",
            "derivation": {"kind": "own", "steps": [
                f"{self.family}: restate the premises of the synthetic claim",
                f"{self.family}: bound the partial sums by the geometric series",
                f"{self.family}: conclude {'convergence' if verdict != 'refute' else 'a gap'}"]},
            "independence_statement": "simulated: fresh context, only the task pack was shown",
        }
        if verdict == "refute":
            review["objections"] = [{
                "kind": "logical_gap", "severity": "major",
                "text": "simulated: the comparison test needs non-negative terms, which the "
                        "premises do not state"}]
        return review

    def revision(self, rnd: str, verdict: str) -> dict[str, Any]:
        conn = self.db.conn
        mine = access.visible_reviews(conn, "round=? AND reviewer=?", (rnd, self.handle),
                                      reader=self.handle)[-1]
        others = access.visible_reviews(conn, "round=? AND stage='initial' AND reviewer!=?",
                                        (rnd, self.handle), reader=self.handle)
        open_obj = [o for o in access.visible_objections(
            conn, "round=? AND raised_by!=?", (rnd, self.handle), reader=self.handle)]
        body = json.loads(mine["body_json"])
        return {
            "round": rnd, "stage": "revision", "verdict": verdict, "revises": mine["handle"],
            "rationale": body["rationale"],
            "cross_examination": {
                "examined": [{"review": v["handle"],
                              "finding": "holds" if v["verdict"] == "support" else "unclear",
                              "note": f"{self.family} (simulated) re-traced the steps of "
                                      f"{v['handle']}"} for v in others],
                "weaknesses_sought": ["simulated: checked each use of a premise"],
                "counterarguments_considered": ["simulated: tried alternating signs"],
                "common_failure_modes": ["simulated: all reviewers misreading the scope"],
                "remaining_objections": [],
                "verdict_reason": "simulated: the own derivation and the others' agree on the "
                                  "decisive step",
            },
            "responses": [{"objection": o["handle"], "stance": "rebut",
                           "reason": "simulated: the premise 'terms are probabilities' implies "
                                     "non-negative terms"} for o in open_obj],
        }


def _corrupt(ciphertext: str) -> str:
    """Flip bits in the middle of a ciphertext (a transport or storage error)."""
    i = len(ciphertext) // 2
    ch = "A" if ciphertext[i] != "A" else "B"
    return ciphertext[:i] + ch + ciphertext[i + 1:]


def run(root: str | Path, scenario: str = "agree") -> dict[str, Any]:
    """Run one scenario in a fresh node at ``root``; return a plaintext-free report."""
    if scenario not in SCENARIOS:
        raise ValueError(f"scenario must be one of {SCENARIOS}")
    clock = JournalClock()
    db = Layer9(root, clock=clock)
    log: list[str] = []
    S = db.submit
    admin = S("register_identity", {"kind": "human", "label": "synthetic administrator"},
              actor=None).handle
    bot = S("register_identity", {"kind": "tool", "label": "synthetic automation",
                                  "automation": True}, actor=admin).handle

    def model(label: str, family: str) -> SimulatedModel:
        h = S("register_identity", {"kind": "llm", "label": f"simulated {label}",
                                    "model_family": family,
                                    "declared_model": f"{family}-simulated"},
              actor=admin).handle
        return SimulatedModel(db, admin, h, family)

    author = model("author", "mistral")
    reviewers = [model("reviewer A", "anthropic"), model("reviewer B", "openai"),
                 model("reviewer C", "google")]
    priv_text, pub_text = sealing.generate_keypair()      # in memory only, for this run
    priv = sealing.private_key(priv_text)
    del priv_text
    _, foreign_pub = sealing.generate_keypair()

    # 1. claim, acceptance, sealed round
    a = S("create", {"type": "assumption",
                     "statement": "synthetic: the terms are probabilities of disjoint events"},
          actor=admin).handle
    c = author.submit("claim", {
        "statement": "synthetic: the series of the terms converges", "category": "MODEL",
        "modality": "hypothesis", "assumptions": [a]}).handle
    S("accept", {"target": c}, actor=admin)
    rnd = S("open_review", {"target": c, "reviewers": [r.handle for r in reviewers],
                            "sealed": True, "dropout_rule": "premature_disclosure",
                            "min_reviews": 2}, actor=admin).handle
    log.append(f"{c} proposed by {author.handle}, accepted; sealed round {rnd} opened")

    # 2. blind phase via tasks
    verdicts = {r.handle: "support" for r in reviewers}
    if scenario == "dissent":
        verdicts[reviewers[2].handle] = "refute"
    secrets_in_memory: list[str] = []
    for r in reviewers:
        mine = [t for t in tasks.list_tasks(db.conn, reader=r.handle)
                if t["task_type"] == "BLIND_REVIEW" and t["eligible_agents"] == [r.handle]]
        key = mine[0]["task_key"]
        w = r.submit("task_claim", {"task": key}).handles[0]
        pack = tasks.task_pack(db.conn, w, reader=r.handle)
        assert pack["result_ops"] == ["commit_review"]
        review = r.initial_review(pack, verdicts[r.handle])
        secrets_in_memory.append(review["rationale"])
        target_pub = foreign_pub if (scenario == "wrong_key" and r is reviewers[1]) else pub_text
        sealed = sealing.seal(target_pub, pack["input"]["seal_context"], review)
        if scenario == "corrupt" and r is reviewers[1]:
            sealed["ciphertext"] = _corrupt(sealed["ciphertext"])
        r.submit("task_submit", {"task": w, "input_hash": pack["input_hash"],
                                 "request_id": f"{r.handle}-blind-1",
                                 "result": {"op": "commit_review",
                                            "payload": {"round": rnd, **sealed}}})
        clock.advance(2)
    journal_text = Path(root, "journal", "ops.jsonl").read_text()
    plaintext_before = any(s in journal_text for s in secrets_in_memory)
    log.append(f"{len(reviewers)} sealed reviews committed via tasks; plaintext in journal "
               f"before disclosure: {plaintext_before}")

    # 3. automatic disclosure
    rep = automation.step(db, bot, priv)
    log += [f"automation: {x['action']} {x['round']} → {x['result']}" for x in rep]
    attention = automation.attention(db.conn)
    if any(x["kind"] == "reveal_failed" for x in attention):
        log.append("attention: " + "; ".join(x["detail"] for x in attention
                                              if x["kind"] == "reveal_failed"))
        S("advance_review", {"round": rnd, "to": "anti_delphi", "premature": True,
                             "reason": "synthetic: one sealed review could not be verified; "
                                       "the remaining reviews are disclosed"}, actor=admin)
        log.append("human: premature disclosure authorised")
        rep = automation.step(db, bot, priv)
        log += [f"automation: {x['action']} {x['round']} → {x['result']}" for x in rep]

    # 4. anti-Delphi via tasks
    for r in reviewers:
        mine = [t for t in tasks.list_tasks(db.conn, reader=r.handle)
                if t["task_type"] == "ANTI_DELPHI" and t["eligible_agents"] == [r.handle]]
        if not mine:
            continue
        w = r.submit("task_claim", {"task": mine[0]["task_key"]}).handles[0]
        pack = tasks.task_pack(db.conn, w, reader=r.handle)
        r.submit("task_submit", {"task": w, "input_hash": pack["input_hash"],
                                 "request_id": f"{r.handle}-ad-1",
                                 "result": {"op": "submit_review",
                                            "payload": r.revision(rnd, verdicts[r.handle])}})
        clock.advance(1)

    # 5. automatic closing
    rep = automation.step(db, bot, priv)
    log += [f"automation: {x['action']} {x['round']} → {x['result']}" for x in rep]
    view = query.get(db.conn, c)
    phase = db.conn.execute("SELECT phase, blind_complete FROM rounds WHERE handle=?",
                            (rnd,)).fetchone()
    tasks_done = sorted({t["status"] for t in tasks.list_tasks(db.conn)
                         if t["task_id"] is not None})
    db.verify()
    before = query.get(db.conn, c)
    db.rebuild()
    rebuilt_equal = query.get(db.conn, c) == before
    report = {
        "scenario": scenario, "claim": c, "round": rnd, "phase": phase["phase"],
        "regular_disclosure": bool(phase["blind_complete"]),
        "epistemic_status": view["epistemic_status"], "flags": view["flags"],
        "plaintext_in_journal_before_disclosure": plaintext_before,
        "task_states": tasks_done, "rebuild_identical": rebuilt_equal,
        "journal_records": int(db.conn.execute(
            "SELECT value FROM meta WHERE key='seq'").fetchone()[0]),
        "log": log,
    }
    db.close()
    return report
