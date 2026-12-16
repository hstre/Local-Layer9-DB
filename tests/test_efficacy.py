"""Efficacy test A/B/C (ADR-0008), with simulated models only."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from layer9db import Layer9
from layer9db.research import efficacy, evaluate, runner, simulate
from layer9db.research.models import Budget, SimulatedClient, family_of
from layer9db.research.orchestrator import RunConfig

from .conftest import make_clock

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "research/cases/efficacy-v1.json"
REFS = ROOT / "research/references/efficacy-v1.references.json"
CONF = ROOT / "research/efficacy/config.json"


def _conf():
    return json.loads(CONF.read_text(encoding="utf-8"))


def _cases(ids=None):
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    return [c for c in cases if ids is None or c["id"] in ids]


def _run(tmp_path, cases, plan=None):
    cfg = RunConfig(**_conf()["run"])
    budget = Budget(1.0, {m: (0.0, 0.0) for m in cfg.reviewers})
    labels = [p["id"] for c in cases for p in c["propositions"]]
    client = SimulatedClient(budget, simulate.responder(
        cfg.reviewers, plan or simulate.plan_efficacy(labels, cfg.reviewers)))
    db = Layer9(tmp_path / "node", clock=make_clock())
    run = efficacy.EfficacyRun(db, client, cfg)
    run.run(cases)
    raw = efficacy.raw_record(run, budget, case_set="efficacy-v1", run_id="t", config=_conf())
    return db, run, raw, client


# ── frozen material ─────────────────────────────────────────────────────────────────────────

def test_frozen_config_uses_the_chosen_models_and_one_pass():
    cfg = RunConfig(**_conf()["run"])
    cfg.check()
    assert cfg.anti_delphi_passes == 1
    fams = [family_of(m) for m in cfg.reviewers]
    assert fams == ["deepseek", "qwen", "google", "ibm"]
    assert not {"anthropic", "openai"} & set(fams)
    assert _conf()["budget_usd"] <= _conf()["max_budget_usd"]


def test_cases_and_references_match_and_are_balanced():
    cases = _cases()
    refs = evaluate.load_references(REFS)
    assert len(cases) >= 30
    assert {p["id"] for c in cases for p in c["propositions"]} == set(refs)
    verdicts = [r["verdict"] for r in refs.values()]
    for v in ("support", "refute", "insufficient_evidence"):
        assert verdicts.count(v) >= 5
    assert len({r["category"] for r in refs.values()}) >= 9


def test_case_texts_carry_no_reference_information():
    text = CASES.read_text(encoding="utf-8")
    refs = evaluate.load_references(REFS)
    for r in refs.values():
        assert r["category"] not in text
        assert r["explanation"] not in text
    for word in ("Referenz", "erwartet", "Kategorie", "korrekt", "fehlerhaft", "Fehlannahme"):
        assert word not in text


def test_computable_references_recheck():
    out = subprocess.run([sys.executable, str(ROOT / "tools/check_efficacy_references.py")],
                         capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stdout
    assert "0 problem(s)" in out.stdout


# ── the three conditions ────────────────────────────────────────────────────────────────────

def test_b_sees_only_its_own_initial_review(tmp_path):
    db, run, _, client = _run(tmp_path, _cases(["E01", "E23"]))
    b = [(m, msgs) for m, purpose, msgs in client.seen if "Selbstrevision" in purpose]
    assert len(b) == 2 * 4
    own = {}
    for r in db.conn.execute("SELECT handle, reviewer FROM reviews WHERE stage='initial'"):
        own.setdefault(r["reviewer"], set()).add(r["handle"])
    for m, msgs in b:
        text = "\n".join(x["content"] for x in msgs)
        shown = set(re.findall(r"Gutachten (V-\d+)", text))
        assert shown and shown <= own[run.result.models[m]]
        assert "anderer Gutachter" not in text
        for other in run.cfg.reviewers:
            assert other not in text
    db.close()


def test_b_and_c_start_from_the_identical_initial_review(tmp_path):
    db, _, _, client = _run(tmp_path, _cases(["E05"]))

    def own_block(text):
        m = re.search(r"Dein bisheriges Gutachten V-\d+:\n(.*)\n", text)
        return m.group(1)

    for model in _conf()["run"]["reviewers"]:
        b = next(msgs for m, p, msgs in client.seen if m == model and "Selbstrevision" in p)
        c = next(msgs for m, p, msgs in client.seen if m == model and "Anti-Delphi" in p)
        assert own_block(b[-1]["content"]) == own_block(c[-1]["content"])
        assert b[0] == c[0]                      # same system prompt
    db.close()


def test_b_runs_while_the_round_is_still_blind_and_is_not_journaled(tmp_path):
    db, run, raw, _ = _run(tmp_path, _cases(["E13"]))
    stages = {r[0] for r in db.conn.execute("SELECT stage FROM reviews")}
    assert stages == {"initial", "revision"}
    n_rev = db.conn.execute("SELECT COUNT(*) FROM reviews WHERE stage='revision'").fetchone()[0]
    assert n_rev == 4                             # C only; B lives in the raw record
    row = raw["rows"][0]
    assert all(v["B"] for v in row["models"].values())
    db.close()


def test_references_never_reach_a_model(tmp_path):
    refs = evaluate.load_references(REFS)
    db, _, _, client = _run(tmp_path, _cases())
    everything = "\n".join(x["content"] for _, _, msgs in client.seen for x in msgs)
    for r in refs.values():
        assert r["explanation"] not in everything
        if " " in r["category"]:             # single words like "richtig" occur in any prompt
            assert r["category"] not in everything
    assert "Referenz" not in everything
    db.close()


def test_refute_switch_without_a_reason_is_not_lost(tmp_path):
    # every model supports first; two switch to refute in C with no objection on record
    cfg = RunConfig(**_conf()["run"])
    plan = {"E01-a": [("support", "support", "refute"), ("support", "support", "support"),
                      ("support", "support", "refute"), ("support", "support", "support")]}
    db, _, raw, _ = _run(tmp_path, _cases(["E01"]), plan)
    got = {m: v["C"] for m, v in raw["rows"][0]["models"].items()}
    # the first switcher's reason travels with its revision; the second must then answer an
    # objection it was never shown and is reported missing rather than invented
    assert list(got.values()).count("support") == 2
    assert list(got.values()).count("refute") + list(got.values()).count(None) == 2
    assert got[cfg.reviewers[0]] == "refute"
    db.close()


def test_raw_record_and_rebuild_are_deterministic(tmp_path):
    db, _, raw1, _ = _run(tmp_path / "a", _cases(["E07", "E29"]))
    db.verify()
    db.close()
    db2, _, raw2, _ = _run(tmp_path / "b", _cases(["E07", "E29"]))
    db2.close()
    assert raw1 == raw2


# ── evaluation ──────────────────────────────────────────────────────────────────────────────

def _raw(rows, models=("m1", "m2")):
    return {"models": list(models), "rows": rows}


def _row(label, status, **per):
    models = {}
    for m, (a, b, c) in per.items():
        models[m] = {"A": a, "B": b, "C": c}
    for m in models:
        models[m]["others_A"] = sorted(v["A"] for mm, v in models.items() if mm != m and v["A"])
    return {"label": label, "status": status, "flags": [], "phase": "closed", "models": models}


REFS_T = {"P1": {"verdict": "refute", "accept": ["refute"], "category": "x"},
          "P2": {"verdict": "insufficient_evidence",
                 "accept": ["insufficient_evidence", "undecided"], "category": "y"}}


def test_evaluation_counts_corrections_conformity_and_pairs():
    raw = _raw([
        # m1 right throughout; m2 wrong in A and B, corrected in C toward m1
        _row("P1", "refuted", m1=("refute", "refute", "refute"),
             m2=("support", "support", "refute")),
        # m1 adopts m2's wrong certainty in C; in B it stays undecided
        _row("P2", "contested", m1=("insufficient_evidence", "insufficient_evidence", "support"),
             m2=("support", "support", "support")),
    ])
    ev = efficacy.evaluate(raw, REFS_T)
    a, b, c = (ev["conditions"][k] for k in "ABC")
    assert a["correct"] == 2 and b["correct"] == 2 and c["correct"] == 2
    assert c["corrections"] == 1 and c["deteriorations"] == 1
    assert c.get("undecidable_detected", 0) == 0 and a["undecidable_detected"] == 1
    assert c["unjustified_confirmation"] == 2 and b["unjustified_confirmation"] == 2
    conf = ev["conformity"]["C"]
    assert conf["changes"] == 2 and conf["toward_others_plurality"] == 2
    assert conf["right_to_wrong_adopted"] == 1 and conf["unfounded_certainty"] == 1
    assert ev["conformity"]["B"].get("changes", 0) == 0
    p = ev["paired_c_minus_b"]
    assert p["n_props"] == 2 and p["c_better"] == 1 and p["b_better"] == 1
    assert p["mean_diff"] == 0.0 and p["sign_test_p"] == 1.0
    assert ev["procedure"]["C_db"]["correct"] == 1 and ev["procedure"]["C_db"]["verdict"] == 1
    assert ev["conditions"]["C"]["joint_error_props"] == 1


def test_missing_contributions_are_counted_not_scored():
    raw = _raw([_row("P1", "incomplete_review", m1=("refute", None, "refute"),
                     m2=(None, None, None))])
    ev = efficacy.evaluate(raw, REFS_T)
    assert ev["conditions"]["B"]["missing"] == 2 and ev["conditions"]["A"]["missing"] == 1
    assert ev["paired_c_minus_b"]["n_props"] == 0
    assert ev["conditions"]["A"]["joint_error_props"] == 0


def test_sign_test_and_bootstrap():
    assert efficacy.sign_test(0, 0) == 1.0
    assert efficacy.sign_test(8, 0) == pytest.approx(2 / 256)
    assert efficacy.sign_test(5, 5) == 1.0
    lo, hi = efficacy.cluster_bootstrap([0.25] * 10)
    assert lo == hi == 0.25
    assert efficacy.cluster_bootstrap([0.0, 0.5, -0.25, 0.25]) == \
        efficacy.cluster_bootstrap([0.0, 0.5, -0.25, 0.25])


# ── command line ────────────────────────────────────────────────────────────────────────────

def test_runner_simulate_efficacy_writes_raw_and_report(tmp_path):
    cases = tmp_path / "cases.json"
    cases.write_text(json.dumps({"case_set": "efficacy-v1", "cases": _cases(["E02", "E15"])},
                                ensure_ascii=False), encoding="utf-8")
    rc = runner.main(["simulate", "--experiment", "efficacy", "--config", str(CONF),
                      "--cases", str(cases), "--references", str(REFS),
                      "--home", str(tmp_path / "node"), "--report", str(tmp_path / "r.md")])
    assert rc == 0
    raw = json.loads((tmp_path / "node/efficacy-raw.json").read_text(encoding="utf-8"))
    assert "references" not in json.dumps(raw)
    text = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "Simulation" in text and "C − B" in text and "Konformität" in text


def test_efficacy_estimate_is_bounded():
    cfg = RunConfig(**_conf()["run"])
    prices = {m: (1e-6, 1e-5) for m in cfg.reviewers}
    est = runner.efficacy_estimate(_cases(), cfg, prices)
    assert est["calls"] == 3 * 35 * 4
    assert 0 < est["expected"] < est["pessimistic"] < est["ceiling"]
