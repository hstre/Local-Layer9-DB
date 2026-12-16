"""The single access rule for review content (ADR-0002 §2).

A review round is **sealed** until its regular or documented premature disclosure
(``blind_closed_seq`` set). While sealed, its reviews, objections, responses, methods, bases,
verdict counts and anything derived from them are visible only to their own author.

Every regular read path goes through this module: ``rules.derive`` (so stored status, flags,
reasons and status history never reflect sealed content), ``query``, ``packets`` (views and
packets), ``metrics`` and the CLI. A round aborted before disclosure stays sealed.

Technical limit (stated, not hidden): this rule protects the API. The journal
``data/journal/ops.jsonl`` and the SQLite cache are plain files; whoever reads them directly sees
everything. Hence independence is at most ``declared`` (see ``vocab.INDEPENDENCE``).
"""

from __future__ import annotations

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
    return is_disclosed(conn, objection["round"]) or (reader is not None
                                                      and reader == objection["raised_by"])


def visible_reviews(conn: sqlite3.Connection, where: str, args: tuple, *,
                    reader: str | None = None) -> list[sqlite3.Row]:
    rows = conn.execute(f"SELECT * FROM reviews WHERE {where} ORDER BY seq", args).fetchall()
    return [r for r in rows if can_read_review(conn, r, reader)]


def visible_objections(conn: sqlite3.Connection, where: str, args: tuple, *,
                       reader: str | None = None) -> list[sqlite3.Row]:
    rows = conn.execute(f"SELECT * FROM objections WHERE {where} ORDER BY seq", args).fetchall()
    return [o for o in rows if can_read_objection(conn, o, reader)]


def require_review(conn: sqlite3.Connection, review: sqlite3.Row, reader: str | None) -> None:
    if not can_read_review(conn, review, reader):
        raise BlindViolation(
            f"{review['handle']} belongs to round {review['round']}, which is still sealed; "
            f"only its author may read it"
        )
