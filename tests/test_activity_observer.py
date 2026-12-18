"""ADR-0012 §7, decision on §5 question 5: the CI reproduction workflow is the first observer.
Runs the real C-48 check scripts on a copy of data/ (no network, no model)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import apply_activity_proposal  # noqa: E402
import reproduction_proposal  # noqa: E402

from layer9db import Layer9  # noqa: E402
from layer9db.activity import COVERED, REFUTED  # noqa: E402


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("repro")
    p = reproduction_proposal.build(ROOT / "data", ["C-48"], tmp / "out")
    return tmp, p


def _apply(tmp, proposal, name):
    home = tmp / name / "main"
    shutil.copytree(ROOT / "data" / "journal", home / "journal")
    db = Layer9(home)
    try:
        return apply_activity_proposal.apply(db, tmp / name / "act", proposal)
    finally:
        db.close()


def test_the_reproduction_run_is_observed_and_its_claim_covered(run):
    tmp, p = run
    a = reproduction_proposal.activity_proposal(p)
    ops = [o["op"] for o in a["activity_ops"]]
    assert ops[0] == "register_observer" and ops[-2:] == ["session_close", "work_claim"]
    close = next(o for o in a["activity_ops"] if o["op"] == "session_close")
    assert close["payload"]["count"] == sum(o["op"] in ("fetched", "executed", "failed")
                                            for o in a["activity_ops"])
    vs = _apply(tmp, a, "ok")
    assert [v["verdict"] for v in vs] == [COVERED] * 3
    assert json.dumps(a).count("$observer") >= 3  # the observer writes the evidence, not the runner


def test_a_claimed_output_the_run_did_not_produce_is_refuted(run):
    tmp, p = run
    p = json.loads(json.dumps(p))
    p["report"][0]["recorded_output_sha256"] = "0" * 64  # claim an output never produced
    vs = _apply(tmp, reproduction_proposal.activity_proposal(p), "bad")
    assert [v["verdict"] for v in vs] == [REFUTED, COVERED, COVERED]


def test_a_script_is_shown_as_executed_not_as_unread(run):
    tmp, p = run
    a = reproduction_proposal.activity_proposal(p)
    home = tmp / "cov" / "main"
    shutil.copytree(ROOT / "data" / "journal", home / "journal")
    db = Layer9(home)
    try:
        apply_activity_proposal.apply(db, tmp / "cov" / "act", a)
        from layer9db.activity import Activity, export
        act = Activity(tmp / "cov" / "act", db)
        cov = export(act)["coverage"]
        act.close()
    finally:
        db.close()
    assert len(cov) == 3
    for c in cov:
        assert c["percent"] is None and c["executed"]
        assert [s["display"]["word"] for s in c["segments"]] == ["ausgeführt"]
