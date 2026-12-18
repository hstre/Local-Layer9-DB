"""Synthetic scale probe for the Claude-Conjectures comparison (no real data, no model calls).

Three questions, each answered by measurement on a throw-away node in a temporary directory:

1. Duplicate detection. How many synthetic variants of one proposition does Layer 9 recognise:
   exact repeats (identity, co-assertion), typographic variants (``similarity_key`` hint) and
   paraphrases (nothing recognises them today)?
2. Cost per write and of a rebuild as the number of claims grows.
3. Doubt fan-out: how long a contested root takes to mark a wide DERIVED_FROM branch, and at
   which size ``propagation_limit`` refuses.

Everything printed is a measurement on this machine; nothing here extrapolates. The report keeps
any extrapolation separate and labelled.

    PYTHONPATH=src python research/layer9/literatur/claude-conjectures/probe/scale_probe.py
"""

from __future__ import annotations

import itertools
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

from layer9db import OpError, tasks
from layer9db.engine import Layer9

SUBJECTS = [f"Gene ab{i:03d}" for i in range(400)]
VERBS = [("encodes a nuclease", "encode a nuclease"),
         ("is read as a new amino acid", "be read as a new amino acid"),
         ("splices itself out", "splice itself out"),
         ("binds the repeat array", "bind the repeat array"),
         ("is expressed in the olfactory sac", "be expressed in the olfactory sac")]


def _clock():
    n = itertools.count(1)
    return lambda: f"2026-12-18T00:00:00.{next(n):06d}Z"


class Node:
    def __init__(self, root: Path) -> None:
        self.db = Layer9(root, clock=_clock())
        self.human = self.db.submit("register_identity", {"kind": "human", "label": "probe"},
                                    actor=None).handle
        self.llm = self.db.submit(
            "register_identity", {"kind": "llm", "label": "probe model", "model_family": "x",
                                  "declared_model": "x-synthetic"}, actor=self.human).handle

    def claim(self, text: str):
        return self.db.submit("claim", {"statement": text, "category": "MODEL",
                                        "modality": "hypothesis"}, actor=self.human)

    def op(self, op: str, payload: dict, via=()):
        return self.db.submit(op, payload, actor=self.human, via=list(via))


def variants(subject: str, verbs: tuple[str, str]) -> dict[str, str]:
    verb, bare = verbs
    base = f"{subject} {verb} in soil bacteria."
    return {
        "base": base,
        "exact repeat": base,
        "typographic (case, spacing)": f"{subject.upper()}  {verb} in soil bacteria.",
        "hedged (may)": f"{subject} may {bare} in soil bacteria.",
        "reordered": f"In soil bacteria, {subject} {verb}.",
        "synonym": f"{subject} {verb} in bacteria from soil.",
    }


def probe_duplicates(root: Path, n_props: int = 40) -> dict:
    node = Node(root)
    counts = {k: {"n": 0, "same_handle": 0, "hint": 0} for k in variants("x", VERBS[0])}
    for i in range(n_props):
        v = variants(SUBJECTS[i], VERBS[i % len(VERBS)])
        first = node.claim(v["base"]).handle
        counts["base"]["n"] += 1
        for kind, text in v.items():
            if kind == "base":
                continue
            r = node.claim(text)
            c = counts[kind]
            c["n"] += 1
            if r.handle == first:
                c["same_handle"] += 1
            elif any("possible duplicate" in n for n in r.notes):
                c["hint"] += 1
    node.db.close()
    return counts


