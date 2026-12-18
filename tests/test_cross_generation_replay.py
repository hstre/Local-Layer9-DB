"""Journals written by earlier engines rebuild with the current one (F-20).

``tests/fixtures/cross_generation/`` holds journals that the test suites of earlier engine
versions (generation 3 to 10, including the first F-19 commit 3731d33) wrote, chosen so that each
generation materialises its derived tasks by key: blind reviews, anti-Delphi revisions, checks,
reproductions, classifications, independent derivations, stale checks, examinations, open
questions, scope, evidence location, source checks. ``expected.json`` holds the cache fingerprint
the *writing* engine produced, per table, on the columns that engine had.

A derived task is found by a key that hashes its pack. When a later engine builds a pack
differently, an older journal no longer finds the task it took and stops with
``unknown_handle`` — that was F-20, caused by F-19 adding ``avoid_artifacts``. The engine now
rebuilds the key in the pack form of the record's generation (``tasks.key_generations``).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from layer9db import OpError, tasks
from layer9db.engine import ENGINE_GENERATION, Layer9

FIX = Path(__file__).resolve().parent / "fixtures" / "cross_generation"
EXPECTED = json.loads((FIX / "expected.json").read_text())["journals"]


def _tables(home: Path, variants=()) -> dict[str, dict[str, str]]:
    db = Layer9(home, variants=variants)
    try:
        out = {}
        for (t,) in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            out[t] = [dict(r) for r in db.conn.execute(f"SELECT * FROM {t}")]
        return out
    finally:
        db.close()


def _sha(rows: list[dict], cols: list[str]) -> str:
    body = sorted(json.dumps([r.get(c) for c in cols], default=str) for r in rows)
    return hashlib.sha256(json.dumps(body).encode()).hexdigest()


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_an_older_journal_rebuilds_to_the_state_its_engine_produced(name, tmp_path):
    shutil.copy(FIX / name / "ops.jsonl", tmp_path / "ops.jsonl")
    (tmp_path / "journal").mkdir()
    shutil.move(tmp_path / "ops.jsonl", tmp_path / "journal" / "ops.jsonl")
    # raises unknown_handle if a task key is not found
    now = _tables(tmp_path, EXPECTED[name].get("variants", ()))
    for t, want in EXPECTED[name]["tables"].items():
        if t == "meta" or t.startswith("nodes_fts"):
            continue                   # bookkeeping and the full-text index
        assert _sha(now.get(t, []), want["columns"]) == want["sha256"], (name, t)


def test_the_fixtures_cover_every_generation_with_derived_tasks():
    gens = {j["generation"] for j in EXPECTED.values()}
    assert set(range(3, 12)) <= gens
    # F-21 and the FORMALIZATION_CHECK task of generation 10 are covered
    assert {"ff4e424", "acc69a6", "146b0e4", "3731d33"} <= {
        j["written_by"] for j in EXPECTED.values()}
    assert any("hist_formalization" in n for n in EXPECTED)
    # every journal takes a derived task by key (F-20), records checks (F-21) or, from
    # generation 11 on, propagates along DERIVED_FROM (Auftrag #1: the status before gen 12)
    for name in EXPECTED:
        ops = [json.loads(line) for line in (FIX / name / "ops.jsonl").read_text().splitlines()]
        assert any(str((r.get("payload") or {}).get("task", "")).startswith("task:")
                   or r["op"] == "record_check"
                   or (r["op"] == "link" and r["payload"].get("rel") == "DERIVED_FROM")
                   for r in ops), name


def test_one_generation_5_journal_is_rebuilt_in_one_of_two_forms(tmp_path):
    """F-21: ff4e424 and acc69a6 both wrote generation 5, indistinguishably. The default is
    acc69a6 (ADR-0009 K1); the ff4e424 form is a read-only reconstruction that never writes."""
    name = next(n for n in EXPECTED if n.startswith("g05-ff4e424"))
    (tmp_path / "journal").mkdir()
    shutil.copy(FIX / name / "ops.jsonl", tmp_path / "journal" / "ops.jsonl")
    as_acc = Layer9(tmp_path)
    as_ff = Layer9(tmp_path, variants=["ff4e424"])
    try:
        q = "SELECT status_json FROM nodes WHERE type='claim' ORDER BY handle"
        acc = [r[0] for r in as_acc.conn.execute(q)]
        ff = [r[0] for r in as_ff.conn.execute(q)]
        assert any("contested_reproductions" in x for x in acc)
        assert not any("contested_reproductions" in x for x in ff)
        assert as_acc.db_path != as_ff.db_path
        with pytest.raises(OpError, match="read_only"):
            as_ff.submit("register_identity", {"kind": "human", "label": "x"}, actor=None)
    finally:
        as_acc.close()
        as_ff.close()
    with pytest.raises(ValueError, match="unknown engine state"):
        Layer9(tmp_path, variants=["abc1234"])


def test_key_generations_tries_both_forms_only_for_generation_10():
    assert tasks.key_generations(9) == [9]
    assert tasks.key_generations(10) == [10, 11]       # before and after 3731d33
    assert tasks.key_generations(11) == [11]
    assert ENGINE_GENERATION >= tasks.PACK_GEN_ARTIFACTS
