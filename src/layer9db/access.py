"""The single access rule for review content (ADR-0002 §2).

A review round is **sealed** until its regular or documented premature disclosure
(``blind_closed_seq`` set). While sealed, its reviews, objections, responses, methods, bases,
verdict counts and anything derived from them are visible only to their own author.

Every regular read path goes through this module: ``rules.derive`` (so stored status, flags,
reasons and status history never reflect sealed content), ``query``, ``packets`` (views and
packets), ``metrics`` and the CLI. A round aborted before disclosure stays sealed.

**Frozen information state (ADR-0003 §2, finding F-5).** A round in its blind phase also freezes
the *information state* of its basis — the claim, its assumptions, definitions, premises, sources
and evidence as listed in the round's packet — at the round's opening (``rounds.created_seq``).
Everything about the basis that enters the journal later is accepted and journaled but
**embargoed** until disclosure or abort: objections on the claim (free ones included, whoever
raises them), responses to and dismissals of its objections, support events on the claim, links
and annotations touching any basis node, and source amendments (whose effects are applied only
then). Embargoed items are invisible to every reader except their author and are ignored by
``rules.derive``; the claim's derived status is frozen to its value at opening. So status,
flags, statistics and overviews cannot leak them either.

Technical limit (stated, not hidden): this rule protects the API. The journal
``data/journal/ops.jsonl`` and the SQLite cache are plain files; whoever reads them directly sees
everything. Hence independence is at most ``declared`` (see ``vocab.INDEPENDENCE``).
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any


class BlindViolation(Exception):
    """Sealed review content was requested by someone other than its author."""


def is_disclosed(conn: sqlite3.Connection, rnd: str | None) -> bool:
    if rnd is None:
        return True
    row = conn.execute("SELECT blind_closed_seq FROM rounds WHERE handle=?", (rnd,)).fetchone()
    return row is not None and row[0] is not None


def sealed_rounds(conn: sqlite3.Connection) -> set[str]:
    return {r[0] for r in conn.execute("SELECT handle FROM rounds WHERE blind_closed_seq IS NULL")}


def can_read_review(conn: sqlite3.Connection, review: sqlite3.Row | dict[str, Any],
                    reader: str | None) -> bool:
    return is_disclosed(conn, review["round"]) or (reader is not None
                                                   and reader == review["reviewer"])


def can_read_objection(conn: sqlite3.Connection, objection: sqlite3.Row | dict[str, Any],
                       reader: str | None) -> bool:
    if reader is not None and reader == objection["raised_by"]:
        return True
    return (is_disclosed(conn, objection["round"])
            and not claim_embargoed(conn, objection["claim"], objection["seq"]))


# ── frozen information state / embargo (ADR-0003 §2) ────────────────────────────────────────

def packet_basis(packet: dict[str, Any]) -> set[str]:
    """Every node handle a round's packet freezes: claim, assumptions, definitions, premises,
    sources and evidence."""
    out = {packet["claim"]["handle"]}
    for key in ("assumptions", "definitions", "premises", "sources", "evidence"):
        out |= {x["handle"] for x in packet.get(key) or []}
    return out


def blind_claims(conn: sqlite3.Connection) -> dict[str, int]:
    """Claim → seq at which its information state was frozen (rounds in the blind phase)."""
    return {r[0]: r[1] for r in conn.execute(
        "SELECT claim, created_seq FROM rounds WHERE phase='blind' AND blind_closed_seq IS NULL")}


def frozen_basis(conn: sqlite3.Connection) -> dict[str, int]:
    """Node handle → earliest freeze seq of a blind round whose basis contains it."""
    out: dict[str, int] = {}
    for r in conn.execute(
        "SELECT packet_json, created_seq FROM rounds WHERE phase='blind' "
        "AND blind_closed_seq IS NULL"
    ):
        for h in packet_basis(json.loads(r["packet_json"])):
            out[h] = min(out.get(h, r["created_seq"]), r["created_seq"])
    return out


def claim_embargoed(conn: sqlite3.Connection, claim: str, seq: int) -> bool:
    """Information on ``claim`` recorded at ``seq`` is embargoed (claim blind, seq after freeze)."""
    frozen = blind_claims(conn).get(claim)
    return frozen is not None and seq > frozen


def touches_frozen(basis: dict[str, int], handles: Any, seq: int) -> bool:
    return any(h in basis and seq > basis[h] for h in handles)


def link_visible(conn: sqlite3.Connection, link: sqlite3.Row | dict[str, Any], *,
                 basis: dict[str, int] | None = None) -> bool:
    basis = frozen_basis(conn) if basis is None else basis
    return not touches_frozen(basis, (link["src"], link["dst"]), link["created_seq"])


def visible_links(conn: sqlite3.Connection, rows: Any) -> list[Any]:
    basis = frozen_basis(conn)
    return [r for r in rows if link_visible(conn, r, basis=basis)]


def response_effective(conn: sqlite3.Connection, objection: sqlite3.Row | dict[str, Any],
                       seq: int) -> bool:
    """A response or dismissal recorded after the freeze is not effective while embargoed."""
    return not claim_embargoed(conn, objection["claim"], seq)


def visible_reviews(conn: sqlite3.Connection, where: str, args: tuple, *,
                    reader: str | None = None) -> list[sqlite3.Row]:
    rows = conn.execute(f"SELECT * FROM reviews WHERE {where} ORDER BY seq", args).fetchall()
    return [r for r in rows if can_read_review(conn, r, reader)]


def visible_objections(conn: sqlite3.Connection, where: str, args: tuple, *,
                       reader: str | None = None) -> list[sqlite3.Row]:
    rows = conn.execute(f"SELECT * FROM objections WHERE {where} ORDER BY seq", args).fetchall()
    return [o for o in rows if can_read_objection(conn, o, reader)]


def visible_checks(conn: sqlite3.Connection, where: str, args: tuple, *,
                   reader: str | None = None) -> list[sqlite3.Row]:
    """Recorded checks (ADR-0009): a check of a claim whose information state is frozen is
    embargoed like any other later contribution, except for its author (ADR-0003 §2)."""
    rows = conn.execute(f"SELECT * FROM checks WHERE {where} ORDER BY seq", args).fetchall()
    return [c for c in rows if (reader is not None and reader == c["author"])
            or not claim_embargoed(conn, c["claim"], c["seq"])]


def visible_classifications(conn: sqlite3.Connection, where: str, args: tuple, *,
                            reader: str | None = None) -> list[sqlite3.Row]:
    """Checkability classifications (ADR-0010): embargoed like checks while the claim is blind,
    except for their author (ADR-0003 §2)."""
    rows = conn.execute(f"SELECT * FROM classifications WHERE {where} ORDER BY seq",
                        args).fetchall()
    return [c for c in rows if (reader is not None and reader == c["author"])
            or not claim_embargoed(conn, c["claim"], c["seq"])]


def require_review(conn: sqlite3.Connection, review: sqlite3.Row, reader: str | None) -> None:
    if not can_read_review(conn, review, reader):
        raise BlindViolation(
            f"{review['handle']} belongs to round {review['round']}, which is still sealed; "
            f"only its author may read it"
        )
