"""Read side: claims with their derived fields, neighbourhoods, open items.

Everything derived here (``lit_status``, support counts, provenance) is computed from the
materialised tables by rules — never stored as a settable field and never estimated by an LLM.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import access, vocab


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
    for r in access.visible_links(conn, conn.execute(
        "SELECT * FROM links l WHERE l.src=? AND l.state='active'", (claim,)
    ).fetchall()):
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
    for r in conn.execute("SELECT evidential, link, seq FROM support_events WHERE claim=?",
                          (claim,)):
        if access.claim_embargoed(conn, claim, r["seq"]):
            continue  # recorded after the freeze of a blind round (ADR-0003 §2)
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
    rows = access.visible_links(conn, conn.execute(
        f"SELECT * FROM links WHERE (src=? OR dst=?){cond} ORDER BY created_seq",
        (handle, handle),
    ).fetchall())
    return [
        {"handle": r["handle"], "src": r["src"], "rel": r["rel"], "dst": r["dst"],
         "state": r["state"], **json.loads(r["data_json"])}
        for r in rows
    ]


def provenance(conn: sqlite3.Connection, handle: str, *, reader: str | None = None
               ) -> list[dict[str, Any]]:
    basis = access.frozen_basis(conn)
    return [
        {"seq": r["seq"], "op": r["op"], "role": r["role"], "actor": r["actor"],
         "via": json.loads(r["via_json"]), "ts": r["ts"]}
        for r in conn.execute(
            "SELECT * FROM provenance WHERE handle=? ORDER BY seq, id", (handle,)
        )
        if not access.touches_frozen(basis, (handle,), r["seq"])
        or (reader is not None and reader == r["actor"])
    ]


def get(conn: sqlite3.Connection, handle: str, *, reader: str | None = None
        ) -> dict[str, Any] | None:
    """A node with all derived fields; for claims the full ClaimNode view (paper §12).

    Content of sealed review rounds is visible only to its author (``reader``); see
    :mod:`layer9db.access`."""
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
                "proposition_id": row["proposition_id"],
                "identity": json.loads(row["identity_json"]) if row["identity_json"] else None,
                "same_proposition": [
                    r[0] for r in conn.execute(
                        "SELECT handle FROM nodes WHERE proposition_id=? AND handle!=? "
                        "ORDER BY created_seq", (row["proposition_id"], handle))
                ],
                "possible_duplicates": [
                    r[0] for r in conn.execute(
                        "SELECT handle FROM nodes WHERE similarity_key=? AND type='claim' AND "
                        "proposition_id!=? ORDER BY created_seq",
                        (row["similarity_key"], row["proposition_id"]))
                ] if row["similarity_key"] else [],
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
                "epistemic_status": row["epistemic_status"],
                "alexandria_status": vocab.ALEXANDRIA_STATUS.get(
                    row["epistemic_status"], "UNVALIDATED"),
                "flags": _flag_names(row["flags"] or 0),
                "flags_mask": row["flags"] or 0,
                **_status_detail(row),
                "evidence_levels": json.loads(row["status_json"] or "{}").get("levels", {}),
                "release_state": row["release_state"],
                "releases": [
                    dict(r) for r in conn.execute(
                        "SELECT level, status_at_release, override_reason, actor, auth, seq "
                        "FROM releases WHERE claim=? ORDER BY seq", (handle,))
                ],
                "review_rounds": [
                    {"round": r["handle"], "phase": r["phase"], "ruleset": r["ruleset"],
                     "blind_complete": bool(r["blind_complete"]),
                     "premature_reason": r["premature_reason"],
                     "aborted_reason": r["aborted_reason"]}
                    for r in conn.execute(
                        "SELECT * FROM rounds WHERE claim=? ORDER BY created_seq", (handle,))
                ],
                "objections": objections(conn, handle, reader=reader),
                "branch_parent": row["branch_parent"],
                "branch_depth": row["branch_depth"],
                "assumptions": [
                    r["dst"] for r in conn.execute(
                        "SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON' "
                        "AND state!='retired' ORDER BY created_seq", (handle,)
                    )
                ],  # premises are fixed at creation, never embargoed
                "lit_status": lit_status(conn, handle),
                "support_evidential": ev,
                "support_social": so,
            }
        )
    elif row["genesis"]:
        out["genesis"] = True
    out["links"] = links_of(conn, handle)
    out["provenance"] = provenance(conn, handle, reader=reader)
    basis = access.frozen_basis(conn)
    out["annotations"] = [
        {"handle": r["handle"], "kind": r["kind"], "text": r["text"]}
        for r in conn.execute(
            "SELECT * FROM annotations WHERE target=? ORDER BY seq", (handle,)
        )
        if not access.touches_frozen(basis, (handle,), r["seq"])
        or (reader is not None and reader == r["actor"])
    ]
    return out


def _flag_names(mask: int) -> list[str]:
    return [n for n in vocab.FLAGS if mask & vocab.FLAG_BIT[n]]


def _status_detail(row: sqlite3.Row) -> dict[str, Any]:
    st = json.loads(row["status_json"] or "{}")
    return {"flag_evidence": st.get("flags", {}), "status_reasons": st.get("reasons", [])}


def objections(conn: sqlite3.Connection, claim: str, *, reader: str | None = None
               ) -> list[dict[str, Any]]:
    from .rules import objection_state

    return [
        {"handle": o["handle"], "kind": o["kind"], "severity": o["severity"],
         "raised_by": o["raised_by"], "round": o["round"], "stage": o["stage"],
         "text": o["text"], "state": objection_state(conn, o["handle"])}
        for o in access.visible_objections(conn, "claim=?", (claim,), reader=reader)
    ]


def dead_ends(conn: sqlite3.Connection, target: str) -> list[dict[str, Any]]:
    """Failed or inconclusive attempts on a hypothesis/question: reusable negative results."""
    out = []
    for r in conn.execute(
        "SELECT n.* FROM nodes n JOIN links l ON l.src=n.handle AND l.rel='ATTEMPTS' "
        "WHERE l.dst=? AND n.type='attempt' ORDER BY n.created_seq", (target,)
    ):
        d = json.loads(r["data_json"])
        if d["result"] in ("failure", "inconclusive", "partial"):
            out.append({"handle": r["handle"], "description": r["text"], **d})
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
    """What needs attention: proposals, conflicts, rounds, objections, literature gaps."""
    from .rules import objection_state as _objection_state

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
        h: len(access.visible_links(conn, conn.execute(
            "SELECT * FROM links WHERE dst=? AND state='active' AND rel IN "
            "('DERIVED_FROM','REFINES','EXTENDS')", (h,)
        ).fetchall()))
        for h in gaps
    }
    gaps.sort(key=lambda h: -dep[h])
    basis = access.frozen_basis(conn)
    return {
        "proposed": handles("SELECT handle FROM nodes WHERE state='proposed'") + [
            r["handle"] for r in access.visible_links(conn, conn.execute(
                "SELECT * FROM links WHERE state='proposed' ORDER BY created_seq").fetchall())
        ],
        "contested": handles(
            "SELECT handle FROM nodes WHERE type='claim' AND epistemic_status='contested' "
            "ORDER BY created_seq"
        ),
        "needs_rereview": handles(
            "SELECT handle FROM nodes WHERE type='claim' AND epistemic_status='needs_rereview' "
            "ORDER BY created_seq"
        ),
        "open_rounds": handles(
            "SELECT handle FROM rounds WHERE phase!='closed' ORDER BY created_seq"
        ),
        "open_objections": [
            o["handle"] for o in access.visible_objections(conn, "1", ())
            if _objection_state(conn, o["handle"]) == "open"
        ],
        "shared_dependency": handles(
            "SELECT handle FROM nodes WHERE type='claim' AND (flags & ?) != 0 "
            "ORDER BY created_seq", vocab.FLAG_BIT["SHARED_DEPENDENCY"]
        ),
        "open_branches": [
            r["handle"] for r in conn.execute(
                "SELECT * FROM branches WHERE status='OPEN' ORDER BY created_seq")
            if not access.touches_frozen(basis, (r["claim_a"], r["claim_b"]), r["created_seq"])
        ],
        "unchecked": handles(
            "SELECT handle FROM nodes WHERE type='claim' AND state='active' "
            "AND epistemic_status='unchecked' ORDER BY created_seq"
        ),
        "literature_gaps": gaps,
        # sealed rounds whose reveal failed: a human decides (premature disclosure or abort)
        "rounds_needing_a_human": handles(
            "SELECT DISTINCT p.round FROM round_problems p JOIN rounds r ON r.handle=p.round "
            "WHERE r.phase='blind' ORDER BY p.seq"
        ),
    }
