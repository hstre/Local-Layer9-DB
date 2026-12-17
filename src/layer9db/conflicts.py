"""Authorship and prior involvement (ADR-0005 §1, finding F-6).

No self-review may yield independent confirmation (ADR-0003 §3.5). This module answers, from the
journal-derived tables only, two questions about a claim:

* :func:`claim_authors` — who asserted it: the author of the first assertion and every
  co-asserter (identity chains, last element). Authors are **excluded** from reviewing it.
* :func:`prior_involvement` — who has already worked on it in a way that ends blindness:
  reviewers of earlier rounds (they saw the other reviews in the anti-Delphi phase), raisers of
  objections, providers of evidential support, challengers. They may review, but their reviews
  are recorded as ``contaminated`` (not independent), never as declared-independent.

Both are rules over recorded facts; neither is an estimate.
"""

from __future__ import annotations

import json
import sqlite3


def _last(actor: str | None, via_json: str | None) -> str | None:
    via = json.loads(via_json or "[]")
    return via[-1] if via else actor


AUTHOR_ROLES = ("claim", "co-assert", "fork", "refine")


def claim_authors(conn: sqlite3.Connection, claim: str) -> set[str]:
    out = set()
    for r in conn.execute(
        "SELECT actor, via_json FROM provenance WHERE handle=? AND role IN "
        f"({','.join('?' * len(AUTHOR_ROLES))})", (claim, *AUTHOR_ROLES)
    ):
        who = _last(r["actor"], r["via_json"])
        if who and who != "-":
            out.add(who)
    return out


def prior_involvement(conn: sqlite3.Connection, claim: str,
                      before_seq: int | None = None) -> dict[str, list[str]]:
    """Identity → sorted reasons (authors are reported by :func:`claim_authors`, not here).

    ``before_seq`` limits the facts to those journaled before a round opened, so a reviewer's own
    contributions to the current round never count as prior involvement.
    """
    lim = before_seq if before_seq is not None else 1 << 62
    reasons: dict[str, set[str]] = {}

    def add(who: str | None, why: str) -> None:
        if who and who != "-":
            reasons.setdefault(who, set()).add(why)

    for r in conn.execute(
        "SELECT v.reviewer, v.round FROM reviews v JOIN rounds r ON r.handle=v.round "
        "WHERE r.claim=? AND v.seq<?", (claim, lim)
    ):
        add(r["reviewer"], f"reviewed in {r['round']}")
    for o in conn.execute(
        "SELECT raised_by, handle FROM objections WHERE claim=? AND seq<?", (claim, lim)
    ):
        add(o["raised_by"], f"raised {o['handle']}")
    for s in conn.execute(
        "SELECT actor, via_json FROM support_events WHERE claim=? AND evidential=1 AND seq<?",
        (claim, lim)
    ):
        add(_last(s["actor"], s["via_json"]), "provided evidential support")
    for p in conn.execute(
        "SELECT actor, via_json FROM provenance WHERE handle=? AND role='challenge' AND seq<?",
        (claim, lim)
    ):
        add(_last(p["actor"], p["via_json"]), "challenged the claim")
    for a in claim_authors(conn, claim):
        reasons.pop(a, None)
    return {k: sorted(v) for k, v in sorted(reasons.items())}


def node_author(conn: sqlite3.Connection, handle: str) -> str | None:
    """Who created a node (a method, ADR-0010 E2): the last identity of the creating chain."""
    r = conn.execute("SELECT actor, via_json FROM provenance WHERE handle=? AND role='create' "
                     "ORDER BY seq LIMIT 1", (handle,)).fetchone()
    if r is None:
        return None
    who = _last(r["actor"], r["via_json"])
    return who if who and who != "-" else None


# ── principals (ADR-0011 E1, generation 10) ─────────────────────────────────────────────────

def principal(conn: sqlite3.Connection, identity: str | None) -> str | None:
    """Identities with the same fingerprint (``cih``) are one principal: the same model under
    another handle is not independent of itself. The canonical member is the earliest
    registered. An identity without fingerprint is its own principal. The model family is
    documented, never grounds for exclusion by itself (decision of the project lead)."""
    if identity is None:
        return None
    row = conn.execute("SELECT cih FROM identities WHERE handle=?", (identity,)).fetchone()
    if row is None or not row["cih"]:
        return identity
    first = conn.execute("SELECT handle FROM identities WHERE cih=? ORDER BY created_seq, handle "
                         "LIMIT 1", (row["cih"],)).fetchone()
    return first[0] if first else identity


def principal_members(conn: sqlite3.Connection, identity: str) -> set[str]:
    """Every identity of the principal of ``identity`` (itself included)."""
    row = conn.execute("SELECT cih FROM identities WHERE handle=?", (identity,)).fetchone()
    if row is None or not row["cih"]:
        return {identity}
    return {r[0] for r in conn.execute("SELECT handle FROM identities WHERE cih=?",
                                       (row["cih"],))} | {identity}


def same_principal(conn: sqlite3.Connection, a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return False
    return a == b or principal(conn, a) == principal(conn, b)


def claim_author_principals(conn: sqlite3.Connection, claim: str) -> set[str]:
    return {p for a in claim_authors(conn, claim) if (p := principal(conn, a)) is not None}


def check_involvement(conn: sqlite3.Connection, claim: str, before_seq: int
                      ) -> dict[str, list[str]]:
    """ADR-0011 E2: work on a claim's checks before ``before_seq``, by identity: recorded checks
    and reproductions, methods linked to the claim, examinations of its checks, extraction
    checks. Together with :func:`prior_involvement` this makes a later reviewer contaminated and
    a later check non-independent (generation 10)."""
    reasons: dict[str, set[str]] = {}

    def add(who: str | None, why: str) -> None:
        if who and who != "-":
            reasons.setdefault(who, set()).add(why)

    for c in conn.execute("SELECT handle, author FROM checks WHERE claim=? AND seq<?",
                          (claim, before_seq)):
        add(c["author"], f"recorded check {c['handle']}")
    for m in conn.execute("SELECT DISTINCT l.src FROM links l WHERE l.dst=? AND l.rel='TESTS' "
                          "AND l.created_seq<?", (claim, before_seq)):
        mseq = conn.execute("SELECT created_seq FROM nodes WHERE handle=?",
                            (m[0],)).fetchone()
        if mseq is not None and mseq[0] < before_seq:
            add(node_author(conn, m[0]), f"authored method {m[0]}")
    for a in conn.execute("SELECT actor, kind, subject FROM assurance_events WHERE claim=? AND "
                          "seq<? AND kind IN ('formalization_check', 'witness_check', "
                          "'extraction_check')", (claim, before_seq)):
        add(a["actor"], f"{a['kind']} of {a['subject']}")
    return {k: sorted(v) for k, v in sorted(reasons.items())}
