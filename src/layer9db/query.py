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


def withdrawal(conn: sqlite3.Connection, handle: str | None) -> sqlite3.Row | None:
    """F-15b (generation 9): the withdrawal of a source or evidence — of the node itself, or for
    evidence of its source — journaled by generation >= 9; None if it still counts. Earlier
    withdrawals are not recorded, so historical journals derive as before."""
    if not handle:
        return None
    row = conn.execute("SELECT handle, seq FROM withdrawals WHERE handle=?", (handle,)).fetchone()
    if row is not None:
        return row
    n = _row(conn, handle)
    if n is not None and n["type"] == "evidence":
        return withdrawal(conn, json.loads(n["data_json"] or "{}").get("source"))
    return None


def lit_status(conn: sqlite3.Connection, claim: str, *, count_withdrawn: bool = False) -> str:
    """none | mentioned | supported | contested | contradicted (rule-derived, Architecture §8).

    Only active links to literature count; own chats and notes never do. From generation 9 a
    withdrawn source or evidence does not count (``count_withdrawn`` only to see what a status
    rested on before, rules._lost_foundation).
    """
    support = mention = contra = False
    for r in access.visible_links(conn, conn.execute(
        "SELECT * FROM links l WHERE l.src=? AND l.state='active'", (claim,)
    ).fetchall()):
        if r["rel"] not in vocab.EVIDENTIAL_RELATIONS | {"MENTIONED_IN", "CONTRADICTED_BY"}:
            continue
        if not count_withdrawn and withdrawal(conn, r["dst"]) is not None:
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
    evidence link is active and, from generation 9, its source or evidence is not withdrawn."""
    evid = social = 0
    for r in conn.execute("SELECT evidential, link, seq FROM support_events WHERE claim=?",
                          (claim,)):
        if access.claim_embargoed(conn, claim, r["seq"]):
            continue  # recorded after the freeze of a blind round (ADR-0003 §2)
        if r["evidential"]:
            st = conn.execute("SELECT state, dst FROM links WHERE handle=?",
                              (r["link"],)).fetchone()
            # F-15b: a withdrawn source or evidence no longer counts (generation 9)
            if st and st["state"] == "active" and withdrawal(conn, st["dst"]) is None:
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
    # ADR-0009 rule 3: a rejected proof, an undecided or failed check is a reusable negative
    # result, never a refutation
    for c in access.visible_checks(conn, "claim=? AND result IN ('rejected', 'undecided', "
                                   "'error') AND reproduces IS NULL", (target,)):
        out.append({"handle": c["handle"], "method": c["method"], "result": c["result"],
                    **json.loads(c["data_json"])})
    return out


def checks_of(conn: sqlite3.Connection, claim: str, *, reader: str | None = None
              ) -> list[dict[str, Any]]:
    """Recorded checks of a claim with their derived state (ADR-0009), reproductions included."""
    from .rules import check_states

    states = {c["handle"]: c for c in check_states(conn, claim)}
    out = []
    for c in access.visible_checks(conn, "claim=?", (claim,), reader=reader):
        item = {k: c[k] for k in ("handle", "method", "kind", "result", "scope", "author",
                                  "reproduces", "seq")}
        item.update(json.loads(c["data_json"]))
        if c["handle"] in states:
            item["derived"] = states[c["handle"]]
        out.append(item)
    return out


def method_versions(conn: sqlite3.Connection, method: str) -> list[str]:
    """The SUPERSEDES chain through ``method``, oldest first (ADR-0009 E1)."""
    from .rules import method_lineage

    return method_lineage(conn, method)


def method_record(conn: sqlite3.Connection, method: str, *, reader: str | None = None
                  ) -> dict[str, Any]:
    """Provenance and track record of one method version (ADR-0009 rule 8, E6). Counts only:
    no reliability rate, no probability, no error rate without an independent reference. The
    record belongs to exactly this version; nothing is inherited along SUPERSEDES."""
    from .rules import check_states, method_suspension

    m = _row(conn, method)
    if m is None or m["type"] != "method":
        raise KeyError(f"{method} is not a method")
    uses = [c for c in access.visible_checks(conn, "method=?", (method,), reader=reader)
            if not c["reproduces"]]
    states = {}
    for claim in sorted({c["claim"] for c in uses}):
        states.update({s["handle"]: s for s in check_states(conn, claim)})
    results: dict[str, int] = {}
    reproduced = suspended = agree = disagree = 0
    for c in uses:
        results[c["result"]] = results.get(c["result"], 0) + 1
        st = states.get(c["handle"], {})
        reproduced += st.get("level") == "reproduced"
        suspended += bool(st.get("suspended"))
        if c["result"] not in ("holds", "witness_against"):
            continue
        for o in states.values():
            if (o["method"] == method or o["handle"] == c["handle"] or o["kind"] == c["kind"]
                    or o["result"] not in ("holds", "witness_against")
                    or not (o["refutes"] or o["verifies"])):
                continue
            same_claim = conn.execute("SELECT claim FROM checks WHERE handle=?",
                                      (o["handle"],)).fetchone()[0] == c["claim"]
            if same_claim:
                agree += o["result"] == c["result"]
                disagree += o["result"] != c["result"]
    data = json.loads(m["data_json"])
    return {
        "method": method, "title": m["text"], "state": m["state"],
        "check_kind": data.get("check_kind"), "preconditions": data.get("preconditions"),
        "limits": data.get("limits"), "scope": data.get("scope"),
        "artifact": data.get("artifact"), "tool": data.get("tool"),
        "versions": method_versions(conn, method),
        "provenance": provenance(conn, method, reader=reader),
        "uses": len(uses), "results": dict(sorted(results.items())),
        "reproduced": reproduced, "suspended_now": suspended,
        "confirmed_by_other_kind": agree, "contradicted_by_other_kind": disagree,
        "objections_against_checks": sorted(
            o["handle"] for o in access.visible_objections(conn, "1", (), reader=reader)
            if o["against"] in {c["handle"] for c in uses}),
        "suspension": method_suspension(conn, method),
        "claims_about_method": [r[0] for r in conn.execute(
            "SELECT src FROM links WHERE dst=? AND rel='CONCERNS_METHOD' "
            "AND state IN ('proposed', 'active') "
            "ORDER BY src", (method,))],
    }


def methods_for(conn: sqlite3.Connection, check_kind: str, *, reader: str | None = None
                ) -> list[dict[str, Any]]:
    """Existing methods of a kind with their record, so that a suitable one is found before a
    new one is built (ADR-0009 rule 6). Withdrawn methods are left out; superseded versions are
    listed with their successors in ``versions``."""
    if check_kind not in vocab.CHECK_KINDS:
        raise ValueError(f"check_kind must be one of {vocab.CHECK_KINDS}")
    return [method_record(conn, r[0], reader=reader) for r in conn.execute(
        "SELECT handle FROM nodes WHERE type='method' AND state!='deprecated' "
        "AND json_extract(data_json, '$.check_kind')=? ORDER BY created_seq", (check_kind,))]


def dependents_of_method(conn: sqlite3.Connection, method: str, *, reader: str | None = None
                         ) -> list[dict[str, Any]]:
    """Every result that depends on a method (ADR-0009 rule 6): its checks (reproductions
    included) and their claims with the current derived status. When a method is found faulty
    (objection against it, or a claim about it refuted or contested), these are the results to
    re-examine; the engine marks claims whose check would have decided ``needs_rereview`` and
    never reverses a verdict by itself."""
    out = []
    for c in access.visible_checks(conn, "method=?", (method,), reader=reader):
        n = _row(conn, c["claim"])
        out.append({"check": c["handle"], "claim": c["claim"], "result": c["result"],
                    "reproduces": c["reproduces"], "claim_status": n["epistemic_status"]})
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


# ── checkability and method finding (ADR-0010) ───────────────────────────────────────────────

def classifications_of(conn: sqlite3.Connection, claim: str, *, reader: str | None = None
                       ) -> list[dict[str, Any]]:
    """Every visible classification of a claim, oldest first."""
    out = []
    for z in access.visible_classifications(conn, "claim=?", (claim,), reader=reader):
        out.append({"handle": z["handle"], "author": z["author"], "family": z["family"],
                    "routes": json.loads(z["routes_json"]), **json.loads(z["data_json"]),
                    "seq": z["seq"]})
    return out


def checkability(conn: sqlite3.Connection, claim: str, *, reader: str | None = None
                 ) -> dict[str, Any]:
    """The effective classification of a claim (ADR-0010 E1): the latest classification per
    author; ``settled`` when at least one identity other than the claim's authors classified it
    with routes. Routes are the union over the current classifications, each with who proposed
    it; disagreement stays visible (``by``), nothing is decided by majority."""
    from .conflicts import claim_authors

    authors = claim_authors(conn, claim)
    latest: dict[str, dict[str, Any]] = {}
    for z in classifications_of(conn, claim, reader=reader):
        latest[z["author"]] = z
    current = sorted(latest.values(), key=lambda z: z["seq"])
    routes: dict[str, dict[str, Any]] = {}
    features: dict[str, bool] = {}
    formalization = None
    flags: dict[str, list[str]] = {"unclear": [], "assumptions_incomplete": [],
                                   "scope_unclear": []}
    for z in current:
        for rt in z["routes"]:
            e = routes.setdefault(rt["route"], {"route": rt["route"], "reach": rt["reach"],
                                                "by": [], "reasons": []})
            e["by"].append(z["handle"])
            e["reasons"].append(rt["reason"])
        for k, v in (z.get("features") or {}).items():
            features[k] = features.get(k, False) or v
        if z.get("formalization"):
            formalization = {"text": z["formalization"], "sha": z["formalization_sha"],
                             "by": z["handle"]}
        for k in flags:
            if z.get(k):
                flags[k].append(z["handle"])
    independent = [z for z in current if z["author"] not in authors]
    settled = any(z["routes"] for z in independent)
    return {"claim": claim, "settled": settled, "current": [z["handle"] for z in current],
            "routes": [routes[r] for r in vocab.ROUTES if r in routes],
            "features": features, "formalization": formalization, **flags}


def methods_testing(conn: sqlite3.Connection, claim: str) -> list[dict[str, Any]]:
    """Methods found for a claim (ADR-0010 E2): a check method, or a version of one, linked to
    the claim with ``TESTS``. Methods of the same kind without the link are candidates only."""
    from .rules import method_examination, method_lineage

    out, seen = [], set()
    for (m,) in conn.execute(
        "SELECT l.src FROM links l JOIN nodes n ON n.handle=l.src WHERE l.dst=? AND "
        "l.rel='TESTS' AND l.state!='retired' AND n.type='method' ORDER BY l.created_seq",
        (claim,)
    ):
        for h in method_lineage(conn, m):
            if h in seen:
                continue
            seen.add(h)
            row = _row(conn, h)
            data = json.loads(row["data_json"] or "{}")
            if data.get("check_kind") is None:
                continue
            out.append({"method": h, "title": row["text"], "kind": data["check_kind"],
                        "routes": data.get("routes"), "state": row["state"],
                        **method_examination(conn, h)})
    return out


def method_status(conn: sqlite3.Connection, method: str) -> dict[str, Any]:
    from .rules import method_examination

    return {"method": method, **method_examination(conn, method)}
