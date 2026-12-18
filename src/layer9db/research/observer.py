"""The research harness as the second activity observer (ADR-0012 §8, decision on §5 question 5).

The harness builds every prompt and receives every answer. A model behind the API is called
statelessly, without tools: whatever reaches it in a call passes through the harness. So the
harness can observe, as technical evidence:

* ``delivered`` — the exact prompt of a call (hash, size in bytes, never its text), complete;
* ``processed`` — the answer the model returned to exactly that prompt (its hash): an output that
  rests on the delivered material, never a claim of understanding;
* ``failed`` — a call that brought no answer (technical error, budget refusal);
* ``cost`` — the cost the provider reported for the call (real runs only).

``ObservingClient`` wraps the run's client and records each call; it changes nothing about the
call. ``proposal`` turns the record into an activity proposal for the run's node, applied with
``tools/apply_activity_proposal.py`` after approval. One session per call, ended with the
monitored event count. The prompt text itself never enters the proposal.

Limit, stated: the harness is a tool identity in the same process as the run. Its evidence is as
strong as the machine it runs on; the identity is declared, not signed (ADR-0012 §2.2).
"""

from __future__ import annotations

import hashlib
import sqlite3
import threading
from typing import Any

from ..canonical import canonical_json
from .models import Client, Completion


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ObservingClient(Client):
    """Wraps a client; records every call (prompt hash and size, answer hash, error, cost)."""

    def __init__(self, inner: Client):
        self.inner = inner
        self.name = inner.name
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def __getattr__(self, item: str) -> Any:       # budget, seen, … of the wrapped client
        return getattr(self.inner, item)

    def complete(self, model: str, messages: list[dict[str, str]], max_tokens: int,
                 purpose: str) -> Completion:
        prompt = canonical_json(messages).encode("utf-8")
        rec: dict[str, Any] = {"model": model, "purpose": purpose,
                               "prompt_sha256": _sha(prompt), "prompt_bytes": len(prompt)}
        try:
            c = self.inner.complete(model, messages, max_tokens, purpose)
        except Exception as exc:
            # whether a failed request reached the provider is unknown: never recorded as
            # delivered (a budget refusal certainly did not leave the harness)
            rec.update({"delivered": False, "error": f"{type(exc).__name__}: {exc}"})
            with self._lock:
                self.calls.append(rec)
            raise
        rec.update({"delivered": True, "answer_sha256": _sha(c.text.encode("utf-8")),
                    "finish_reason": c.call.finish_reason, "cost_usd": c.call.cost_usd})
        with self._lock:
            self.calls.append(rec)
        return c


def proposal(calls: list[dict[str, Any]], conn: sqlite3.Connection, *, run_id: str,
             question: str, operator: str, harness: str, models: dict[str, str],
             real: bool) -> dict[str, Any]:
    """The activity proposal of one research run, against the run's own node."""
    order = f"RUN-{run_id}"
    claims = [r[0] for r in conn.execute("SELECT handle FROM nodes WHERE type='claim' "
                                         "ORDER BY created_seq")]
    # parallel calls finish in any order: a fixed order keeps the proposal replay-stable
    calls = sorted(calls, key=lambda c: (c["purpose"], c["model"], c["prompt_sha256"],
                                         c.get("answer_sha256") or "", c.get("error") or ""))
    unrecorded = [c for c in calls if c["model"] not in models]
    calls = [c for c in calls if c["model"] in models]
    channels = {"delivered": "complete", "processed": "partial"}
    complete = ["delivered"]
    if real:
        channels["cost"] = "complete"
        complete.append("cost")
    ops: list[dict[str, Any]] = [
        {"op": "register_observer", "actor": operator, "if_absent": True,
         "payload": {"identity": harness, "channels": channels}},
    ]
    seen: set[str] = set()
    for c in calls:
        if c["delivered"] and c["prompt_sha256"] not in seen:
            seen.add(c["prompt_sha256"])
            ops.append({"op": "register_resource", "actor": harness, "if_absent": True,
                        "payload": {"rid": f"prompt/{c['prompt_sha256'][:16]}",
                                    "sha256": c["prompt_sha256"], "kind": "data",
                                    "unit": "byte", "size": max(1, c["prompt_bytes"]),
                                    "label": f"Prompt ({c['purpose']})"}})
    ops.append({"op": "define_order", "actor": operator,
                "payload": {"order": order, "question": question, "claims": claims,
                            "participants": {h: "observed_only"
                                             for h in sorted(set(models.values()))}}})
    for n, c in enumerate(calls, 1):
        session = f"{order}-call-{n}"
        res = {"rid": f"prompt/{c['prompt_sha256'][:16]}", "sha256": c["prompt_sha256"]}
        ops.append({"op": "session_open", "actor": harness,
                    "payload": {"session": session, "participant": models[c["model"]],
                                "order": order, "complete": complete}})
        events = []
        if c["delivered"]:
            events.append({"op": "delivered", "payload": {
                "session": session, "resource": res,
                "ranges": [[1, max(1, c["prompt_bytes"])]], "truncated": False}})
        if c.get("answer_sha256"):
            events.append({"op": "processed", "payload": {
                "session": session, "resource": res,
                "ranges": [[1, max(1, c["prompt_bytes"])]],
                "output_sha256": c["answer_sha256"]}})
        if c.get("error"):
            events.append({"op": "failed", "payload": {
                "session": session, "step": c["purpose"], "error": c["error"][:300]}})
        if real and c.get("cost_usd"):
            events.append({"op": "cost", "payload": {
                "session": session, "amount": c["cost_usd"], "currency": "USD",
                "source": "api_response"}})
        ops += [{"actor": harness, **e} for e in events]
        ops.append({"op": "session_close", "actor": harness,
                    "payload": {"session": session, "count": len(events)}})
    return {
        "about": ("Tätigkeitsvorschlag (ADR-0012): Der Forschungs-Harness als Beobachter. Je "
                  "Modellaufruf: ausgelieferter Prompt (Hash, Größe), Antwort (Hash), Fehler, "
                  "gemeldete Kosten. Kein Prompt-Text. Gehört in das private Tätigkeitsjournal "
                  "zum Knoten dieses Laufs; anwenden nur nach Freigabe."),
        "run": run_id, "calls": len(calls), "main_ops": [], "activity_ops": ops,
        # calls to a model that never got an identity in the run (e.g. refused for lack of a
        # price): reported, not invented as sessions
        "unrecorded": [{k: c[k] for k in ("model", "purpose", "error") if k in c}
                       for c in unrecorded],
    }
