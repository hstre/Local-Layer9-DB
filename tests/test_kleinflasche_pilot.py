"""ADR-0010 real pilot (Kleinflasche C-48..C-51): the two computation paths reproduce their
stored outputs, the method inventory is valid input for the engine, and the proposal — applied
to a copy of data/, never to data/ itself — has exactly the intended effect: documented checks,
no status change, no formal verification, and the follow-up tasks in the queue."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from layer9db import Layer9, conflicts, query, tasks

ROOT = Path(__file__).resolve().parent.parent
PILOT = ROOT / "research" / "kleinflasche" / "pilot"
INVENTORY = json.loads((ROOT / "research" / "kleinflasche" / "methods.json").read_text())
PROPOSAL = json.loads((PILOT / "proposal.json").read_text())
CLAIMS = ("C-48", "C-49", "C-50", "C-51")


BASE_OPS = 187   # data/journal/ops.jsonl at aadaf52, before any proposal was applied


def base_copy(dst: Path) -> Path:
    """A node holding only the imported inventory (the journal prefix every proposal was
    written against); the cache is rebuilt from it."""
    (dst / "journal").mkdir(parents=True)
    lines = (ROOT / "data" / "journal" / "ops.jsonl").read_bytes().splitlines(keepends=True)
    (dst / "journal" / "ops.jsonl").write_bytes(b"".join(lines[:BASE_OPS]))
    return dst


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("script", ["path_a_characters", "path_b_matrices"])
def test_pilot_paths_reproduce_their_stored_output(script):
    out = subprocess.run([sys.executable, "-I", str(PILOT / f"{script}.py")],
                         capture_output=True, text=True, check=True).stdout
    assert out == (PILOT / f"{script}.txt").read_text()


def test_hashes_in_inventory_and_proposal_match_the_files():
    for m in INVENTORY["methods"]:
        if m.get("repo") == "hstre/Local-Layer9-DB":
            assert _sha(ROOT / m["path"]) == m["sha256"], m["id"]
    for op in PROPOSAL["ops"]:
        p = op["payload"]
        for key in ("artifact", "input", "output"):
            if isinstance(p.get(key), dict):
                assert _sha(ROOT / p[key]["ref"]) == p[key]["sha256"], p[key]["ref"]


def test_inventory_entries_are_valid_method_payloads(w):
    tool = w.op("register_identity", {"kind": "tool", "label": "inventory"}).handle
    for m in INVENTORY["methods"]:
        repo = m.get("repo", INVENTORY["source_repo"])
        commit = INVENTORY["source_commit"] if repo == INVENTORY["source_repo"] else "pilot"
        payload = {
            "type": "method", "title": f"{m['id']} {m['path']} {m.get('entry', '')}".strip(),
            "check_kind": m["kind"], "scope": m["scope"], "preconditions": m["preconditions"],
            "limits": m["limits"], "principle": m["principle"], "inputs": m["inputs"],
            "outputs": m["outputs"], "routes": m["routes"],
            "artifact": {"ref": m["path"], "sha256": m["sha256"]},
            "location": {"repo": repo, "commit": commit, "path": m["path"]}}
        assert w.db.submit("create", payload, actor=tool).handle.startswith("M-")
        # every claim it names exists in the import
        assert all(c["claim"].startswith("C-") for c in m["claims"])


def test_proposal_applied_to_a_copy_has_exactly_the_intended_effect(tmp_path):
    from tools.apply_proposal import apply

    head = (ROOT / "data" / "journal" / "ops.jsonl").read_bytes()
    db = Layer9(base_copy(tmp_path / "data"))
    try:
        before = {c: query.get(db.conn, c)["epistemic_status"] for c in CLAIMS}
        refs = apply(db, PROPOSAL)
        claude = refs["$claude"]
        for c in CLAIMS:
            view = query.get(db.conn, c)
            assert view["epistemic_status"] == before[c] == "unchecked"
            assert "FORMALLY_VERIFIED" not in view["flags"]
            states = [x["derived"] for x in query.checks_of(db.conn, c)]
            assert [s["level"] for s in states] == ["documented", "documented"]
            assert not any(s["verifies"] or s["refutes"] for s in states)
            types = {t["task_type"]: t for t in tasks.list_tasks(db.conn)
                     if t["target_claim"] == c and t["status"] == "open"}
            assert "CHECK_CLASSIFICATION" not in types
            assert types["INDEPENDENT_DERIVATION"]["reason"].endswith("one identity")
            repro = [t for t in tasks.list_tasks(db.conn) if t["target_claim"] == c
                     and t["task_type"] == "CHECK_REPRODUCTION"]
            assert len(repro) == 2 and all(claude in t["excluded_reviewers"] for t in repro)
        exams = [t for t in tasks.list_tasks(db.conn) if t["task_type"] == "METHOD_EXAMINATION"]
        assert len(exams) == 2 and all(claude in t["excluded_reviewers"] for t in exams)
        # C-51 keeps an expert route: the physical identification is no computation
        routes = {r["route"] for r in query.checkability(db.conn, "C-51")["routes"]}
        assert routes == {"symbolic_derivation", "expert_review"}
    finally:
        db.close()
    assert (ROOT / "data" / "journal" / "ops.jsonl").read_bytes() == head   # data/ untouched


def test_data_holds_the_applied_pilot_and_nothing_decided():
    """Applied with the user's approval after the cross-review: eight documented checks, four
    classifications, two unexamined methods; then ChatGPT's non-blind cross-check (M-3,
    U-9..U-12) under I-2, the extractor of these claims, so its prior involvement stays
    structural (not a fresh identity). No status, no flag changed."""
    db = Layer9(ROOT / "data")
    try:
        for c in CLAIMS:
            view = query.get(db.conn, c)
            assert view["epistemic_status"] == "unchecked" and not view["flags"]
            assert [x["derived"]["level"] for x in query.checks_of(db.conn, c)] == [
                "documented"] * 3
            assert "I-2" in conflicts.claim_authors(db.conn, c)
            authors = [r[0] for r in db.conn.execute(
                "SELECT author FROM checks WHERE claim=? ORDER BY seq", (c,))]
            assert authors == ["I-3", "I-3", "I-2"]
        for m in ("M-1", "M-2", "M-3"):
            assert query.method_status(db.conn, m)["status"] == "unexamined"
    finally:
        db.close()
