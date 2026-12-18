"""The research harness as the second activity observer (ADR-0012 §8, decision on §5 question 5).

The harness builds every prompt and receives every answer. A model behind the API is called
statelessly, without tools: whatever reaches it in a call passes through the harness. So the
harness can observe, as technical evidence:

* ``delivered`` — the exact prompt of an attempt that got a response (hash, size in bytes,
  never its text);
* ``processed`` — the answer the model returned to exactly that prompt (its hash): an output that
  rests on the delivered material, never a claim of understanding;
* ``failed`` — an attempt that brought no usable answer (HTTP or network error, empty answer,
  output limit), or a call the budget refused;
* ``cost`` — the cost the provider reported for an attempt (real runs only).

The unit is the *attempt*, not the call (F-27): the client retries inside one call (server
errors, network errors, an output limit with a doubled limit), and each retry is activity and
cost of its own. A client lists its attempts (``Completion.attempts`` / ``exc.attempts``); a
client that does not is recorded with no channel claimed complete. The cost channel of a
session is complete only if every attempt's cost was reported by the provider
(``cost_source == "api_response"``); a listed-price estimate or a booked worst case is never
recorded as a cost.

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
from .models import Call, Client, Completion


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ObservingClient(Client):
    """Wraps a client; records every call with all its attempts (prompt hash and size, answer
    hash, errors, costs and where they come from)."""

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
            rec["error"] = f"{type(exc).__name__}: {exc}"
            rec["attempts"] = _attempts(getattr(exc, "attempts", None))
            with self._lock:
                self.calls.append(rec)
            raise
        rec["answer_sha256"] = _sha(c.text.encode("utf-8"))
        rec["attempts"] = _attempts(c.attempts or None)
        with self._lock:
            self.calls.append(rec)
        return c


ANSWERED = ("api_response", "listed_price", "simulated")   # a response came back


def _attempts(calls: list[Call] | None) -> list[dict[str, Any]] | None:
    """The attempts as the client listed them; None if it listed none (then unknown)."""
    if calls is None:
        return None
    return [{"n": i, "ok": a.ok, "error": a.error, "finish_reason": a.finish_reason,
             "answered": a.cost_source in ANSWERED, "cost_usd": a.cost_usd,
             "cost_source": a.cost_source} for i, a in enumerate(calls, 1)]


def proposal(calls: list[dict[str, Any]], conn: sqlite3.Connection, *, run_id: str,
             question: str, operator: str, harness: str, models: dict[str, str],
             real: bool) -> dict[str, Any]:
    """The activity proposal of one research run, against the run's own node."""
    order = f"RUN-{run_id}"
    claims = [r[0] for r in conn.execute("SELECT handle FROM nodes WHERE type='claim' "
                                         "ORDER BY created_seq")]
    # parallel calls finish in any order: a fixed order keeps the proposal replay-stable
    calls = sorted(calls, key=lambda c: (c["purpose"], c["model"], c["prompt_sha256"],
                                         c.get("answer_sha256") or "", c.get("error") or "",
                                         canonical_json(c.get("attempts"))))
    unrecorded = [c for c in calls if c["model"] not in models]
    calls = [c for c in calls if c["model"] in models]
    channels = {"delivered": "complete", "processed": "partial"}
    if real:
        channels["cost"] = "complete"
    ops: list[dict[str, Any]] = [
        {"op": "register_observer", "actor": operator, "if_absent": True,
         "payload": {"identity": harness, "channels": channels}},
    ]
    seen: set[str] = set()
    for c in calls:
        if any(a["answered"] for a in c["attempts"] or []) \
                and c["prompt_sha256"] not in seen:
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
    n_attempts = 0
    incomplete_cost = 0
    for n, c in enumerate(calls, 1):
        session = f"{order}-call-{n}"
        res = {"rid": f"prompt/{c['prompt_sha256'][:16]}", "sha256": c["prompt_sha256"]}
        whole = [[1, max(1, c["prompt_bytes"])]]
        attempts = c["attempts"]
        events: list[dict[str, Any]] = []
        if attempts is None:
            # the client did not list its attempts: what happened inside the call is unknown,
            # so no channel of this session is claimed complete
            complete: list[str] = []
            events.append({"op": "failed" if c.get("error") else "processed", "payload": (
                {"session": session, "step": c["purpose"],
                 "error": "attempts not listed by the client; " + c.get("error", "")[:250]}
                if c.get("error") else
                {"session": session, "resource": res, "ranges": whole,
                 "output_sha256": c["answer_sha256"]})})
            if not c.get("error"):
                events.insert(0, {"op": "delivered", "payload": {
                    "session": session, "resource": res, "ranges": whole, "truncated": False}})
        else:
            complete = ["delivered"]
            cost_known = all(a["cost_source"] == "api_response" for a in attempts)
            if real and cost_known:
                complete.append("cost")
            elif real:
                incomplete_cost += 1
            last = len(attempts)
            for a in attempts:
                n_attempts += 1
                if a["answered"]:
                    events.append({"op": "delivered", "payload": {
                        "session": session, "resource": res, "ranges": whole,
                        "truncated": False, "attempt": a["n"]}})
                if a["ok"] and a["n"] == last and c.get("answer_sha256"):
                    events.append({"op": "processed", "payload": {
                        "session": session, "resource": res, "ranges": whole,
                        "output_sha256": c["answer_sha256"], "attempt": a["n"]}})
                else:
                    events.append({"op": "failed", "payload": {
                        "session": session, "step": f"{c['purpose']} · Versuch {a['n']}",
                        "error": (a["error"] or "no usable answer")[:300],
                        "attempt": a["n"]}})
                if real and a["cost_source"] == "api_response":
                    events.append({"op": "cost", "payload": {
                        "session": session, "amount": a["cost_usd"], "currency": "USD",
                        "source": "api_response", "attempt": a["n"]}})
            if c.get("error") and not attempts:
                # refused before any attempt (budget): nothing left the harness
                events.append({"op": "failed", "payload": {
                    "session": session, "step": c["purpose"], "error": c["error"][:300]}})
        ops.append({"op": "session_open", "actor": harness,
                    "payload": {"session": session, "participant": models[c["model"]],
                                "order": order, "complete": complete}})
        ops += [{"actor": harness, **e} for e in events]
        ops.append({"op": "session_close", "actor": harness,
                    "payload": {"session": session, "count": len(events)}})
    return {
        "about": ("Tätigkeitsvorschlag (ADR-0012): Der Forschungs-Harness als Beobachter. Je "
                  "Modellaufruf eine Sitzung, darin jeder einzelne Versuch: ausgelieferter "
                  "Prompt (Hash, Größe), Antwort (Hash), Fehler, vom Anbieter gemeldete Kosten. "
                  "Kein Prompt-Text. Gehört in das private Tätigkeitsjournal zum Knoten dieses "
                  "Laufs; anwenden nur nach Freigabe."),
        "run": run_id, "calls": len(calls), "attempts": n_attempts,
        # sessions whose cost channel is not complete (an attempt without reported cost)
        "sessions_without_complete_cost": incomplete_cost,
        "main_ops": [], "activity_ops": ops,
        # calls to a model that never got an identity in the run (e.g. refused for lack of a
        # price): reported, not invented as sessions
        "unrecorded": [{k: c[k] for k in ("model", "purpose", "error") if k in c}
                       for c in unrecorded],
    }
