"""Journal-based task management (ADR-0004 §3). Synthetic data only."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from layer9db import Layer9, OpError, query, tasks

from .conftest import World


class Clock:
    """A controllable journal clock (microsecond steps, plus explicit jumps)."""

    def __init__(self):
        self.now = datetime(2026, 12, 16, 10, 0, 0)

    def __call__(self):
        self.now += timedelta(microseconds=1)
        return self.now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    def advance(self, hours):
        self.now += timedelta(hours=hours)


@pytest.fixture
def tw(tmp_path):
    clock = Clock()
    w = World.__new__(World)
    w.root = tmp_path / "l9"
    w.db = Layer9(w.root, clock=clock)
    h = w.db.submit("register_identity", {"kind": "human", "label": "admin"}, actor=None).handle
    w.human = h

    def llm(label, fam):
        return w.db.submit("register_identity", {"kind": "llm", "label": label,
                                                 "model_family": fam}, actor=h).handle
    w.claude, w.gpt, w.gemini = llm("claude", "anthropic"), llm("gpt", "openai"), \
        llm("gemini", "google")
    w.expert = w.db.submit("register_identity", {"kind": "human", "label": "b"}, actor=h).handle
    w.clock = clock
    yield w
    w.db.close()


def as_(w, who, op, payload):
    """Submit as ``who``: an LLM is relayed by the human (it is never the actor)."""
    if who in (w.human, w.expert):
        return w.db.submit(op, payload, actor=who)
    return w.db.submit(op, payload, actor=w.human, via=[who])


def state(w, ref):
    t = tasks.find(w.db.conn, ref)
    return tasks.task_state(w.db.conn, t)


def proposed(w, who=None, **kw):
    payload = {"task_type": "COUNTEREXAMPLE_SEARCH",
               "research_question": "search a counterexample for the synthetic claim", **kw}
    return as_(w, who or w.human, "task_create", payload).handles[0]


def objection_result(text="synthetic counterexample n = 3", target=None):
    return {"op": "raise_objection", "payload": {"target": target, "kind": "counterexample",
                                                 "severity": "major", "text": text}}


@pytest.fixture
def claim(tw):
    a = tw.assumption()
    return as_(tw, tw.claude, "claim", {"statement": "the synthetic sum is finite",
                                        "category": "MODEL", "modality": "hypothesis",
                                        "assumptions": [a]}).handle


def accept(tw, h):
    tw.op("accept", {"target": h})


def submit(w, who, task, result, request_id=None):
    t = tasks.find(w.db.conn, task)
    return as_(w, who, "task_submit", {"task": task, "input_hash": t["input_hash"],
                                       "request_id": request_id, "result": result})


# ── creation, open initiative, no self-review ────────────────────────────────────────────────

def test_any_identity_may_propose_a_task_and_duplicates_are_refused(tw, claim):
    t = proposed(tw, tw.gemini, target_claim=claim)
    assert t.startswith("W-")
    with pytest.raises(OpError, match="duplicate"):
        proposed(tw, tw.gpt, target_claim=claim)
    view = next(x for x in tasks.list_tasks(tw.db.conn) if x["task_id"] == t)
    assert view["created_by"] == tw.gemini and view["status"] == "open"


def test_authors_of_claim_and_task_cannot_take_a_checking_task(tw, claim):
    t = proposed(tw, tw.gpt, target_claim=claim)
    (row,) = [x for x in tasks.list_tasks(tw.db.conn) if x["task_id"] == t]
    excluded = set(row["excluded_reviewers"])
    assert {tw.claude, tw.gpt} <= excluded            # claim author, task author
    for who in (tw.claude, tw.gpt):
        with pytest.raises(OpError, match="excluded"):
            as_(tw, who, "task_claim", {"task": t})
    as_(tw, tw.gemini, "task_claim", {"task": t})


def test_eligible_families_and_dependencies(tw, claim):
    first = proposed(tw, target_claim=claim)
    second = proposed(tw, target_claim=claim, research_question="second synthetic search",
                      eligible_model_families=["google"], dependencies=[first])
    with pytest.raises(OpError, match="not_eligible"):
        as_(tw, tw.gpt, "task_claim", {"task": second})
    with pytest.raises(OpError, match="dependency_open"):
        as_(tw, tw.gemini, "task_claim", {"task": second})
    as_(tw, tw.gpt, "task_claim", {"task": first})
    submit(tw, tw.gpt, first, objection_result(target=claim))
    as_(tw, tw.gemini, "task_claim", {"task": second})


# ── concurrency, leases, retries ────────────────────────────────────────────────────────────

def test_concurrent_claims_first_one_wins(tw, claim):
    t = proposed(tw, target_claim=claim)
    as_(tw, tw.gemini, "task_claim", {"task": t})
    n = sum(1 for _ in tw.db.journal.records())
    with pytest.raises(OpError, match="already_claimed"):
        as_(tw, tw.expert, "task_claim", {"task": t})
    assert sum(1 for _ in tw.db.journal.records()) == n      # refused: nothing written
    assert state(tw, t)["assigned_to"] == tw.gemini


def test_lease_expires_by_journal_time_and_task_reopens(tw, claim):
    t = proposed(tw, target_claim=claim)
    as_(tw, tw.gemini, "task_claim", {"task": t, "lease_hours": 2})
    tw.clock.advance(3)
    # nothing has been journaled since: by journal time the lease is still running
    assert state(tw, t)["status"] == "claimed"
    tw.assumption("an unrelated synthetic premise")          # any later record moves time
    assert state(tw, t)["status"] == "expired"
    with pytest.raises(OpError, match="not_holder"):          # aborted session cannot submit
        submit(tw, tw.gemini, t, objection_result(target=claim))
    as_(tw, tw.expert, "task_claim", {"task": t})
    assert state(tw, t)["assigned_to"] == tw.expert and state(tw, t)["attempts"] == 2


def test_renew_release_and_lease_limit(tw, claim):
    t = proposed(tw, target_claim=claim)
    as_(tw, tw.gemini, "task_claim", {"task": t, "lease_hours": 24})
    tw.clock.advance(20)
    as_(tw, tw.gemini, "task_renew", {"task": t, "lease_hours": 24})
    tw.clock.advance(20)
    with pytest.raises(OpError, match="lease_limit"):
        as_(tw, tw.gemini, "task_renew", {"task": t, "lease_hours": 48})
    with pytest.raises(OpError, match="not_holder"):
        as_(tw, tw.expert, "task_release", {"task": t, "reason": "not mine"})
    with pytest.raises(OpError, match="release reason"):
        as_(tw, tw.gemini, "task_release", {"task": t, "reason": "ok"})
    as_(tw, tw.gemini, "task_release", {"task": t, "reason": "synthetic: out of time"})
    assert state(tw, t)["status"] == "open"


def test_repeated_failures_mark_a_task_stalled(tw, claim):
    t = proposed(tw, target_claim=claim)
    for who in (tw.gemini, tw.expert, tw.gemini):
        as_(tw, who, "task_claim", {"task": t, "lease_hours": 1})
        tw.clock.advance(2)
        tw.assumption(f"synthetic tick {who} {tw.clock.now}")
    assert state(tw, t)["status"] == "stalled"


def test_overdue_is_reported_against_journal_time(tw, claim):
    t = proposed(tw, target_claim=claim, deadline="2026-12-16T12:00:00.000000Z")
    assert not state(tw, t)["overdue"]
    tw.clock.advance(5)
    tw.assumption("synthetic tick")
    assert state(tw, t)["overdue"] and state(tw, t)["status"] == "open"


# ── submission ──────────────────────────────────────────────────────────────────────────────

def test_submission_runs_the_result_op_atomically_and_is_idempotent(tw, claim):
    t = proposed(tw, target_claim=claim)
    as_(tw, tw.gemini, "task_claim", {"task": t})
    r = submit(tw, tw.gemini, t, objection_result(target=claim), request_id="req-1")
    o = next(h for h in r.handles if h.startswith("O-"))
    assert state(tw, t)["status"] == "done" and state(tw, t)["result_reference"] == o
    obj = query.get(tw.db.conn, claim)["objections"][0]
    assert obj["handle"] == o and obj["raised_by"] == tw.gemini   # author from the chain
    again = submit(tw, tw.gemini, t, objection_result(target=claim), request_id="req-1")
    assert any("duplicate submission" in n for n in again.notes)
    assert len(query.get(tw.db.conn, claim)["objections"]) == 1
    with pytest.raises(OpError, match="already_done"):
        submit(tw, tw.gemini, t, objection_result("a different result", target=claim))


def test_submission_checks_input_hash_result_type_and_governance(tw, claim):
    t = proposed(tw, target_claim=claim)
    as_(tw, tw.gemini, "task_claim", {"task": t})
    with pytest.raises(OpError, match="input_mismatch"):
        as_(tw, tw.gemini, "task_submit", {"task": t, "input_hash": "sha256:0",
                                           "result": objection_result(target=claim)})
    with pytest.raises(OpError, match="bad_result"):
        submit(tw, tw.gemini, t, {"op": "claim", "payload": {"statement": "x"}})
    with pytest.raises(OpError, match="bad_result"):
        submit(tw, tw.gemini, t, {"op": "accept", "payload": {"target": claim}})
    assert state(tw, t)["status"] == "claimed"


def test_stale_input_supersedes_the_task(tw, claim):
    accept(tw, claim)
    t = proposed(tw, target_claim=claim)
    as_(tw, tw.gemini, "task_claim", {"task": t})
    tw.op("deprecate", {"target": claim, "reason": "synthetic: replaced"})
    with pytest.raises(OpError, match="stale_input"):
        submit(tw, tw.gemini, t, objection_result(target=claim))


def test_cancel_is_administrative(tw, claim):
    t = proposed(tw, target_claim=claim)
    with pytest.raises(OpError, match="governance"):
        as_(tw, tw.gemini, "task_cancel", {"task": t, "reason": "r"})
    tw.op("task_cancel", {"task": t, "reason": "synthetic: no longer needed"})
    assert state(tw, t)["status"] == "cancelled"


# ── derived tasks ───────────────────────────────────────────────────────────────────────────

def test_blind_round_yields_one_reserved_task_per_planned_reviewer(tw, claim):
    accept(tw, claim)
    rnd = tw.open(claim, [tw.gpt, tw.gemini]).handle
    blind = [x for x in tasks.list_tasks(tw.db.conn) if x["task_type"] == "BLIND_REVIEW"]
    assert [(x["task_id"], x["eligible_agents"], x["visibility"]) for x in blind] == [
        (None, [tw.gpt], "blind"), (None, [tw.gemini], "blind")]
    key = blind[0]["task_key"]
    with pytest.raises(OpError, match="not_eligible"):
        as_(tw, tw.gemini, "task_claim", {"task": key})
    r = as_(tw, tw.gpt, "task_claim", {"task": key})
    t = r.handles[0]
    assert any("materialised" in n for n in r.notes)
    pack = tasks.task_pack(tw.db.conn, t)
    assert pack["input"]["round"] == rnd and pack["result_ops"] == ["submit_review"]
    res = submit(tw, tw.gpt, t, {"op": "submit_review", "payload": {
        "round": rnd, "stage": "initial", "verdict": "support",
        "packet_hash": tw.packet_hash(rnd),
        "rationale": "gpt derives it from the premises",
        "derivation": {"kind": "own", "steps": ["gpt step 1", "gpt step 2"]},
        "independence_statement": "synthetic: only the packet"}})
    v = next(h for h in res.handles if h.startswith("V-"))
    assert state(tw, t)["status"] == "done"
    # the review is sealed like any blind review: other readers do not see it
    with pytest.raises(Exception, match="sealed"):
        from layer9db import packets
        packets.read_review(tw.db.conn, v, reader=tw.gemini)
    open_blind = [x for x in tasks.list_tasks(tw.db.conn, status="open")
                  if x["task_type"] == "BLIND_REVIEW"]
    assert [x["eligible_agents"] for x in open_blind] == [[tw.gemini]]


def test_blind_review_task_must_concern_its_round(tw, claim):
    accept(tw, claim)
    rnd = tw.open(claim, [tw.gpt]).handle
    key = tasks.list_tasks(tw.db.conn)[0]["task_key"]
    t = as_(tw, tw.gpt, "task_claim", {"task": key}).handles[0]
    with pytest.raises(OpError, match="round"):
        submit(tw, tw.gpt, t, {"op": "submit_review", "payload": {"round": "R-99"}})
    assert rnd == "R-1"


def test_proposed_task_on_a_frozen_claim_is_embargoed(tw, claim):
    accept(tw, claim)
    tw.open(claim, [tw.gpt, tw.gemini])
    t = proposed(tw, tw.expert, target_claim=claim,
                 research_question="synthetic: is there a hidden flaw?")
    ids = lambda reader=None: [x["task_id"] for x in tasks.list_tasks(  # noqa: E731
        tw.db.conn, reader=reader)]
    assert t not in ids() and t not in ids(tw.gpt)
    assert t in ids(tw.expert)


def test_task_state_is_rebuilt_deterministically(tw, claim):
    accept(tw, claim)
    t = proposed(tw, target_claim=claim)    # before the freeze: not embargoed
    tw.open(claim, [tw.gpt, tw.gemini])
    as_(tw, tw.expert, "task_claim", {"task": t})
    before = tasks.list_tasks(tw.db.conn)
    tw.db.rebuild()
    assert tasks.list_tasks(tw.db.conn) == before
