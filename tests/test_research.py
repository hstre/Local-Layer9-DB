"""Autonomous research run without encryption (ADR-0006), tested with simulated models only."""

from __future__ import annotations

import io
import json
import re
import sqlite3
import urllib.error
from pathlib import Path

import pytest

from layer9db import Layer9
from layer9db.research import evaluate, prompts, report, runner, simulate
from layer9db.research.models import (
    Budget,
    BudgetExceeded,
    ModelError,
    OpenRouterClient,
    SimulatedClient,
)
from layer9db.research.orchestrator import ResearchRun, RunConfig

from .conftest import make_clock

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "research/cases/controlled-v1.json"
REFS = ROOT / "research/references/controlled-v1.references.json"
REVIEWERS = ["openai/gpt-6-luna", "anthropic/claude-haiku-5.5", "deepseek/deepseek-v4.1-flash"]
FORMULATOR = "qwen/qwen3.8-flash"


def _cases():
    return json.loads(CASES.read_text(encoding="utf-8"))["cases"]


def _run(tmp_path, responder=None, *, cases=None, cap=1.0, prices=None, cfg=None):
    cfg = cfg or RunConfig(reviewers=REVIEWERS, formulator=FORMULATOR)
    prices = prices or {m: (0.0, 0.0) for m in [*REVIEWERS, FORMULATOR]}
    budget = Budget(cap, prices)
    client = SimulatedClient(budget, responder or simulate.responder(
        REVIEWERS, simulate.PLAN_CONTROLLED_V1))
    db = Layer9(tmp_path / "node", clock=make_clock())
    run = ResearchRun(db, client, cfg)
    result = run.run(cases if cases is not None else _cases())
    return db, run, result, client, budget


def _status(result):
    return {c["label"]: c["status"] for c in result.claims}


# ── full simulated run ──────────────────────────────────────────────────────────────────────


def test_simulated_full_run_derives_status_by_rules(tmp_path):
    db, _, result, _, _ = _run(tmp_path)
    assert _status(result) == {
        "K1-a": "validated", "K2-a": "refuted", "K3-a": "contested", "K4-a": "validated",
        "K4-b": "contested", "K5-a": "open_insufficient_evidence"}
    assert not result.problems and result.stopped is None
    # every round was closed by the automation identity, not by a human
    for c in result.claims:
        assert c["phase"] == "closed"
        assert all(pm["initial"] and pm["final"] for pm in c["per_model"].values())
    db.verify()
    db.close()


def test_change_of_mind_is_recorded_with_reason(tmp_path):
    db, _, result, _, _ = _run(tmp_path)
    k2 = next(c for c in result.claims if c["label"] == "K2-a")
    gpt = k2["per_model"]["openai/gpt-6-luna"]
    assert gpt["initial"]["verdict"] == "support" and gpt["final"]["verdict"] == "refute"
    assert any(r["body"].get("change_reason") for r in gpt["revisions"])
    db.close()


def test_rebuild_reproduces_the_run(tmp_path):
    db, _, _, _, _ = _run(tmp_path)
    tables = ["nodes", "reviews", "objections", "links", "identities"]

    def snap():
        return {t: db.conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in tables}

    before = snap()
    db.rebuild()
    assert snap() == before
    db.close()


def test_formulator_is_registered_only_when_needed(tmp_path):
    db, _, result, _, _ = _run(tmp_path)
    assert FORMULATOR not in result.models
    db.close()


def test_free_question_uses_formulator_who_is_never_a_reviewer(tmp_path):
    cases = [{"id": "F1", "question": "Ist die gefragte Größe beschränkt?"}]
    db, _, result, client, _ = _run(tmp_path, simulate.responder(REVIEWERS), cases=cases)
    assert FORMULATOR in result.models
    (claim,) = result.claims
    assert claim["author"] == FORMULATOR
    assert FORMULATOR not in claim["per_model"]
    review_calls = [m for m, purpose, _ in client.seen if "Formulierung" not in purpose]
    assert FORMULATOR not in review_calls
    db.close()


def test_engine_refuses_the_author_as_reviewer(tmp_path):
    cfg = RunConfig(reviewers=REVIEWERS, formulator=FORMULATOR)
    budget = Budget(1.0, {m: (0.0, 0.0) for m in [*REVIEWERS, FORMULATOR]})
    db = Layer9(tmp_path / "node", clock=make_clock())
    run = ResearchRun(db, SimulatedClient(budget, simulate.responder(REVIEWERS)), cfg)
    run._model(FORMULATOR)
    c = run.as_model(FORMULATOR, "claim", {"statement": "x ist beschränkt", "category": "MODEL",
                                            "modality": "hypothesis"}).handle
    run.admin("accept", {"target": c})
    from layer9db.engine import OpError
    with pytest.raises(OpError):
        run.admin("open_review", {"target": c, "reviewers": [run.result.models[FORMULATOR],
                                                             run.result.models[REVIEWERS[0]],
                                                             run.result.models[REVIEWERS[1]]]})
    db.close()


