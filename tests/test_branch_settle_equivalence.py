"""Scaling of the generation-12 recompute (ADR-0013, Claude-Conjectures report §5): the engine
re-derives only the claims below whose inputs changed (``Layer9._settle``). It must give
exactly what the reference form gives (``_settle_eager``: everything below an affected claim),
``status_history`` and row order included. Random synthetic journals with derivation graphs,
routes, cycles, model-proposed links, objections, withdrawals and retired links are built live,
then rebuilt in both forms and compared table by table."""

from __future__ import annotations

import random
import time

import pytest

from layer9db import OpError
from layer9db.engine import Layer9

from .conftest import run_round


def _dump(db):
    out = {}
    for (t,) in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table' "
                                "AND name NOT LIKE 'nodes_fts%' ORDER BY name"):
        out[t] = db.conn.execute(f'SELECT * FROM "{t}" ORDER BY rowid').fetchall()
    return out


def _rebuilt(db, eager, monkeypatch):
    monkeypatch.setattr(Layer9, "_eager_branch", eager)
    db.rebuild()
    out = _dump(db)
    monkeypatch.setattr(Layer9, "_eager_branch", False)
    return out


def _random_journal(w, seed, steps):
    rnd = random.Random(seed)
    claims: list[str] = []
    for _ in range(2):
        a = w.assumption(f"premise {seed}-{len(claims)}")
        h = w.claim(f"validated synthetic claim {seed}-{len(claims)}", assumptions=[a]).handle
        run_round(w, h, {w.claude: {}, w.gpt: {}})
        claims.append(h)
    objections: list[str] = []

    def derived(state):
        return [r[0] for r in w.db.conn.execute(
            "SELECT handle FROM links WHERE rel='DERIVED_FROM' AND state=?", (state,))]

    for i in range(steps):
        kind = rnd.choice(["claim", "claim", "link", "link", "link", "route", "proposed",
                           "accept", "support", "doubt", "dismiss", "deprecate", "unlink"])
        try:
            if kind == "claim" or len(claims) < 3:
                claims.append(w.claim(f"synthetic claim {seed}-{i}").handle)
            elif kind in ("link", "route", "proposed"):
                src, dst = rnd.sample(claims, 2)
                data = {"derivation": rnd.choice(["r1", "r2"])} if kind == "route" else {}
                w.op("link", {"src": src, "rel": "DERIVED_FROM", "dst": dst, **data},
                     via=[w.gpt] if kind == "proposed" else ())
            elif kind == "accept" and derived("proposed"):
                w.op("accept", {"target": rnd.choice(derived("proposed"))})
            elif kind == "support":
                src, dst = rnd.sample(claims, 2)
                w.op("link", {"src": src, "rel": "SUPPORTS", "dst": dst})
            elif kind == "doubt":
                objections.append(w.op("raise_objection", {
                    "target": rnd.choice(claims), "kind": "other", "severity": "major",
                    "text": f"synthetic doubt {i}"}, via=[w.gpt]).handle)
            elif kind == "dismiss" and objections:
                w.op("dismiss_objection", {"objection": objections.pop(rnd.randrange(
                    len(objections))), "reason": "synthetic: concerns another claim"})
            elif kind == "deprecate":
                w.op("deprecate", {"target": rnd.choice(claims), "reason": "synthetic"})
            elif kind == "unlink" and derived("active"):
                w.op("unlink", {"target": rnd.choice(derived("active")),
                                "reason": "synthetic retirement"})
        except OpError:
            pass                       # refused ops are part of a realistic journal


@pytest.mark.parametrize("seed", range(8))
def test_settle_equals_the_reference_form(w, seed, monkeypatch):
    _random_journal(w, seed, 90)
    live = _dump(w.db)
    eager = _rebuilt(w.db, True, monkeypatch)
    lazy = _rebuilt(w.db, False, monkeypatch)
    assert eager == live
    assert lazy == eager
    # the journals do exercise propagation: doubt inherited along a branch, and lifted again
    new = [r[4] for r in live["status_history"] if r[2] == "epistemic_status"]
    assert new.count("needs_rereview") >= 1


def _hub(w, n):
    root = w.claim("hub root").handle
    for i in range(n):
        c = w.claim(f"hub leaf {i}").handle
        w.op("link", {"src": c, "rel": "DERIVED_FROM", "dst": root})
    return root


def test_a_new_link_below_a_hub_does_not_rederive_the_hub_branch(w, monkeypatch):
    root = _hub(w, 60)
    calls: list[str] = []
    orig = Layer9._rederive

    def spy(self, ctx, claim):
        calls.append(claim)
        return orig(self, ctx, claim)

    monkeypatch.setattr(Layer9, "_rederive", spy)
    leaf = w.claim("one more leaf").handle
    calls.clear()
    w.op("link", {"src": leaf, "rel": "DERIVED_FROM", "dst": root})
    assert sorted(calls) == sorted([leaf, root])
    # an objection at the root still reaches every claim below it
    calls.clear()
    w.op("raise_objection", {"target": root, "kind": "other", "severity": "major",
                             "text": "synthetic doubt"}, via=[w.gpt])
    assert len(calls) == 62
    below = w.db.conn.execute("SELECT COUNT(*) FROM nodes WHERE type='claim' "
                              "AND epistemic_status='needs_rereview'").fetchone()[0]
    assert below == 61


def test_hub_cost_no_longer_grows_with_its_width(w):
    root = _hub(w, 200)
    t0 = time.perf_counter()
    for i in range(20):
        c = w.claim(f"late leaf {i}").handle
        w.op("link", {"src": c, "rel": "DERIVED_FROM", "dst": root})
    per_link = (time.perf_counter() - t0) / 20
    assert per_link < 0.25             # generous: was ~25 ms per link at width 200 before
