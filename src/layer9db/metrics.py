"""Research metrics over the review procedure (ADR-0001 §8).

Counts are plain counts of recorded events. **Error rates and error correlations** are computed
only against an independent reference. The only reference that exists today is a recorded
external expert judgement (``record_external_confirmation``). The procedure's own outcome
(``refuted``, ``validated``) is *not* a reference: measuring reviewers against a status their own
reviews produced would be circular. Without a reference the functions return ``value: None`` with
the reason, never a number that looks objective.

Sealed review rounds are excluded throughout (``access``): statistics must not leak them.
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter, defaultdict
from typing import Any

from . import access
from .rules import final_reviews, objection_state


def verdict_changes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    out = []
    for r in conn.execute(
        "SELECT r.*, p.verdict AS prev_verdict FROM reviews r JOIN reviews p "
        "ON p.handle=r.revises WHERE r.stage='revision' ORDER BY r.seq"
    ):
        if r["verdict"] != r["prev_verdict"] and access.is_disclosed(conn, r["round"]):
            out.append({
                "review": r["handle"], "round": r["round"], "reviewer": r["reviewer"],
                "family": r["family"], "from": r["prev_verdict"], "to": r["verdict"],
                "change_reason": json.loads(r["body_json"]).get("change_reason"),
            })
    return out


def objection_outcomes(conn: sqlite3.Connection) -> dict[str, dict[str, int]]:
    """Objections by phase in which they were raised, and their current state."""
    out: dict[str, Counter] = defaultdict(Counter)
    for o in access.visible_objections(conn, "1", ()):
        out[o["stage"] or "free"][objection_state(conn, o["handle"])] += 1
    return {k: dict(v) for k, v in sorted(out.items())}


def contributions(conn: sqlite3.Connection) -> dict[str, Any]:
    reviews = access.visible_reviews(conn, "1", ())
    by_kind = Counter(r["reviewer_kind"] for r in reviews)
    by_family = Counter(r["family"] for r in reviews)
    by_level = Counter(r["derivation_level"] for r in reviews if r["derivation_kind"] == "own")
    reproductions = sum(
        1 for r in reviews
        if (json.loads(r["body_json"]).get("computation") or {}).get("matches") is True
    )
    external = Counter(r[0] for r in conn.execute(
        "SELECT verdict FROM assurance_events WHERE kind='external_confirmation'"))
    repeated = [r[0] for r in conn.execute(
        "SELECT handle FROM nodes WHERE type='attempt' "
        "AND json_array_length(json_extract(data_json, '$.repeats')) > 0 ORDER BY created_seq")]
    return {
        "reviews_by_kind": dict(by_kind),
        "reviews_by_family": dict(by_family),
        "own_derivations_by_level": dict(by_level),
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
        "SELECT claim, verdict, data_json FROM assurance_events "
        "WHERE kind='external_confirmation'"
    ):
        # only documented judgements (checkable reference) can serve as reference (ADR-0002 §5)
        if json.loads(a["data_json"]).get("documented"):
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


_NO_REF = ("no independent reference: no claim has an unambiguous, documented external expert "
           "judgement. The procedure's own outcomes are not a reference.")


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


def jury_despite_check(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Review rounds opened although the claim already had a check that decided or verified it
    (ADR-0009 E7): a reproduced, unsuspended check of a deterministic kind recorded before the
    round opened. A count for auditing the rule "no automatic jury where a stronger check
    exists", not an error rate. Sealed rounds are counted only by handle, nothing of their
    content is read."""
    from .rules import check_states

    out = []
    for r in conn.execute("SELECT handle, claim, created_seq FROM rounds ORDER BY created_seq"):
        decisive = [c["handle"] for c in check_states(conn, r["claim"])
                    if (c["refutes"] or c["verifies"])]
        earlier = {k[0] for k in access.visible_checks(conn, "claim=? AND seq<?",
                                                       (r["claim"], r["created_seq"]))}
        hit = sorted(set(decisive) & earlier)
        if hit:
            out.append({"round": r["handle"], "claim": r["claim"], "checks": hit})
    return out
