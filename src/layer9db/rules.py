"""Rule set: derive epistemic status and assurance flags from recorded review events.

ADR-0001 §4–§5. Pure read functions over the materialised tables: no LLM, no clock, no
randomness. The engine calls :func:`derive` inside ``_apply`` for every affected claim, so the
stored status is a deterministic function of the journal.

Nothing here can be *set*. A status or a flag exists only because the events it is derived from
exist; :func:`derive` returns the evidence handles for every flag and the reasons for the status.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from . import vocab
from .canonical import canonical_json, sha256_hex

# ── rule sets ───────────────────────────────────────────────────────────────────────────────

DEFAULT_RULESET_VERSION = "rs-1"
DEFAULT_PARAMS: dict[str, Any] = {
    "min_blind_reviews": 2,
    "min_families": 2,
    "min_independent_lines": 2,
    "block_on_shared_source": True,
    "max_open_objection_severity": "minor",  # anything above blocks validation
    "require_verified_human_auth": False,    # ADR-0001 W8 (Variante A), off until the Action
    "empirical_needs": ["literature", "experimental"],  # any of
    "non_empirical_needs": ["independent_derivation"],
}
_SEVERITY_RANK = {"minor": 1, "major": 2, "critical": 3}


def ruleset_hash(params: dict[str, Any]) -> str:
    return sha256_hex(canonical_json(params))


def validate_params(params: dict[str, Any]) -> dict[str, Any]:
    merged = {**DEFAULT_PARAMS, **params}
    unknown = set(params) - set(DEFAULT_PARAMS)
    if unknown:
        raise ValueError(f"unknown rule parameters: {sorted(unknown)}")
    for key in ("min_blind_reviews", "min_families", "min_independent_lines"):
        if not isinstance(merged[key], int) or merged[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    if merged["max_open_objection_severity"] not in _SEVERITY_RANK:
        raise ValueError("max_open_objection_severity must be minor | major | critical")
    return merged


def load_params(conn: sqlite3.Connection, version: str) -> dict[str, Any]:
    row = conn.execute("SELECT params_json FROM rulesets WHERE version=?", (version,)).fetchone()
    return json.loads(row[0]) if row else dict(DEFAULT_PARAMS)


# ── objections ──────────────────────────────────────────────────────────────────────────────

def objection_state(conn: sqlite3.Connection, handle: str) -> str:
    """withdrawn | dismissed | sustained | open (ADR-0001 §5.5). No majority rule."""
    o = conn.execute("SELECT * FROM objections WHERE handle=?", (handle,)).fetchone()
    if o["dismissed"]:
        return "dismissed"
    latest: dict[str, str] = {}
    for r in conn.execute(
        "SELECT responder, stance FROM objection_responses WHERE objection=? ORDER BY seq, id",
        (handle,),
    ):
        latest[r["responder"]] = r["stance"]
    if latest.get(o["raised_by"]) == "withdraw":
        return "withdrawn"
    if o["round"]:
        participants = {
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT reviewer FROM reviews WHERE round=? AND stage='initial'",
                (o["round"],),
            )
        } - {o["raised_by"]}
    else:
        participants = set(latest) - {o["raised_by"]}
    if participants and all(latest.get(p) == "concede" for p in participants):
        return "sustained"
    return "open"


def _objections(conn: sqlite3.Connection, claim: str) -> list[dict[str, Any]]:
    out = []
    for o in conn.execute("SELECT * FROM objections WHERE claim=? ORDER BY seq", (claim,)):
        out.append({**dict(o), "state": objection_state(conn, o["handle"])})
    return out


# ── review analysis ─────────────────────────────────────────────────────────────────────────

def final_reviews(conn: sqlite3.Connection, rnd: str) -> list[sqlite3.Row]:
    """The latest review of every reviewer in a round (earlier ones stay in the table)."""
    latest: dict[str, sqlite3.Row] = {}
    for r in conn.execute("SELECT * FROM reviews WHERE round=? ORDER BY seq", (rnd,)):
        latest[r["reviewer"]] = r
    return list(latest.values())


def _basis(conn: sqlite3.Connection, review: str) -> frozenset[str]:
    return frozenset(
        r[0] for r in conn.execute("SELECT handle FROM review_basis WHERE review=?", (review,))
    )


def _initial_of(conn: sqlite3.Connection, rnd: str, reviewer: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM reviews WHERE round=? AND reviewer=? AND stage='initial'", (rnd, reviewer)
    ).fetchone()


@dataclass
class Lines:
    count: int
    groups: list[list[str]]
    families: set[str]
    shared_source: frozenset[str]   # sources/evidence present in the basis of ALL supporters
    merged_by_dependency: bool      # some union was caused by adoption / identical basis


def derivation_lines(conn: sqlite3.Connection, supporters: list[sqlite3.Row]) -> Lines:
    """Union-find over supporting reviews (ADR-0001 §4). Derivation kind and origin are taken
    from each reviewer's *initial* review: a derivation adopted during the discussion is not an
    independent line, whatever the revision says."""
    parent = {r["handle"]: r["handle"] for r in supporters}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    merged_dep = False

    def union(a: str, b: str, *, dependency: bool) -> None:
        nonlocal merged_dep
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
            if dependency:
                merged_dep = True

    info = {}
    for r in supporters:
        init = _initial_of(conn, r["round"], r["reviewer"]) or r
        info[r["handle"]] = {
            "family": r["family"],
            "kind": init["derivation_kind"],
            "from": init["derivation_from"],
            "basis": _basis(conn, r["handle"]) | _basis(conn, init["handle"]),
            "reviewer": r["reviewer"],
            "initial": init["handle"],
        }
    handles = sorted(info)
    by_initial = {info[h]["initial"]: h for h in handles}
    for i, a in enumerate(handles):
        for b in handles[i + 1:]:
            ia, ib = info[a], info[b]
            if ia["family"] == ib["family"]:
                union(a, b, dependency=False)
            if (ia["kind"] == "adopted" and ib["kind"] == "adopted" and ia["from"]
                    and ia["from"] == ib["from"]):
                union(a, b, dependency=True)
            if (ia["kind"] != "own" and ib["kind"] != "own" and ia["basis"]
                    and ia["basis"] == ib["basis"]):
                union(a, b, dependency=True)
    for h in handles:
        src = info[h]["from"]
        if info[h]["kind"] != "adopted" or not src:
            continue
        if src in by_initial:
            union(h, by_initial[src], dependency=True)
            continue
        # adopted from a review outside this set (e.g. an earlier round): the derivation
        # belongs to that review's author and family
        origin = conn.execute(
            "SELECT reviewer, family FROM reviews WHERE handle=?", (src,)
        ).fetchone()
        if origin is None:
            continue
        for other in handles:
            if other != h and (info[other]["reviewer"] == origin["reviewer"]
                               or info[other]["family"] == origin["family"]):
                union(h, other, dependency=True)

    groups: dict[str, list[str]] = defaultdict(list)
    for h in handles:
        groups[find(h)].append(h)
    bases = [info[h]["basis"] for h in handles if info[h]["basis"]]
    shared = frozenset.intersection(*bases) if len(bases) >= 2 and len(bases) == len(
        handles) else frozenset()
    return Lines(
        count=len(groups),
        groups=sorted(groups.values()),
        families={info[h]["family"] for h in handles},
        shared_source=shared,
        merged_by_dependency=merged_dep,
    )


# ── the derivation ──────────────────────────────────────────────────────────────────────────

@dataclass
class Derived:
    status: str
    flags: int
    flag_evidence: dict[str, list[str]]
    reasons: list[str]

    def as_json(self) -> str:
        return canonical_json({"flags": self.flag_evidence, "reasons": self.reasons})


def _active_links(conn: sqlite3.Connection, claim: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT l.*, n.type AS dst_type, n.data_json AS dst_data, n.state AS dst_state, "
        "n.epistemic_status AS dst_status FROM links l JOIN nodes n ON n.handle=l.dst "
        "WHERE l.src=? AND l.state='active'", (claim,)
    ).fetchall()


def _source_of(conn: sqlite3.Connection, handle: str) -> sqlite3.Row | None:
    n = conn.execute("SELECT * FROM nodes WHERE handle=?", (handle,)).fetchone()
    if n is None:
        return None
    if n["type"] == "evidence":
        return conn.execute(
            "SELECT * FROM nodes WHERE handle=?", (json.loads(n["data_json"])["source"],)
        ).fetchone()
    return n if n["type"] == "source" else None


def derive(conn: sqlite3.Connection, claim: str) -> Derived:
    from .query import lit_status  # local import: query imports nothing from here

    node = conn.execute("SELECT * FROM nodes WHERE handle=?", (claim,)).fetchone()
    ev: dict[str, list[str]] = defaultdict(list)
    reasons: list[str] = []

    rounds = conn.execute(
        "SELECT * FROM rounds WHERE claim=? ORDER BY created_seq", (claim,)
    ).fetchall()
    reviews = conn.execute(
        "SELECT * FROM reviews WHERE claim=? ORDER BY seq", (claim,)
    ).fetchall()
    objections = _objections(conn, claim)
    links = _active_links(conn, claim)

    # ── flags ────────────────────────────────────────────────────────────────────────────
    llm_families: set[str] = set()
    for r in reviews:
        if r["reviewer_kind"] == "llm":
            ev["LLM_REVIEWED"].append(r["handle"])
            llm_families.add(r["family"])
        if r["reviewer_kind"] == "human":
            ev["HUMAN_REVIEWED"].append(r["handle"])
        if r["derivation_kind"] == "own" and r["independence"] != "contaminated":
            ev["INDEPENDENT_DERIVATION"].append(r["handle"])
        comp = json.loads(r["body_json"]).get("computation") or {}
        if comp.get("reproduces") and comp.get("matches") is True:
            orig = conn.execute(
                "SELECT reviewer FROM reviews WHERE handle=?", (comp["reproduces"],)
            ).fetchone()
            if orig is not None and orig["reviewer"] != r["reviewer"]:
                ev["COMPUTATION_REPRODUCED"].append(r["handle"])
    if len(llm_families) >= 2:
        ev["MULTI_FAMILY_REVIEWED"] = [
            r["handle"] for r in reviews if r["reviewer_kind"] == "llm"
        ]

    params_by_round = {r["handle"]: load_params(conn, r["ruleset"]) for r in rounds}
    for rnd in rounds:
        p = params_by_round[rnd["handle"]]
        if rnd["blind_closed_seq"] is not None:
            blind = [
                r["handle"] for r in reviews
                if r["round"] == rnd["handle"] and r["stage"] == "initial"
                and r["independence"] != "contaminated"
            ]
            if len(blind) >= p["min_blind_reviews"]:
                ev["BLIND_REVIEW_COMPLETED"] += [rnd["handle"], *blind]
        if rnd["phase"] == "closed" and rnd["anti_delphi_held"]:
            initial = {r["reviewer"] for r in reviews
                       if r["round"] == rnd["handle"] and r["stage"] == "initial"}
            revised = {r["reviewer"] for r in reviews
                       if r["round"] == rnd["handle"] and r["stage"] == "revision"}
            if initial and initial <= revised:
                ev["ANTI_DELPHI_COMPLETED"].append(rnd["handle"])

    for lk in links:
        if lk["rel"] not in vocab.EVIDENTIAL_RELATIONS:
            continue
        src = _source_of(conn, lk["dst"])
        sdata = json.loads(src["data_json"]) if src else {}
        if sdata.get("publication_status") == "peer_reviewed":
            ev["PEER_REVIEWED_SOURCE"].append(lk["handle"])
        if (lk["dst_type"] == "evidence"
                and json.loads(lk["dst_data"]).get("evidence_kind") == "experimental"
                and sdata.get("publication_status") != "retracted"):
            ev["EXPERIMENTALLY_SUPPORTED"].append(lk["handle"])

    for a in conn.execute(
        "SELECT * FROM assurance_events WHERE claim=? ORDER BY seq", (claim,)
    ):
        if a["kind"] == "external_confirmation" and a["verdict"] == "confirm":
            ev["EXTERNAL_EXPERT_CONFIRMED"].append(f"{a['subject']}@{a['seq']}")
        if a["kind"] == "extraction_check" and a["verdict"] == "faithful":
            ev["EXTRACTION_VERIFIED"].append(a["subject"])

    open_obj = [o for o in objections if o["state"] == "open"]
    if open_obj:
        ev["OPEN_OBJECTION"] = [o["handle"] for o in open_obj]

    # ── the latest closed round: final verdicts, lines, shared dependency ───────────────────
    closed = [r for r in rounds if r["phase"] == "closed"]
    last = closed[-1] if closed else None
    finals: list[sqlite3.Row] = []
    lines = None
    if last is not None:
        finals = final_reviews(conn, last["handle"])
        supporters = [r for r in finals if r["verdict"] == "support"]
        if supporters:
            lines = derivation_lines(conn, supporters)
            if lines.shared_source or lines.merged_by_dependency:
                ev["SHARED_DEPENDENCY"] = sorted(lines.shared_source) or [
                    h for g in lines.groups if len(g) > 1 for h in g
                ]

    flags = 0
    for name in vocab.FLAGS:
        if ev.get(name):
            flags |= vocab.FLAG_BIT[name]
    flag_evidence = {k: sorted(set(v)) for k, v in sorted(ev.items()) if v}

    def done(status: str) -> Derived:
        return Derived(status, flags, flag_evidence, reasons)

    # ── status, in order of precedence (ADR-0001 §5.2) ─────────────────────────────────────
    if node["state"] == "superseded":
        return done("superseded")
    if node["state"] == "deprecated":
        return done("withdrawn")

    sustained_crit = [o for o in objections
                      if o["state"] == "sustained" and o["severity"] == "critical"]
    if sustained_crit:
        reasons.append("sustained critical objection: "
                       + ", ".join(o["handle"] for o in sustained_crit))
        return done("refuted")

    lost = _lost_foundation(conn, claim, links, last)
    if lost:
        reasons += lost
        return done("needs_rereview")

    blocking = [o for o in open_obj if _SEVERITY_RANK[o["severity"]] >= 2]
    conflicts = [lk["handle"] for lk in links if lk["rel"] in vocab.CONFLICT_RELATIONS]
    conflicts += [
        r["handle"] for r in conn.execute(
            "SELECT handle FROM links WHERE dst=? AND rel='CONTRADICTS' AND state='active'",
            (claim,),
        )
    ]
    if blocking or conflicts:
        if blocking:
            reasons.append("open objection(s): " + ", ".join(o["handle"] for o in blocking))
        if conflicts:
            reasons.append("active contradiction link(s): " + ", ".join(sorted(conflicts)))
        return done("contested")

    if rounds and rounds[-1]["phase"] != "closed":
        reasons.append(f"review round {rounds[-1]['handle']} in phase {rounds[-1]['phase']}")
        return done("in_review")

    lit = lit_status(conn, claim)
    if last is not None:
        p = params_by_round[last["handle"]]
        verdicts = [r["verdict"] for r in finals]
        if "refute" in verdicts:
            # a refute without a sustained critical objection is reasoned dissent
            reasons.append("final verdicts include refute: reasoned dissent remains")
            return done("contested")
        missing = _validation_gaps(conn, node, last, finals, lines, ev, lit, p, open_obj)
        if not missing:
            reasons.append(f"all conditions of {last['ruleset']} met in {last['handle']}")
            return done("validated")
        reasons += [f"not validated: {m}" for m in missing]
        n_insuff = verdicts.count("insufficient_evidence")
        if n_insuff and n_insuff * 2 >= len(verdicts) or _sustained_evidence_gap(objections):
            return done("open_insufficient_evidence")
        support_fams = {r["family"] for r in finals if r["verdict"] == "support"}
        if len(support_fams) >= 2:
            return done("cross_model_checked")
        if support_fams:
            return done("provisionally_supported")
        return done("open_insufficient_evidence")

    if _sustained_evidence_gap(objections):
        reasons.append("sustained evidence-gap objection")
        return done("open_insufficient_evidence")
    if lit == "supported" or any(r["verdict"] == "support" for r in reviews):
        return done("provisionally_supported")
    return done("unchecked")


def _sustained_evidence_gap(objections: list[dict[str, Any]]) -> bool:
    return any(o["state"] == "sustained" and o["kind"] == "evidence_gap"
               and o["severity"] != "minor" for o in objections)


def _lost_foundation(conn: sqlite3.Connection, claim: str, links: list[sqlite3.Row],
                     last: sqlite3.Row | None) -> list[str]:
    out: list[str] = []
    for r in conn.execute(
        "SELECT l.dst, n.state FROM links l JOIN nodes n ON n.handle=l.dst "
        "WHERE l.src=? AND l.rel='DEPENDS_ON' AND l.state='active'", (claim,)
    ):
        if r["state"] in ("deprecated", "superseded"):
            out.append(f"assumption {r['dst']} was {r['state']}")
    for lk in links:
        if lk["rel"] == "DERIVED_FROM" and lk["dst_status"] in (
            "refuted", "superseded", "withdrawn", "needs_rereview"
        ):
            out.append(f"premise {lk['dst']} is {lk['dst_status']}")
    if last is not None:
        basis: set[str] = set()
        for lk in links:
            if lk["rel"] in vocab.EVIDENTIAL_RELATIONS:
                s = _source_of(conn, lk["dst"])
                if s is not None:
                    basis.add(s["handle"])
        for r in conn.execute("SELECT handle FROM reviews WHERE round=?", (last["handle"],)):
            for b in _basis(conn, r["handle"]):
                s = _source_of(conn, b)
                if s is not None:
                    basis.add(s["handle"])
        for s in sorted(basis):
            for a in conn.execute(
                "SELECT kind, seq FROM source_amendments WHERE source=? AND seq>? ORDER BY seq",
                (s, last["closed_seq"]),
            ):
                out.append(f"source {s} received a {a['kind']} after {last['handle']} closed")
    return out


def _validation_gaps(conn, node, rnd, finals, lines, ev, lit, p, open_obj) -> list[str]:
    gaps: list[str] = []
    has_assumption = conn.execute(
        "SELECT COUNT(*) FROM links l JOIN nodes n ON n.handle=l.dst WHERE l.src=? "
        "AND l.rel='DEPENDS_ON' AND l.state='active' AND n.state='active'", (node["handle"],)
    ).fetchone()[0]
    if not has_assumption:
        gaps.append("no active assumption (Alexandria X.4)")
    if rnd["handle"] not in ev.get("BLIND_REVIEW_COMPLETED", []):
        gaps.append(f"blind phase not completed with >= {p['min_blind_reviews']} "
                    "uncontaminated initial reviews")
    if rnd["handle"] not in ev.get("ANTI_DELPHI_COMPLETED", []):
        gaps.append("anti-Delphi phase not completed by every initial reviewer")
    verdicts = [r["verdict"] for r in finals]
    if not verdicts or any(v != "support" for v in verdicts):
        gaps.append("not every final verdict is support (majority does not validate)")
    if lines is None or len(lines.families) < p["min_families"]:
        gaps.append(f"fewer than {p['min_families']} model families support it")
    if lines is None or lines.count < p["min_independent_lines"]:
        gaps.append(f"fewer than {p['min_independent_lines']} independent derivation lines")
    if lines is not None and lines.shared_source and p["block_on_shared_source"]:
        gaps.append("every supporting review rests on "
                    + ", ".join(sorted(lines.shared_source))
                    + "; a review independent of it is required")
    limit = _SEVERITY_RANK[p["max_open_objection_severity"]]
    if any(_SEVERITY_RANK[o["severity"]] > limit for o in open_obj):
        gaps.append("open objection above the allowed severity")
    if node["category"] == "EMPIRICAL":
        ok = (("literature" in p["empirical_needs"] and lit == "supported")
              or ("experimental" in p["empirical_needs"]
                  and ev.get("EXPERIMENTALLY_SUPPORTED")))
        if not ok:
            gaps.append("EMPIRICAL claim without literature or experimental support")
    elif "independent_derivation" in p["non_empirical_needs"] and not ev.get(
        "INDEPENDENT_DERIVATION"
    ):
        gaps.append("no independent derivation documented")
    if p["require_verified_human_auth"]:
        row = conn.execute(
            "SELECT 1 FROM rounds WHERE handle=? AND auth='verified'", (rnd["handle"],)
        ).fetchone()
        if row is None:
            gaps.append("round was not opened with verified human authentication")
    return gaps


def flag_names(mask: int) -> list[str]:
    return [n for n in vocab.FLAGS if mask & vocab.FLAG_BIT[n]]
