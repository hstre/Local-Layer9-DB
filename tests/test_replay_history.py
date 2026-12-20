"""Historical journals replay unchanged (ADR-0009, approval P7).

Every journal under ``experiments/`` is rebuilt from scratch and its complete cache (all tables
except bookkeeping, the full-text index and tables introduced later) is compared with the
fingerprint taken with the engine *before* generation 5 (``tests/fixtures/replay_history.json``).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from layer9db.engine import Layer9

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "replay_history.json").read_text())
SKIP = {"meta", "checks", "classifications", "withdrawals", "ruleset_adoptions",
        "reevaluations", "link_provenance", "link_reviews"}   # bookkeeping; tables added later


def _fingerprint(home: Path) -> str:
    db = Layer9(home)
    try:
        dump = {}
        for (t,) in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            if t.startswith("nodes_fts") or t in SKIP:
                continue
            rows = [tuple(r) for r in db.conn.execute(f"SELECT * FROM {t}")]
            dump[t] = sorted(json.dumps(r, sort_keys=True, default=str) for r in rows)
    finally:
        db.close()
    return hashlib.sha256(json.dumps(dict(sorted(dump.items())), sort_keys=True)
                          .encode()).hexdigest()


@pytest.mark.parametrize("name", sorted(FIXTURE["fingerprints"]))
def test_historical_journal_replays_unchanged(name, tmp_path):
    shutil.copytree(ROOT / "experiments" / name / "journal", tmp_path / "journal")
    assert _fingerprint(tmp_path) == FIXTURE["fingerprints"][name]