def probe_cost(root: Path, sizes=(100, 250, 500, 1000, 2000)) -> list[dict]:
    node = Node(root)
    out, made = [], 0
    for size in sizes:
        lat = []
        while made < size:
            t = time.perf_counter()
            h = node.claim(f"synthetic proposition {made} about {SUBJECTS[made % 400]}").handle
            if made % 4 == 1:      # every fourth claim derived from its predecessor, as a chain
                prev = f"C-{int(h.split('-')[1]) - 1}"
                node.op("link", {"src": h, "rel": "DERIVED_FROM", "dst": prev})
            lat.append(time.perf_counter() - t)
            made += 1
        t = time.perf_counter()
        n_tasks = len(tasks.derived_tasks(node.db.conn))
        t_tasks = time.perf_counter() - t
        t = time.perf_counter()
        node.db.rebuild()
        t_rebuild = time.perf_counter() - t
        out.append({"claims": size, "write_ms_median_last": round(statistics.median(lat) * 1e3, 2),
                    "derived_tasks": n_tasks, "derive_tasks_s": round(t_tasks, 3),
                    "rebuild_s": round(t_rebuild, 2),
                    "journal_kb": round((root / "journal" / "ops.jsonl").stat().st_size / 1024)})
        print(json.dumps(out[-1]), flush=True)
    node.db.close()
    return out


def probe_fanout(base: Path, widths=(100, 300, 1000, 2000)) -> list[dict]:
    out = []
    for width in widths:
        node = Node(base / f"fan{width}")
        root = node.claim("root proposition").handle
        t = time.perf_counter()
        last = []
        for i in range(width):
            t1 = time.perf_counter()
            h = node.claim(f"derived proposition {i}").handle
            node.op("link", {"src": h, "rel": "DERIVED_FROM", "dst": root})
            last.append(time.perf_counter() - t1)
        build = time.perf_counter() - t
        t = time.perf_counter()
        try:
            node.op("raise_objection", {"target": root, "kind": "other", "severity": "major",
                                        "text": "synthetic doubt"}, via=[node.llm])
            outcome = "settled"
        except OpError as exc:
            outcome = f"refused: {exc.code}"
        dt = time.perf_counter() - t
        marked = node.db.conn.execute(
            "SELECT COUNT(*) FROM nodes WHERE type='claim' AND epistemic_status='needs_rereview'"
        ).fetchone()[0]
        out.append({"width": width, "build_s": round(build, 1),
                    "last_link_ms": round(statistics.median(last[-50:]) * 1e3, 1),
                    "objection_s": round(dt, 2), "outcome": outcome,
                    "needs_rereview": marked})
        print(json.dumps(out[-1]), flush=True)
        node.db.close()
    return out


def probe_chain(base: Path, depths=(100, 300, 600)) -> list[dict]:
    """A chain C1 <- C2 <- ... : every claim inherits from the whole branch above it."""
    out = []
    for depth in depths:
        node = Node(base / f"chain{depth}")
        top = prev = node.claim("chain top").handle
        t = time.perf_counter()
        last = []
        for i in range(depth):
            t1 = time.perf_counter()
            h = node.claim(f"chain step {i}").handle
            node.op("link", {"src": h, "rel": "DERIVED_FROM", "dst": prev})
            last.append(time.perf_counter() - t1)
            prev = h
        build = time.perf_counter() - t
        t = time.perf_counter()
        node.op("raise_objection", {"target": top, "kind": "other", "severity": "major",
                                    "text": "synthetic doubt"}, via=[node.llm])
        out.append({"depth": depth, "build_s": round(build, 1),
                    "last_link_ms": round(statistics.median(last[-20:]) * 1e3, 1),
                    "objection_at_top_s": round(time.perf_counter() - t, 2)})
        print(json.dumps(out[-1]), flush=True)
        node.db.close()
    return out


def main() -> int:
    only = sys.argv[1:] or ["dup", "cost", "fan"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if "dup" in only:
            print("# duplicates", flush=True)
            print(json.dumps(probe_duplicates(tmp / "dup"), indent=1), flush=True)
        if "cost" in only:
            print("# cost", flush=True)
            probe_cost(tmp / "cost")
        if "fan" in only:
            print("# fan-out", flush=True)
            probe_fanout(tmp)
        if "chain" in only:
            print("# chain", flush=True)
            probe_chain(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
