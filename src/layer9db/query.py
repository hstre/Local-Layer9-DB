"""Read side: claims with their derived fields, neighbourhoods, open items.

Everything derived here (``lit_status``, support counts, provenance) is computed from the
materialised tables by rules — never stored as a settable field and never estimated by an LLM.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import vocab


def _row(conn: sqlite3.Connection, handle: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM nodes WHERE handle=?", (handle,)).fetchone()


def _is_literature(conn: sqlite3.Connection, node: sqlite3.Row) -> bool:
    data = json.loads(node["data_json"])
    if node["type"] == "evidence":
        src = _row(conn, data["source"])
        data = json.loads(src["data_json"]) if src else {}
    return data.get("kind") not in vocab.NON_LITERATURE_KINDS


def lit_status(conn: sqlite3.Connection, claim: str) -> str:
    """none | mentioned | supported | contested | contradicted (rule-derived, Architecture §8).

    Only active links to literature count; own chats and notes never do.
    """
    support = mention = contra = False
    for r in conn.execute(
        "SELECT l.rel, l.dst FROM links l WHERE l.src=? AND l.state='active'", (claim,)
    ):
        if r["rel"] not in vocab.EVIDENTIAL_RELATIONS | {"MENTIONED_IN", "CONTRADICTED_BY"}:
            continue
        node = _row(conn, r["dst"])
        if node is None or not _is_literature(conn, node):
            continue
        if r["rel"] in vocab.EVIDENTIAL_RELATIONS:
            support = True
        elif r["rel"] == "MENTIONED_IN":
            mention = True
        else:
            contra = True
    if support and contra:
        return "contested"
    if contra:
        return "contradicted"
    if support:
        return "supported"
    if mention:
        return "mentioned"
    return "none"


def support_counts(conn: sqlite3.Connection, claim: str) -> tuple[int, int]:
    """(evidential, social) support (paper §10.12). Evidential support counts only while its
    evidence link is active."""
    evid = social = 0
    for r in conn.execute("SELECT evidential, link FROM support_events WHERE claim=?", (claim,)):
        if r["evidential"]:
            st = conn.execute("SELECT state FROM links WHERE handle=?", (r["link"],)).fetchone()
            if st and st["state"] == "active":
                evid += 1
        else:
            social += 1
    return evid, social


def links_of(conn: sqlite3.Connection, handle: str, *, include_retired: bool = False
             ) -> list[dict[str, Any]]:
    cond = "" if include_retired else " AND state!='retired'"
    rows = conn.execute(
        f"SELECT * FROM links WHERE (src=? OR dst=?){cond} ORDER BY created_seq",
        (handle, handle),
    ).fetchall()
    return [
        {"handle": r["handle"], "src": r["src"], "rel": r["rel"], "dst": r["dst"],
         "state": r["state"], **json.loads(r["data_json"])}
        for r in rows
    ]


def provenance(conn: sqlite3.Connection, handle: str) -> list[dict[str, Any]]:
    return [
        {"seq": r["seq"], "op": r["op"], "role": r["role"], "actor": r["actor"],
         "via": json.loads(r["via_json"]), "ts": r["ts"]}
        for r in conn.execute(
            "SELECT * FROM provenance WHERE handle=? ORDER BY seq, id", (handle,)
        )
    ]


def get(conn: sqlite3.Connection, handle: str) -> dict[str, Any] | None:
    """A node with all derived fields; for claims the full ClaimNode view (paper §12)."""
    row = _row(conn, handle)
    if row is None:
        return None
    out: dict[str, Any] = {
        "handle": row["handle"],
        "type": row["type"],
        "space": row["space"],
        "state": row["state"],
        "text": row["text"],
        **json.loads(row["data_json"]),
    }
    if row["type"] == "claim":
        ev, so = support_counts(conn, handle)
        lineage = [
            {"spl_version": r["spl_version"], "claim_id": r["claim_id"]}
            for r in conn.execute(
                "SELECT * FROM canon_lineage WHERE handle=? ORDER BY seq", (handle,)
            )
        ]
        out.update(
            {
                "claim_id": row["claim_id"],
                "canonical_form": row["canonical_form"],
                "spl_version": row["spl_version"],
                "canonicalization_lineage": lineage,
                "category": row["category"],
                "modality": row["modality"],
                "predicate": row["predicate"],
                "subject": row["subject"],
                "object": row["object"],
                "scope": json.loads(row["scope_json"]) if row["scope_json"] else None,
                "uncertainty": json.loads(row["uncertainty_json"])
                if row["uncertainty_json"] else None,
                "domain_context": row["domain_context"],
                "half_life": row["half_life"],
                "impact": row["impact"],
                "genesis_claim": bool(row["genesis"]),
                "policy_state": row["policy_state"],
                "alexandria_status": vocab.ALEXANDRIA_STATUS[row["policy_state"]]
                if row["state"] == "active" or row["state"] == "proposed"
                else "DEPRECATED",
                "branch_parent": row["branch_parent"],
                "branch_depth": row["branch_depth"],
                "assumptions": [
                    r["dst"] for r in conn.execute(
                        "SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON' "
                        "AND state!='retired' ORDER BY created_seq", (handle,)
                    )
                ],
                "lit_status": lit_status(conn, handle),
                "support_evidential": ev,
                "support_social": so,
            }
        )
    elif row["genesis"]:
        out["genesis"] = True
    out["links"] = links_of(conn, handle)
    out["provenance"] = provenance(conn, handle)
    out["annotations"] = [
        {"handle": r["handle"], "kind": r["kind"], "text": r["text"], "open": bool(r["open"]),
         "answers": r["answers"]}
        for r in conn.execute(
            "SELECT * FROM annotations WHERE target=? ORDER BY seq", (handle,)
        )
    ]
    return out


def search(conn: sqlite3.Connection, query: str, *, limit: int = 20) -> list[str]:
    """Full-text search over node texts; returns handles, best match first."""
    terms = " ".join('"' + t.replace('"', '""') + '"' for t in query.split() if t)
    if not terms:
        return []
    return [
        r["handle"]
        for r in conn.execute(
            "SELECT handle FROM nodes_fts WHERE nodes_fts MATCH ? ORDER BY rank LIMIT ?",
            (terms, limit),
        )
    ]


def open_items(conn: sqlite3.Connection) -> dict[str, list[str]]:
    """What needs attention: proposals, conflicts, branches, challenges, literature gaps."""
    def handles(sql: str, *args: Any) -> list[str]:
        return [r[0] for r in conn.execute(sql, args)]

    gaps = [
        h
        for h in handles(
            "SELECT handle FROM nodes WHERE type='claim' AND state='active' AND "
            "(category='EMPIRICAL' OR modality IN ('evidence','established')) "
            "ORDER BY created_seq"
        )
        if lit_status(conn, h) == "none"
    ]
    # Most depended-upon gaps first (a gap many claims rest on matters most).
    dep = {
        h: conn.execute(
            "SELECT COUNT(*) FROM links WHERE dst=? AND state='active' AND rel IN "
            "('DERIVED_FROM','REFINES','EXTENDS')", (h,)
        ).fetchone()[0]
        for h in gaps
    }
    gaps.sort(key=lambda h: -dep[h])
    return {
        "proposed": handles(
            "SELECT handle FROM nodes WHERE state='proposed' "
            "UNION ALL SELECT handle FROM links WHERE state='proposed'"
        ),
        "contested": handles(
            "SELECT handle FROM nodes WHERE type='claim' AND policy_state='contested' "
            "AND state='active'"
        ),
        "flagged": handles("SELECT handle FROM nodes WHERE policy_state='flagged'"),
        "open_branches": handles("SELECT handle FROM branches WHERE status='OPEN'"),
        "open_challenges": handles(
            "SELECT handle FROM annotations WHERE kind='challenge' AND open=1"
        ),
        "pending_validation": handles(
            "SELECT handle FROM nodes WHERE type='claim' AND state='active' "
            "AND policy_state='pending'"
        ),
        "literature_gaps": gaps,
    }