def test_independence_is_only_declared(tmp_path):
    db, _, result, _, _ = _run(tmp_path)
    rows = db.conn.execute("SELECT DISTINCT independence FROM reviews").fetchall()
    assert {r[0] for r in rows} == {"declared"}
    db.close()


# ── blinding and references ────────────────────────────────────────────────────────────────


def test_initial_prompts_contain_no_other_review_and_no_model_name(tmp_path):
    db, _, _, client, _ = _run(tmp_path)
    initial = [(m, msgs) for m, purpose, msgs in client.seen if purpose.endswith("Erstbeitrag")]
    assert len(initial) == 3 * 5
    for _m, msgs in initial:
        text = "\n".join(x["content"] for x in msgs)
        assert not re.search(r"V-\d", text)
        for other in REVIEWERS:
            assert other not in text
            assert other.split("/")[0] not in text.lower().replace("openrouter", "")
    db.close()


def test_revision_prompts_name_reviews_only_by_handle(tmp_path):
    db, _, _, client, _ = _run(tmp_path)
    revisions = [msgs for _, purpose, msgs in client.seen if "Anti-Delphi" in purpose]
    assert revisions
    for msgs in revisions:
        text = "\n".join(x["content"] for x in msgs)
        assert "V-" in text
        for other in REVIEWERS:
            assert other not in text
    db.close()


def test_references_never_reach_a_model(tmp_path):
    refs = evaluate.load_references(REFS)
    db, _, _, client, _ = _run(tmp_path)
    everything = "\n".join(x["content"] for _, _, msgs in client.seen for x in msgs)
    for r in refs.values():
        assert r["explanation"] not in everything
        assert r["type"] not in everything
    assert "reference" not in everything.lower() and "Referenz" not in everything
    db.close()


@pytest.mark.parametrize("name", ["controlled-v1", "controlled-v2"])
def test_case_texts_do_not_hint_at_the_expected_outcome(name):
    text = (ROOT / f"research/cases/{name}.json").read_text(encoding="utf-8").lower()
    for word in ("falsch", "korrekt", "fehlerhaft", "zirkel", "unzureichend", "erwartet"):
        assert word not in text


def test_evaluation_counts_without_error_rate(tmp_path):
    db, _, result, _, _ = _run(tmp_path)
    ev = evaluate.compare(result, evaluate.load_references(REFS))
    assert ev["totals"]["n"] == 6
    assert ev["totals"]["process"] == 4 and ev["totals"]["process_no_verdict"] == 2
    text = report.render(result, Budget(1.0, {}), title="t", evaluation=ev, simulated=True)
    assert "keine Fehlerquote" in text and "SIMULIERT" in text
    assert "%" not in text.split("## Abgleich")[1]
    db.close()


# ── unusable answers, budget ───────────────────────────────────────────────────────────────


def test_unusable_answer_after_repair_is_reported_not_invented(tmp_path):
    good = simulate.responder(REVIEWERS, simulate.PLAN_CONTROLLED_V1)

    def responder(model, messages, purpose):
        if model == REVIEWERS[2] and "Erstbeitrag" in purpose:
            return "Ich habe keine Lust auf JSON."
        return good(model, messages, purpose)

    db, _, result, client, _ = _run(tmp_path, responder, cases=_cases()[:1])
    calls = [p for m, p, _ in client.seen if m == REVIEWERS[2]]
    assert calls[:2] == ["K1 Erstbeitrag", "K1 Erstbeitrag (Korrektur)"]
    (claim,) = result.claims
    assert claim["per_model"][REVIEWERS[2]]["initial"] is None
    # ADR-0007: the failure is recorded (no review, no verdict); the others go on
    assert claim["phase"] == "closed"
    assert any(REVIEWERS[2] in p for p in result.problems)
    assert claim["status"] == "incomplete_review"
    assert db.conn.execute("SELECT COUNT(*) FROM review_failures").fetchone()[0] == 1
    db.close()


def test_repaired_answer_is_used(tmp_path):
    good = simulate.responder(REVIEWERS, simulate.PLAN_CONTROLLED_V1)
    seen = set()

    def responder(model, messages, purpose):
        if model == REVIEWERS[0] and purpose.endswith("Erstbeitrag") and model not in seen:
            seen.add(model)
            return "kein JSON"
        return good(model, messages, purpose)

    db, _, result, _, _ = _run(tmp_path, responder, cases=_cases()[:1])
    assert result.claims[0]["status"] == "validated"
    db.close()


