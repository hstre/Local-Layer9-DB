"""The 52-claim survey (assignment §8) is a proposal: it covers every claim of the imported
inventory, its classification proposal stays within each route's reach, applies cleanly to a
copy of data/, changes no epistemic status and leaves data/ untouched."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from layer9db import Layer9, vocab

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def _survey():
    spec = importlib.util.spec_from_file_location(
        "kf_survey", ROOT / "research" / "kleinflasche" / "survey.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SURVEY_BASE_OPS = 187  # the survey's base journal (survey.py: aadaf52, 187 operations)


def _claims():
    """Claims of the surveyed inventory: those journaled up to the survey's base. Later imports
    (literature packages) are not part of the 52-claim survey."""
    ops = (DATA / "journal" / "ops.jsonl").read_text().splitlines()[:SURVEY_BASE_OPS]
    return [f"C-{i}" for i, line in enumerate(
        (x for x in ops if json.loads(x)["op"] == "claim"), start=1)]


def test_survey_covers_every_claim_and_respects_route_reach():
    s = _survey()
    assert list(s.SURVEY) == _claims()
    for claim, entry in s.SURVEY.items():
        assert entry.get("pilot") or entry["routes"], claim
        for route, reach, reason, domain in entry["routes"]:
            assert route in vocab.ROUTES and reach in vocab.ROUTE_REACH[route], (claim, route)
            assert reason and domain


def test_generated_files_are_current():
    s = _survey()
    assert (ROOT / "docs/findings/kleinflasche_bestand.md").read_text() == s.markdown()
    assert (ROOT / "docs/findings/kleinflasche_methoden.md").read_text() == s.methods_markdown()
    prop = json.loads((ROOT / "research/kleinflasche/classification_proposal.json").read_text())
    assert prop["ops"] == s.classification_ops()


def test_classification_proposal_applies_to_a_copy_without_status_change(tmp_path):
    before = (DATA / "journal" / "ops.jsonl").read_bytes()
    from .test_kleinflasche_pilot import base_copy

    node = base_copy(tmp_path / "node")
    out = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "apply_proposal.py"), str(node),
         str(ROOT / "research/kleinflasche/classification_proposal.json"), "--write"],
        capture_output=True, text=True, check=True)
    after = json.loads(out.stdout[out.stdout.index("{\n"):])["queue_after"]
    db = Layer9(node)
    statuses = {r[0] for r in db.conn.execute(
        "SELECT epistemic_status FROM nodes WHERE type='claim'")}
    assert statuses == {"unchecked"}
    # only the four pilot claims remain unclassified; no deterministic route gets a jury
    assert after["CHECK_CLASSIFICATION"] == 4
    assert after["METHOD_DEVELOPMENT"] > 0
    assert (DATA / "journal" / "ops.jsonl").read_bytes() == before


def test_jury_is_never_the_only_route_where_the_source_gives_a_proof():
    """F-13 (cross-review): C-21 follows from the spectral sequence with a proof in Part II, so a
    derivation is its primary route; expert review only supplements it. Judgement-only routes are
    a reviewed decision: today only C-10 (a statement about what does not follow)."""
    s = _survey()
    judgement = {"expert_review", "source_check", "anti_delphi"}
    only = sorted(c for c, e in s.SURVEY.items() if not e.get("pilot")
                  and all(r in judgement for r, *_ in e["routes"]))
    assert only == ["C-10"]
    assert s.SURVEY["C-21"]["routes"][0][0] == "symbolic_derivation"
