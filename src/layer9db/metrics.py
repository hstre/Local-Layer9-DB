"""Research metrics over the review procedure (ADR-0001 §8).

Counts are plain counts of recorded events. **Error rates and error correlations** are computed
only against an independent reference. The only reference that exists today is a recorded
external expert judgement (``record_external_confirmation``). The procedure's own outcome
(``refuted``, ``validated``) is *not* a reference: measuring reviewers against a status their own
reviews produced would be circular. Without a reference the functions return ``value: None`` with
the reason, never a number that looks objective.
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter, defaultdict
from typing import Any

from .rules import final_reviews, objection_state


def verdict_changes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    out = []
    for r in conn.execute(
        "SELECT r.*, p.verdict AS prev_verdict FROM reviews r JOIN reviews p "
        "ON p.handle=r.revises WHERE r.stage='revision' ORDER BY r.seq"
    ):
        if r["verdict"] != r["prev_verdict"]:
            out.append({
                "review": r["handle"], "round": r["round"], "reviewer": r["reviewer"],
                "family": r["family"], "from": r["prev_verdict"], "to": r["verdict"],
                "change_reason": json.loads(r["body_json"]).get("change_reason"),
            })
    return out


def objection_outcomes(conn: sqlite3.Connection) -> dict[str, dict[str, int]]:
    """Objections by phase in which they were raised, and their current state."""
    out: dict[str, Counter] = defaultdict(Counter)
    for o in conn.execute("SELECT handle, stage FROM objections"):
        out[o["stage"] or "free"][objection_state(conn, o["handle"])] += 1
    return {k: dict(v) for k, v in sorted(out.items())}


def contributions(conn: sqlite3.Connection) -> dict[str, Any]:
    by_kind = Counter(r[0] for r in conn.execute("SELECT reviewer_kind FROM reviews"))
    by_family = Counter(r[0] for r in conn.execute("SELECT family FROM reviews"))
    reproductions = sum(
        1 for r in conn.execute("SELECT body_json FROM reviews")
        if (json.loads(r[0]).get("computation") or {}).get("matches") is True
    )
    external = Counter(r[0] for r in conn.execute(
        "SELECT verdict FROM assurance_events WHERE kind='external_confirmation'"))
    repeated = [r[0] for r in conn.execute(
        "SELECT handle FROM nodes WHERE type='attempt' "
        "AND json_array_length(json_extract(data_json, '$.repeats')) > 0 ORDER BY created_seq")]
    return {
        "reviews_by_kind": dict(by_kind),
        "reviews_by_family": dict(by_family),
        "computations_reproduced": reproductions,
        "external_judgements": dict(external),
        "repeated_failed_attempts": repeated,
    }


# ── reference-based measures ────────────────────────────────────────────────────────────────

def _reference(conn: sqlite3.Connection) -> dict[str, bool]:
    """claim → True (confirmed) / False (rejected) by external experts; conflicting
    judgements make a claim unusable as reference."""
    seen: dict[str, set[str]] = defaultdict(set)
    for a in conn.execute(
        "SELECT claim, verdict FROM assurance_events WHERE kind='external_confirmation'"
    ):
        seen[a["claim"]].add(a["verdict"])
    return {c: v == {"confirm"} for c, v in seen.items() if len(v) == 1}


def _decisive_finals(conn: sqlite3.Connection, claim: str) -> list[sqlite3.Row]:
    rnd = conn.execute(
        "SELECT handle FROM rounds WHERE claim=? AND phase='closed' "
        "ORDER BY created_seq DESC LIMIT 1", (claim,)
    ).fetchone()
    if rnd is None:
        return []
    return [r for r in final_reviews(conn, rnd[0]) if r["verdict"] in ("support", "refute")]


_NO_REF = ("no independent reference: no claim has an unambiguous external expert judgement. "
           "The procedure's own outcomes are not a reference.")


def error_rate(conn: sqlite3.Connection, family: str | None = None) -> dict[str, Any]:
    ref = _reference(conn)
    if not ref:
        return {"value": None, "n": 0, "reason": _NO_REF}
    n = wrong = 0
    for claim, truth in sorted(ref.items()):
        for r in _decisive_finals(conn, claim):
            if family is not None and r["family"] != family:
                continue
            n += 1
            wrong += int((r["verdict"] == "support") != truth)
    if n == 0:
        return {"value": None, "n": 0,
                "reason": "the reference claims have no decisive final verdict"
                          + (f" from family {family}" if family else "")}
    return {"value": wrong / n, "n": n, "reference": "external_confirmation",
            "note": "small n: descriptive only, no generalisation"}


def error_correlation(conn: sqlite3.Connection, fam_a: str, fam_b: str) -> dict[str, Any]:
    """Phi coefficient of the error indicators of two families on shared reference claims."""
    ref = _reference(conn)
    if not ref:
        return {"value": None, "n": 0, "reason": _NO_REF}
    pairs = []
    for claim, truth in sorted(ref.items()):
        fams = {r["family"]: (r["verdict"] == "support") != truth
                for r in _decisive_finals(conn, claim)}
        if fam_a in fams and fam_b in fams:
            pairs.append((fams[fam_a], fams[fam_b]))
    if len(pairs) < 2:
        return {"value": None, "n": len(pairs),
                "reason": "fewer than two reference claims judged by both families"}
    n11 = sum(a and b for a, b in pairs)
    n10 = sum(a and not b for a, b in pairs)
    n01 = sum(b and not a for a, b in pairs)
    n00 = len(pairs) - n11 - n10 - n01
    den = math.sqrt((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00))
    if den == 0:
        return {"value": None, "n": len(pairs),
                "reason": "no variance in the error indicators (e.g. no errors at all)"}
    return {"value": (n11 * n00 - n10 * n01) / den, "n": len(pairs),
            "reference": "external_confirmation"}