def test_budget_stops_before_overspending(tmp_path):
    prices = {m: (1e-6, 1e-5) for m in [*REVIEWERS, FORMULATOR]}
    db, _, result, _, budget = _run(tmp_path, cap=0.08, prices=prices)
    assert budget.spent_usd <= 0.08
    assert result.problems or result.stopped
    assert any("BUDGET" in p or "Budget" in p for p in [*result.problems,
                                                            result.stopped or ""])
    db.verify()
    db.close()


def test_budget_reserve_refuses_unknown_model():
    with pytest.raises(BudgetExceeded):
        Budget(1.0, {}).reserve("x/y", 10, 10)


def test_config_requires_three_families():
    with pytest.raises(ValueError):
        RunConfig(reviewers=["openai/a", "openai/b", "anthropic/c"]).check()
    with pytest.raises(ValueError):
        RunConfig(reviewers=REVIEWERS, anti_delphi_passes=3).check()
    with pytest.raises(ValueError):
        RunConfig(reviewers=REVIEWERS, formulator="openai/x").check()


# ── OpenRouter client (no network) ─────────────────────────────────────────────────────────


class _Fake(OpenRouterClient):
    def __init__(self, budget, answers):
        super().__init__(budget, key="sk-or-TESTKEY-never-shown", sleep=lambda s: None)
        self.answers, self.bodies = list(answers), []

    def _post(self, body):
        self.bodies.append(body)
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


def _ok(text, cost=0.001):
    return {"choices": [{"message": {"content": text}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50, "cost": cost}}


def _http(code):
    return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))


def test_openrouter_books_reported_cost_and_sends_fresh_context():
    b = Budget(1.0, {"m/a": (1e-6, 1e-6)})
    c = _Fake(b, [_ok("{}", cost=0.0042)])
    out = c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert out.text == "{}" and b.spent_usd == pytest.approx(0.0042)
    assert c.bodies[0]["messages"] == [{"role": "user", "content": "hi"}]
    assert c.bodies[0]["usage"] == {"include": True}


def test_openrouter_records_the_serving_provider():
    b = Budget(1.0, {"m/a": (1e-6, 1e-6)})
    resp = {**_ok("{}", cost=0.001), "provider": "DeepInfra"}
    c = _Fake(b, [resp, _ok("{}", cost=0.001)])
    c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert [x.provider for x in b.calls] == ["DeepInfra", None]   # absent: not invented


def test_openrouter_retries_then_gives_up_without_leaking_the_key():
    b = Budget(1.0, {"m/a": (1e-6, 1e-6)})
    c = _Fake(b, [_http(429), _http(503), _http(500)])
    with pytest.raises(ModelError) as exc:
        c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert "TESTKEY" not in str(exc.value) and "sk-or" not in str(exc.value)
    assert len(b.calls) == 3 and b.spent_usd == 0


def test_openrouter_client_error_is_not_retried():
    c = _Fake(Budget(1.0, {"m/a": (1e-6, 1e-6)}), [_http(400)])
    with pytest.raises(ModelError):
        c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert len(c.bodies) == 1


def test_openrouter_timeout_books_the_worst_case():
    b = Budget(1.0, {"m/a": (1e-6, 1e-5)})
    c = _Fake(b, [TimeoutError(), _ok("{}", cost=0.0)])
    c.complete("m/a", [{"role": "user", "content": "x" * 300}], 1000, "initial")
    assert b.spent_usd == pytest.approx(150 * 1e-6 + 2500 * 1e-5)   # conservative reserve


def test_openrouter_requires_a_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(ModelError):
        OpenRouterClient(Budget(1.0, {}))


def test_openrouter_never_called_beyond_cap():
    b = Budget(0.001, {"m/a": (1e-6, 1e-5)})
    c = _Fake(b, [_ok("{}")])
    with pytest.raises(BudgetExceeded):
        c.complete("m/a", [{"role": "user", "content": "hi"}], 1000, "initial")
    assert c.bodies == []


# ── parsers and estimate ───────────────────────────────────────────────────────────────────


