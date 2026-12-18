"""Auftrag #1 / ADR-0013 (generation 12): doubt — from a contested claim on — is inherited along
the whole DERIVED_FROM branch, never as a refutation, and leaves when its cause leaves."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from layer9db import OpError, query, rules, tasks
from layer9db.engine import Layer9

from .conftest import run_round

FIX = Path(__file__).resolve().parent / "fixtures" / "cross_generation"


def link(w, src, dst, via=(), **data):
    return w.op("link", {"src": src, "rel": "DERIVED_FROM", "dst": dst, **data}, via=via)


def doubt(w, target, text="synthetic doubt"):
    return w.op("raise_objection", {"target": target, "kind": "other", "severity": "major",
                                    "text": text}, via=[w.gpt]).handle


def dismiss(w, o):
    w.op("dismiss_objection", {"objection": o, "reason": "synthetic: concerns another claim"})


def branch(w):
    """A → B → C, side branch A → D, independent E, F only proposed from A."""
    c = {n: w.claim(f"{n} synthetic claim").handle for n in "ABCDEF"}
    link(w, c["B"], c["A"])
    link(w, c["C"], c["B"])
    link(w, c["D"], c["A"])
    link(w, c["F"], c["A"], via=[w.gpt])            # proposed by a model: not in force
    return c


def status(w, c):
    return {n: w.status(h) for n, h in c.items()}


def info(w, h):
    return json.loads(w.db.conn.execute("SELECT status_json FROM nodes WHERE handle=?",
                                        (h,)).fetchone()[0])


def test_a_contested_premise_marks_the_whole_branch_for_review(w):
    c = branch(w)
    assert w.db.conn.execute("SELECT state FROM links WHERE src=?", (c["F"],)).fetchone()[0] \
        == "proposed"
    doubt(w, c["A"])
    assert status(w, c) == {"A": "contested", "B": "needs_rereview", "C": "needs_rereview",
                            "D": "needs_rereview", "E": "unchecked", "F": "unchecked"}
    # reason and the premise it rests on, traceable along the path
    ci = info(w, c["C"])
    assert ci["own_status"] == "unchecked"
    assert ci["branch"]["roots"] == [{"route": "", "premise": c["B"], "root": c["A"],
                                      "root_status": "contested",
                                      "path": [c["C"], c["B"], c["A"]]}]
    assert any(f"{c['A']} is contested ({c['C']} ← {c['B']} ← {c['A']})" in r
               for r in query.get(w.db.conn, c["C"])["status_reasons"])
    # doubt, not refutation: re-assessment tasks for the branch, nothing for E
    reassess = {t["target_claim"] for t in tasks.derived_tasks(w.db.conn)
                if t["task_type"] == "REASSESSMENT"}
    assert {c["B"], c["C"], c["D"]} <= reassess and c["E"] not in reassess


def test_resolving_the_objection_reevaluates_the_branch_and_others_stay_effective(w):
    c = branch(w)
    o1, o2 = doubt(w, c["A"], "first"), doubt(w, c["A"], "second")
    own_c = doubt(w, c["C"], "C's own doubt")
    dismiss(w, o1)
    assert status(w, c)["B"] == "needs_rereview"           # o2 still open
    assert any(own_c in r for r in query.get(w.db.conn, c["C"])["status_reasons"])
    dismiss(w, o2)
    assert status(w, c) == {"A": "unchecked", "B": "unchecked", "C": "contested",
                            "D": "unchecked", "E": "unchecked", "F": "unchecked"}
    dismiss(w, own_c)
    assert status(w, c)["C"] == "unchecked"
    assert "branch" not in info(w, c["B"])


def test_own_refutation_and_withdrawal_are_kept(w):
    c = branch(w)
    o = w.op("raise_objection", {"target": c["C"], "kind": "counterexample",
                                 "severity": "critical", "text": "synthetic counterexample"}).handle
    w.db.submit("respond_objection", {"objection": o, "stance": "concede", "reason": "holds"},
                actor=w.human, via=[w.claude])
    w.op("deprecate", {"target": c["D"], "reason": "synthetic withdrawal"})
    doubt(w, c["A"])
    assert w.status(c["C"]) == "refuted" and w.status(c["D"]) == "withdrawn"
    assert w.status(c["B"]) == "needs_rereview"


def test_a_premise_already_in_need_of_review_keeps_both_reasons(w):
    a = w.assumption("synthetic premise P")
    c = {n: w.claim(f"{n} claim", **({"assumptions": [a]} if n == "B" else {})).handle
         for n in "ABC"}
    link(w, c["B"], c["A"])
    link(w, c["C"], c["B"])
    w.op("deprecate", {"target": a, "reason": "synthetic: P false"})
    assert status(w, c) == {"A": "unchecked", "B": "needs_rereview", "C": "needs_rereview"}
    o = doubt(w, c["A"])
    roots = {(x["root"], x["root_status"]) for x in info(w, c["C"])["branch"]["roots"]}
    assert roots == {(c["B"], "needs_rereview")}      # B is the nearest own doubt on the path
    assert {(x["root"], x["root_status"]) for x in info(w, c["B"])["branch"]["roots"]} == {
        (c["A"], "contested")}
    assert any(a in r for r in query.get(w.db.conn, c["B"])["status_reasons"])
    dismiss(w, o)
    assert status(w, c) == {"A": "unchecked", "B": "needs_rereview", "C": "needs_rereview"}


def _validated(w, text):
    a = w.assumption(f"premise of {text}")
    h = w.claim(text, assumptions=[a]).handle
    run_round(w, h, {w.claude: {}, w.gpt: {}})
    assert w.status(h) == "validated"
    return h


def test_an_independent_valid_route_carries_the_claim_and_the_doubted_route_stays_marked(w):
    c = branch(w)
    g = _validated(w, "G independent and validated")
    link(w, c["C"], g, derivation="via G")
    doubt(w, c["A"])
    assert w.status(c["C"]) == "unchecked"                 # its own status, carried by G
    b = info(w, c["C"])["branch"]
    assert b["doubted_routes"] == [""] and b["carried_by"] == ["via G"]
    assert any("carried by independent derivation route(s) 'via G'" in r
               for r in query.get(w.db.conn, c["C"])["status_reasons"])
    assert w.status(c["B"]) == "needs_rereview"


def test_a_route_that_is_not_valid_or_not_independent_carries_nothing(w):
    c = branch(w)
    h = w.claim("H unchecked").handle
    link(w, c["C"], h, derivation="via H")              # premise not validated
    g = _validated(w, "G validated but derived from A")
    link(w, g, c["A"])
    link(w, c["D"], g, derivation="via G")              # its branch reaches the doubt
    doubt(w, c["A"])
    assert w.status(c["C"]) == "needs_rereview" and "carried_by" not in info(w, c["C"])["branch"]
    assert w.status(c["D"]) == "needs_rereview"


def test_one_route_is_a_conjunction_of_its_premises(w):
    c = branch(w)
    g = _validated(w, "G validated")
    link(w, c["C"], g)                                  # same (default) route as B: both needed
    doubt(w, c["A"])
    assert w.status(c["C"]) == "needs_rereview"


def test_a_cycle_does_not_keep_itself_in_doubt(w):
    x, y = w.claim("X").handle, w.claim("Y").handle
    link(w, y, x)
    link(w, x, y)
    o = doubt(w, x)
    assert (w.status(x), w.status(y)) == ("contested", "needs_rereview")
    dismiss(w, o)
    assert (w.status(x), w.status(y)) == ("unchecked", "unchecked")


def test_deep_wide_and_converging_branches_settle_completely(w):
    a = w.claim("root").handle
    chain = [a]
    for i in range(150):                                # longer than the old silent stop
        h = w.claim(f"deep {i}").handle
        link(w, h, chain[-1])
        chain.append(h)
    wide = [w.claim(f"wide {i}").handle for i in range(60)]
    for h in wide:
        link(w, h, a)
    b1, b2, top = (w.claim(t).handle for t in ("b1", "b2", "top"))
    link(w, b1, a)
    link(w, b2, a)
    link(w, top, b1)
    link(w, top, b2)
    o = doubt(w, a)
    below = [*chain[1:], *wide, b1, b2, top]
    assert {w.status(h) for h in below} == {"needs_rereview"}
    assert len(info(w, top)["branch"]["roots"]) == 2   # both converging paths named
    dismiss(w, o)
    assert {w.status(h) for h in below} == {"unchecked"}


def test_a_frozen_claim_stays_frozen_and_its_branch_inherits_its_own_status(w):
    c = branch(w)
    w.open(c["B"], [w.claude, w.gpt])
    frozen = w.status(c["B"])
    doubt(w, c["A"])
    assert w.status(c["B"]) == frozen                    # frozen while blind
    assert w.status(c["C"]) == "needs_rereview"          # A's doubt reaches C through B


def test_derivation_names_a_route_of_derived_from_only(w):
    c = branch(w)
    with pytest.raises(OpError, match="derivation"):
        w.op("link", {"src": c["E"], "rel": "SUPPORTS", "dst": c["A"], "derivation": "r"})
    with pytest.raises(OpError, match="derivation"):
        link(w, c["E"], c["A"], derivation="  ")


def _tables(db):
    return {t: db.conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
            for (t,) in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table' "
                                        "AND name NOT LIKE 'nodes_fts%'")}


def test_live_processing_and_rebuild_agree_including_reasons_and_tasks(w):
    c = branch(w)
    o = doubt(w, c["A"])
    g = _validated(w, "G")
    link(w, c["C"], g, derivation="via G")
    dismiss(w, o)
    doubt(w, c["B"])
    before, tasks_before = _tables(w.db), tasks.derived_tasks(w.db.conn)
    w.db.rebuild()
    assert _tables(w.db) == before
    assert tasks.derived_tasks(w.db.conn) == tasks_before


def test_a_generation_11_journal_keeps_its_state_until_its_first_generation_12_record(tmp_path):
    name = next(n for n in sorted(p.name for p in FIX.iterdir()) if n.endswith("branch_contested"))
    (tmp_path / "journal").mkdir()
    shutil.copy(FIX / name / "ops.jsonl", tmp_path / "journal" / "ops.jsonl")
    db = Layer9(tmp_path)
    try:
        st = dict(db.conn.execute("SELECT handle, epistemic_status FROM nodes "
                                  "WHERE type='claim'").fetchall())
        assert st["C-1"] == "contested" and st["C-2"] == st["C-3"] == "unchecked"  # gen 11
        human = db.conn.execute("SELECT handle FROM identities WHERE kind='human' "
                                "ORDER BY rowid LIMIT 1").fetchone()[0]
        r = db.submit("annotate", {"target": "C-5", "text": "first generation-12 record"},
                      actor=human)
        assert any("re-evaluated once" in n for n in r.notes)
        st = dict(db.conn.execute("SELECT handle, epistemic_status FROM nodes "
                                  "WHERE type='claim'").fetchall())
        assert [st[h] for h in ("C-2", "C-3", "C-4", "C-5", "C-6")] == [
            "needs_rereview", "needs_rereview", "needs_rereview", "unchecked", "unchecked"]
        kept = dict(db.conn.execute("SELECT handle, status FROM reevaluations WHERE seq=?",
                                    (r.seq,)).fetchall())
        assert kept["C-2"] == "unchecked"                # the evaluation before is kept
        hist = db.conn.execute("SELECT handle FROM status_history WHERE seq=? ORDER BY handle",
                               (r.seq,)).fetchall()
        assert [h[0] for h in hist] == ["C-2", "C-3", "C-4"]
        db.rebuild()
        assert dict(db.conn.execute("SELECT handle, epistemic_status FROM nodes "
                                    "WHERE type='claim'").fetchall()) == st
    finally:
        db.close()


def test_branch_doubt_is_a_function_of_graph_and_own_statuses(w):
    c = branch(w)
    doubt(w, c["A"])
    assert rules.branch_doubt(w.db.conn, c["E"]) == (False, {}, [])
    assert rules.branch_doubt(w.db.conn, c["C"])[0] is True


# ── F-28: a route that rests on what it is to carry is circular, never independent ─────────


def _circular(w, hops):
    """B rests on A; G is validated and rests on B through ``hops`` intermediate claims; B gets
    G as a second, supposedly independent derivation route."""
    a = w.claim("A").handle
    b = _validated(w, "B validated")
    link(w, b, a)
    below = b
    for i in range(hops):
        h = w.claim(f"H{i} from B").handle
        link(w, h, below)
        below = h
    g = _validated(w, "G validated, resting on B")
    link(w, g, below)
    link(w, b, g, derivation="via G")
    return a, b, g


@pytest.mark.parametrize("hops", [0, 2])
def test_f28_a_circular_route_never_carries_its_own_claim(w, hops):
    a, b, g = _circular(w, hops)
    doubt(w, a)
    assert (w.status(a), w.status(b), w.status(g)) == (
        "contested", "needs_rereview", "needs_rereview")
    assert "carried_by" not in info(w, b)["branch"]
    w.db.rebuild()
    assert w.status(b) == "needs_rereview"


def test_f28_a_circular_route_carries_no_intermediate_claim_either(w):
    a, b, g = _circular(w, 0)
    c = w.claim("C from B").handle
    link(w, c, b)
    doubt(w, a)
    assert w.status(c) == "needs_rereview"
    assert {x["root"] for x in info(w, c)["branch"]["roots"]} == {a}


def test_f28_a_really_independent_route_still_carries(w):
    a, b, _ = _circular(w, 0)
    g2 = _validated(w, "G2 independent")
    link(w, b, g2, derivation="via G2")
    doubt(w, a)
    assert w.status(b) == "validated"
    assert info(w, b)["branch"]["carried_by"] == ["via G2"]
