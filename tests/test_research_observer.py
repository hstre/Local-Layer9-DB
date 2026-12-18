"""ADR-0012 §8, decision on §5 question 5: the research harness as the second observer.
Simulated models only; no network, no cost."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from layer9db import Layer9
from layer9db.activity import COVERED, REFUTED, UNDECIDABLE, Activity, export
from layer9db.research import observer, runner, simulate
from layer9db.research.models import Budget, ModelError, SimulatedClient
from layer9db.research.orchestrator import ResearchRun, RunConfig

from .conftest import make_clock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import apply_activity_proposal  # noqa: E402

CASES = ROOT / "research/cases/controlled-v1.json"
REVIEWERS = ["openai/gpt-6-luna", "anthropic/claude-haiku-5.5", "deepseek/deepseek-v4.1-flash"]
FORMULATOR = "qwen/qwen3.8-flash"


def _run(tmp_path, responder=None, name="node"):
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"][:2]
    budget = Budget(1.0, {m: (0.0, 0.0) for m in [*REVIEWERS, FORMULATOR]})
    client = observer.ObservingClient(SimulatedClient(budget, responder or simulate.responder(
        REVIEWERS, simulate.PLAN_CONTROLLED_V1)))
    db = Layer9(tmp_path / name, clock=make_clock())
    run = ResearchRun(db, client, RunConfig(reviewers=REVIEWERS, formulator=FORMULATOR))
    run.run(cases)
    prop = observer.proposal(client.calls, db.conn, run_id="t", question="Testlauf",
                             operator=run.operator, harness=run.harness,
                             models=run.result.models, real=False)
    return db, run, client, prop


def _ops(prop, op):
    return [o for o in prop["activity_ops"] if o["op"] == op]


def test_every_call_is_one_monitored_session_without_prompt_text(tmp_path):
    db, run, client, prop = _run(tmp_path)
    n = len(client.calls)
    assert n == len(client.inner.seen) > 0
    assert len(_ops(prop, "session_open")) == len(_ops(prop, "delivered")) == n
    assert len(_ops(prop, "processed")) == n and not _ops(prop, "cost")  # simulated: no cost
    for close in _ops(prop, "session_close"):
        assert close["payload"]["count"] == 2
    assert all(o["actor"] == run.harness for o in prop["activity_ops"]
               if o["op"] not in ("register_observer", "define_order"))
    text = json.dumps(prop, ensure_ascii=False)
    some_prompt = client.inner.seen[0][2][-1]["content"]
    assert some_prompt[:80] not in text                     # hashes and sizes only
    order = _ops(prop, "define_order")[0]["payload"]
    assert set(order["participants"]) == set(run.result.models.values())
    assert order["claims"]                                  # blind-round hiding applies to them
    vs = apply_activity_proposal.apply(db, tmp_path / "act", prop)
    assert vs == []                                         # no declarations yet, no verdicts
    db.close()


def test_the_proposal_is_replay_stable(tmp_path):
    db1, _, _, p1 = _run(tmp_path, name="a")
    db2, _, _, p2 = _run(tmp_path, name="b")
    assert p1["activity_ops"] == p2["activity_ops"]
    db1.close()
    db2.close()


def test_a_failed_call_is_recorded_as_failed_never_as_delivered(tmp_path):
    good = simulate.responder(REVIEWERS, simulate.PLAN_CONTROLLED_V1)

    def responder(model, messages, purpose):
        if model == REVIEWERS[1] and purpose.endswith("Erstbeitrag"):
            raise ModelError("HTTP 503")
        return good(model, messages, purpose)

    db, _, client, prop = _run(tmp_path, responder)
    failed = _ops(prop, "failed")
    assert failed and all("HTTP 503" in f["payload"]["error"] for f in failed)
    sessions = {f["payload"]["session"] for f in failed}
    assert not any(o["payload"].get("session") in sessions
                   for o in _ops(prop, "delivered") + _ops(prop, "processed"))
    apply_activity_proposal.apply(db, tmp_path / "act", prop)
    db.close()


def test_a_models_reading_claim_is_judged_by_the_harness_evidence(tmp_path):
    db, run, client, prop = _run(tmp_path)
    apply_activity_proposal.apply(db, tmp_path / "act", prop)
    m = run.result.models[REVIEWERS[0]]
    mine = next(c for c in client.calls if c["model"] == REVIEWERS[0])
    other = next(c for c in client.calls if c["model"] == REVIEWERS[1]
                 and c["prompt_sha256"] not in {x["prompt_sha256"] for x in client.calls
                                                if x["model"] == REVIEWERS[0]})

    def item(c):
        return {"kind": "read", "level": "processed",
                "resource": {"rid": f"prompt/{c['prompt_sha256'][:16]}",
                             "sha256": c["prompt_sha256"]}}

    act = Activity(tmp_path / "act", db)
    try:
        act.submit("work_claim", {"order": "RUN-t", "items": [item(mine), item(other)]}, actor=m)
        verdicts = export(act)["verdicts"]
        by_level = [(v["level"], v["verdict"]) for v in verdicts]
        # its own prompt: delivered and answered; another model's prompt: never delivered to it
        # on a completely observed channel; "processed" is never complete, so not refutable
        assert by_level == [("delivered", COVERED), ("processed", COVERED),
                            ("delivered", REFUTED), ("processed", UNDECIDABLE)]
        pub = json.dumps(export(act, view="public"), ensure_ascii=False)
        assert "Prompt (" not in pub                       # unreleased labels stay hidden
    finally:
        act.close()
        db.close()


def test_the_runner_refuses_an_activity_output_inside_the_public_repository(tmp_path):
    rc = runner.main(["simulate", "--cases", str(CASES), "--config",
                      str(ROOT / "research/config.json"), "--home", str(tmp_path / "n"),
                      "--activity-out", str(ROOT / "activity-test"), "--report",
                      str(tmp_path / "r.md")])
    assert rc == 2 and not (ROOT / "activity-test").exists()
    assert not (tmp_path / "n").exists()