def test_extract_json_accepts_fenced_answer():
    assert prompts.extract_json('Hier:\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(prompts.AnswerError):
        prompts.extract_json("kein json")


def test_parse_initial_requires_every_proposition_and_a_valid_verdict():
    ok = {"assessments": [{"proposition": "C-1", "verdict": "refute", "approach": "a",
                           "result": "n = 2 ist ein Gegenbeispiel"}]}
    out = prompts.parse_initial(json.dumps(ok), ["C-1"])
    assert out["items"]["C-1"]["verdict"] == "refute"
    with pytest.raises(prompts.AnswerError):
        prompts.parse_initial(json.dumps(ok), ["C-1", "C-2"])
    bad = {"assessments": [{"proposition": "C-1", "verdict": "probably", "result": "r"}]}
    with pytest.raises(prompts.AnswerError):
        prompts.parse_initial(json.dumps(bad), ["C-1"])


def test_parse_revision_requires_examination_and_responses():
    need = {"C-1": {"examine": ["V-1", "V-2"], "answer": ["O-1"]}}
    rev = {"revisions": [{"proposition": "C-1", "verdict": "support", "rationale": "r",
                          "examined": [{"review": "V-1", "finding": "holds", "note": "n"}],
                          "weaknesses_sought": ["w"], "counterarguments_considered": ["c"],
                          "common_failure_modes": ["f"], "verdict_reason": "v",
                          "responses": []}]}
    with pytest.raises(prompts.AnswerError) as exc:
        prompts.parse_revision(json.dumps(rev), need)
    assert "V-2" in str(exc.value) and "O-1" in str(exc.value)


def test_estimate_is_bounded_and_traceable():
    conf = runner.load_config(ROOT / "research/config.json")
    cfg = RunConfig(**conf["run"])
    prices = {m: (1e-7, 5e-7) for m in cfg.reviewers}
    est = runner.estimate(_cases(), cfg, prices)
    assert 0 < est["expected_usd"] < est["worst_usd"] < conf["budget_usd"]
    assert est["calls_without_repairs"] == 3 * 5 * 3
    md = runner.estimate_md(est, conf["budget_usd"])
    assert "Schlimmstenfalls" in md


def test_runner_refuses_budget_above_maximum(tmp_path, capsys):
    assert runner.main(["simulate", "--budget", "50", "--home", str(tmp_path / "n")]) == 2
    assert "refused" in capsys.readouterr().err


def test_runner_refuses_real_run_without_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(runner, "fetch_prices",
                        lambda ms: {m: (1e-7, 5e-7) for m in ms})
    assert runner.main(["run", "--home", str(tmp_path / "n"),
                        "--config", str(ROOT / "research/config.json"),
                        "--cases", str(CASES)]) == 2
    assert not (tmp_path / "n").exists()


def test_runner_simulate_writes_report(tmp_path):
    rep = tmp_path / "r.md"
    assert runner.main(["simulate", "--home", str(tmp_path / "n"), "--report", str(rep),
                        "--config", str(ROOT / "research/config.json"), "--cases", str(CASES),
                        "--references", str(REFS)]) == 0
    text = rep.read_text(encoding="utf-8")
    for part in ("Kurzfassung", "Ersturteile", "Gegenseitige Kritik", "Kosten",
                 "Abgleich mit den Referenzlösungen"):
        assert part in text
    con = sqlite3.connect(tmp_path / "n" / ".cache" / "layer9.sqlite")
    assert con.execute("SELECT count(*) FROM reviews").fetchone()[0] > 0


def _limit_hit():
    return {"choices": [{"finish_reason": "length", "message": {"content": ""}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 100, "cost": 0.002,
                      "completion_tokens_details": {"reasoning_tokens": 100}}}


def test_openrouter_output_limit_gets_one_retry_with_doubled_limit():
    b = Budget(1.0, {"m/a": (1e-6, 1e-6)})
    c = _Fake(b, [_limit_hit(), _ok("{}", cost=0.001)])
    out = c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert out.text == "{}"
    assert [x["max_tokens"] for x in c.bodies] == [100, 200]
    assert b.calls[0].finish_reason == "length" and b.calls[0].reasoning_tokens == 100
    assert b.spent_usd == pytest.approx(0.003)


def test_openrouter_output_limit_twice_gives_up():
    b = Budget(1.0, {"m/a": (1e-6, 1e-6)})
    c = _Fake(b, [_limit_hit(), _limit_hit(), _ok("{}")])
    with pytest.raises(ModelError, match="output limit"):
        c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert len(c.bodies) == 2


def test_openrouter_passes_reasoning_setting():
    b = Budget(1.0, {"m/a": (1e-6, 1e-6)})
    c = _Fake(b, [_ok("{}")])
    c.reasoning = {"effort": "low"}
    c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert c.bodies[0]["reasoning"] == {"effort": "low"}


def test_controlled_v2_differs_from_v1_only_in_k5():
    v1 = {c["id"]: c for c in json.loads(CASES.read_text(encoding="utf-8"))["cases"]}
    v2 = {c["id"]: c for c in json.loads(
        (ROOT / "research/cases/controlled-v2.json").read_text(encoding="utf-8"))["cases"]}
    assert v1.keys() == v2.keys()
    assert [k for k in v1 if v1[k] != v2[k]] == ["K5"]
    refs = evaluate.load_references(ROOT / "research/references/controlled-v2.references.json")
    assert set(refs["K5-a"]["accept"]) == {"insufficient_evidence", "undecided"}


def test_openrouter_content_filter_is_not_retried():
    b = Budget(1.0, {"m/a": (1e-6, 1e-6)})
    resp = {"choices": [{"finish_reason": "content_filter", "message": {"content": ""}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 0, "cost": 0.0001}}
    c = _Fake(b, [resp, _ok("{}")])
    with pytest.raises(ModelError, match="content_filter"):
        c.complete("m/a", [{"role": "user", "content": "hi"}], 100, "initial")
    assert len(c.bodies) == 1


def test_probe_reports_finish_reasons_without_journal(tmp_path, monkeypatch):
    probed = runner.load_config(ROOT / "research/config.json")["run"]["reviewers"]
    good = simulate.responder(probed)

    class Probe(OpenRouterClient):
        def __init__(self, budget, reasoning=None):
            super().__init__(budget, key="k", sleep=lambda s: None, reasoning=reasoning)

        def _post(self, body):
            if body["model"] == probed[1] and "response_format" in body:
                return {"choices": [{"finish_reason": "content_filter",
                                     "message": {"content": ""}}],
                        "usage": {"prompt_tokens": 5, "completion_tokens": 0, "cost": 0.0}}
            return _ok(good(body["model"], body["messages"], "probe"))

    monkeypatch.setattr(runner, "OpenRouterClient", Probe)
    monkeypatch.setattr(runner, "fetch_prices", lambda ms: {m: (1e-7, 5e-7) for m in ms})
    rep = tmp_path / "p.md"
    assert runner.main(["probe", "--case", "K4", "--report", str(rep), "--home",
                        str(tmp_path / "n"), "--config", str(ROOT / "research/config.json"),
                        "--cases", str(ROOT / "research/cases/controlled-v2.json")]) == 0
    text = rep.read_text(encoding="utf-8")
    assert text.count("| content_filter |") == 3      # A, B, D with JSON mode
    assert "C ohne JSON-Modus | None |" in text
    assert not (tmp_path / "n").exists()


def _k5_only():
    return [c for c in json.loads((ROOT / "research/cases/controlled-v2.json")
                                  .read_text(encoding="utf-8"))["cases"] if c["id"] == "K5"]


def test_counterexamples_of_a_non_refuting_review_are_not_objections(tmp_path):
    base = simulate.responder(REVIEWERS, {"K5-a": [("insufficient_evidence",) * 2] * 3})

    def responder(model, messages, purpose):
        out = json.loads(base(model, messages, purpose))
        for a in out.get("assessments") or []:
            a["verdict"] = "insufficient_evidence"
            a["counterexamples"] = ["eine Urne mit 1 roten und 1 blauen Kugel: 0"]
        return json.dumps(out)

    db, _, result, _, _ = _run(tmp_path, responder, cases=_k5_only())
    (claim,) = result.claims
    assert claim["objections"] == []
    assert claim["status"] == "open_insufficient_evidence"
    db.close()


def test_a_model_can_withdraw_its_own_objection_after_changing_its_verdict(tmp_path):
    plan = {"K5-a": [("refute", "insufficient_evidence"),
                     ("insufficient_evidence", "insufficient_evidence"),
                     ("insufficient_evidence", "insufficient_evidence")]}
    base = simulate.responder(REVIEWERS, plan)

    def responder(model, messages, purpose):
        out = json.loads(base(model, messages, purpose))
        tmpl = prompts.template_of(messages[-1]["content"]) or {}
        for r, t in zip(out.get("revisions") or [], tmpl.get("revisions") or [], strict=False):
            r["own_objections"] = [{"objection": o["objection"], "stance": "withdraw",
                                    "reason": "trägt mein jetziges Urteil nicht mehr"}
                                   for o in t.get("own_objections") or []]
            for x in r["responses"]:
                x["stance"] = "rebut"
        return json.dumps(out)

    db, _, result, _, _ = _run(tmp_path, responder, cases=_k5_only())
    (claim,) = result.claims
    assert claim["objections"] and all(o["state"] == "withdrawn" for o in claim["objections"])
    assert claim["status"] == "open_insufficient_evidence"
    db.close()
