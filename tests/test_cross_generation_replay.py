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

from layer9db import tasks
from layer9db.engine import ENGINE_GENERATION, Layer9

FIX = Path(__file__).resolve().parent / "fixtures" / "cross_generation"
EXPECTED = json.loads((FIX / "expected.json").read_text())["journals"]


def _tables(home: Path) -> dict[str, dict[str, str]]:
    db = Layer9(home)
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
    now = _tables(tmp_path)            # raises unknown_handle if a task key is not found
    for t, want in EXPECTED[name]["tables"].items():
        if t == "meta" or t.startswith("nodes_fts"):
            continue                   # bookkeeping and the full-text index
        assert _sha(now.get(t, []), want["columns"]) == want["sha256"], (name, t)


def test_the_fixtures_cover_every_generation_with_derived_tasks():
    gens = {j["generation"] for j in EXPECTED.values()}
    assert set(range(3, 11)) <= gens
    took = set()
    for name in EXPECTED:
        for line in (FIX / name / "ops.jsonl").read_text().splitlines():
            rec = json.loads(line)
            if str((rec.get("payload") or {}).get("task", "")).startswith("task:"):
                took.add(name)
    assert took == set(EXPECTED)


def test_key_generations_tries_both_forms_only_for_generation_10():
    assert tasks.key_generations(9) == [9]
    assert tasks.key_generations(10) == [10, 11]       # before and after 3731d33
    assert tasks.key_generations(11) == [11]
    assert ENGINE_GENERATION >= tasks.PACK_GEN_ARTIFACTS
