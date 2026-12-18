"""Rule set: derive epistemic status, assurance flags and evidence levels from recorded events.

ADR-0001 §4–§5, corrected by ADR-0002. Pure read functions over the materialised tables: no
LLM, no clock, no randomness. The engine calls :func:`derive` inside ``_apply`` for every
affected claim, so the stored status is a deterministic function of the journal.

Nothing here can be *set*. Two principles from ADR-0002:

* **Sealed content does not exist for the derivation.** Reviews and objections of a round that has
  not been disclosed are ignored (``access``), so neither status, flags, reasons nor history can
  leak them.
* **Evidence levels** ``claimed < documented < verified < reproduced``. A self-declaration is at
  most ``claimed`` and never sets a flag bit (``vocab.FLAG_MIN_LEVEL``).
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from . import access, vocab
from .canonical import canonical_json, sha256_hex

# ── rule sets ───────────────────────────────────────────────────────────────────────────────

DEFAULT_RULESET_VERSION = "rs-2"
DEFAULT_PARAMS: dict[str, Any] = {
    "min_blind_reviews": 2,
    "min_families": 2,
    "min_independent_lines": 2,          # lines that contain a documented own derivation
    "block_on_shared_source": True,
    "max_open_objection_severity": "minor",  # anything above blocks validation
    "require_verified_human_auth": False,    # ADR-0001 W8 (Variante A), off until the Action
    "empirical_needs": ["literature", "experimental"],  # any of
    "non_empirical_needs": ["independent_derivation"],
    "min_derivation_level": "reproduced",    # for independent_derivation (ADR-0002 §1)
}
# Optional parameters: absent from DEFAULT_PARAMS, so that existing rule sets (and their hashes,
# which are part of journaled packet hashes) stay byte-identical. ADR-0007.
OPTIONAL_PARAMS: dict[str, Any] = {
    "status_logic": 1,   # 1: ADR-0001/0002 precedence; 2: ADR-0007 (meaning by objection kind)
                         # 3: as 2, and FORMALLY_VERIFIED counts as one derivation line (ADR-0009)
                         # 4: as 3, and the deterministic validation route (ADR-0011); applies
                         #    to every claim once adopted (adopt_ruleset)
}
_SEVERITY_RANK = {"minor": 1, "major": 2, "critical": 3}
_RANK = vocab.LEVEL_RANK


def ruleset_hash(params: dict[str, Any]) -> str:
    return sha256_hex(canonical_json(params))


def validate_params(params: dict[str, Any]) -> dict[str, Any]:
    merged = {**DEFAULT_PARAMS, **params}
    unknown = set(params) - set(DEFAULT_PARAMS) - set(OPTIONAL_PARAMS)
    if unknown:
        raise ValueError(f"unknown rule parameters: {sorted(unknown)}")
    for key in ("min_blind_reviews", "min_families", "min_independent_lines"):
        if not isinstance(merged[key], int) or merged[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    if merged["max_open_objection_severity"] not in _SEVERITY_RANK:
        raise ValueError("max_open_objection_severity must be minor | major | critical")
    if merged["min_derivation_level"] not in ("documented", "reproduced"):
        raise ValueError("min_derivation_level must be documented | reproduced")
    if "status_logic" in merged and merged["status_logic"] not in (1, 2, 3, 4):
        raise ValueError("status_logic must be 1, 2, 3 or 4")
    return merged


def status_logic(params: dict[str, Any]) -> int:
    return int(params.get("status_logic", OPTIONAL_PARAMS["status_logic"]))


def adopted_ruleset(conn: sqlite3.Connection) -> tuple[str, dict[str, Any]] | None:
    """ADR-0011 E5: the rule set adopted by the latest documented rule change (adopt_ruleset),
    which governs every claim from that journal position on; None before any adoption (every
    historical journal), so earlier derivations replay unchanged."""
    row = conn.execute("SELECT version FROM ruleset_adoptions ORDER BY seq DESC LIMIT 1"
                       ).fetchone()
    if row is None:
        return None
    return row[0], load_params(conn, row[0])


def load_params(conn: sqlite3.Connection, version: str) -> dict[str, Any]:
    row = conn.execute("SELECT params_json FROM rulesets WHERE version=?", (version,)).fetchone()
    return json.loads(row[0]) if row else dict(DEFAULT_PARAMS)


# ── objections ──────────────────────────────────────────────────────────────────────────────

def objection_state(conn: sqlite3.Connection, handle: str) -> str:
    """withdrawn | dismissed | sustained | open (ADR-0001 §5.5). No majority rule."""
    o = conn.execute("SELECT * FROM objections WHERE handle=?", (handle,)).fetchone()
    # responses and dismissals recorded while the claim's information state is frozen are not
    # effective before disclosure (ADR-0003 §2)
    if o["dismissed"] and access.response_effective(conn, o, o["dismissed_seq"] or 0):
        return "dismissed"
    latest: dict[str, str] = {}
    for r in conn.execute(
        "SELECT responder, stance, seq FROM objection_responses WHERE objection=? "
        "ORDER BY seq, id", (handle,),
    ):
        if access.response_effective(conn, o, r["seq"]):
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
    return [{**dict(o), "state": objection_state(conn, o["handle"])}
            for o in access.visible_objections(conn, "claim=?", (claim,))]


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


def _body(r: sqlite3.Row) -> dict[str, Any]:
    return json.loads(r["body_json"])


def _documented_own(r: sqlite3.Row) -> bool:
    return (r["derivation_kind"] == "own" and r["derivation_level"] == "documented"
            and r["independence"] != "contaminated")


def examinations(conn: sqlite3.Connection, rnd: str) -> list[tuple[str, str, str]]:
    """(examiner, examined review, finding) from the cross-examinations of a round."""
    out = []
    for r in conn.execute(
        "SELECT reviewer, body_json FROM reviews WHERE round=? AND stage='revision' ORDER BY seq",
        (rnd,),
    ):
        for e in (json.loads(r["body_json"]).get("cross_examination") or {}).get("examined", []):
            out.append((r["reviewer"], e["review"], e["finding"]))
    return out


@dataclass
class Lines:
    count: int                      # all derivation lines among the supporters
    independent: int                # lines containing a documented own derivation
    groups: list[list[str]]
    families: set[str]
    shared_source: frozenset[str]   # sources/evidence present in the basis of ALL supporters
    merged_by_dependency: bool      # some union was caused by adoption / basis / identical work


def derivation_lines(conn: sqlite3.Connection, supporters: list[sqlite3.Row]) -> Lines:
    """Union-find over supporting reviews (ADR-0001 §4, ADR-0002 §1). Kind, origin and work
    product come from each reviewer's *initial* review: a derivation adopted during the
    discussion is not an independent line, whatever the revision says."""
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
            "work": init["work_hash"],
            "documented_own": _documented_own(init),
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
            if ia["work"] and ia["work"] == ib["work"]:
                # the same documented argument submitted twice is one derivation
                union(a, b, dependency=True)
    for h in handles:
        src = info[h]["from"]
        if info[h]["kind"] != "adopted" or not src:
            continue
        if src in by_initial:
            union(h, by_initial[src], dependency=True)
            continue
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
    independent = sum(1 for g in groups.values() if any(info[h]["documented_own"] for h in g))
    bases = [info[h]["basis"] for h in handles if info[h]["basis"]]
    shared = frozenset.intersection(*bases) if len(bases) >= 2 and len(bases) == len(
        handles) else frozenset()
    return Lines(
        count=len(groups),
        independent=independent,
        groups=sorted(groups.values()),
        families={info[h]["family"] for h in handles},
        shared_source=shared,
        merged_by_dependency=merged_dep,
    )


# ── round-level evidence levels ─────────────────────────────────────────────────────────────

def blind_level(conn: sqlite3.Connection, rnd: sqlite3.Row, params: dict[str, Any]) -> str:
    """claimed: disclosed; documented: regular disclosure with every planned review in and at
    least ``min_blind_reviews`` declared, uncontaminated reviews; verified: those are all
    technically enforced (not reachable today)."""
    if rnd["blind_closed_seq"] is None:
        return "none"
    if not rnd["blind_complete"]:
        return "claimed"
    initial = conn.execute(
        "SELECT independence FROM reviews WHERE round=? AND stage='initial'", (rnd["handle"],)
    ).fetchall()
    clean = [r[0] for r in initial if r[0] in ("declared", "enforced")]
    if len(clean) < params["min_blind_reviews"]:
        return "claimed"
    return "verified" if all(x == "enforced" for x in clean) else "documented"


def anti_delphi_level(conn: sqlite3.Connection, rnd: sqlite3.Row) -> str:
    """claimed: the phase was held and closed; documented: every initial reviewer filed a
    revision (each revision carries a full cross-examination, enforced by the engine)."""
    if rnd["phase"] != "closed" or not rnd["anti_delphi_held"]:
        return "none"
    initial = {r[0] for r in conn.execute(
        "SELECT reviewer FROM reviews WHERE round=? AND stage='initial'", (rnd["handle"],))}
    revised = {r[0] for r in conn.execute(
        "SELECT reviewer FROM reviews WHERE round=? AND stage='revision'", (rnd["handle"],))}
    return "documented" if initial and initial <= revised else "claimed"


# ── checks executed outside the engine (ADR-0009) ──────────────────────────────────────────

_SUSPENDING_CLAIM_STATES = ("refuted", "contested", "needs_rereview")


def method_lineage(conn: sqlite3.Connection, method: str) -> list[str]:
    """The SUPERSEDES chain through ``method``, oldest first (ADR-0009 E1)."""
    def step(h: str, col_from: str, col_to: str) -> str | None:
        row = conn.execute(f"SELECT {col_to} FROM links WHERE {col_from}=? AND rel='SUPERSEDES' "
                           "AND state!='retired' ORDER BY created_seq LIMIT 1", (h,)).fetchone()
        return row[0] if row else None
    older, newer, seen = [], [], {method}
    h = method
    while (h := step(h, "src", "dst")) and h not in seen:
        older.insert(0, h)
        seen.add(h)
    h = method
    while (h := step(h, "dst", "src")) and h not in seen:
        newer.append(h)
        seen.add(h)
    return [*older, method, *newer]


def method_examination(conn: sqlite3.Connection, method: str) -> dict[str, Any]:
    """Fitness of a method as its own object of examination (ADR-0010 E2). Only identities other
    than the method's author examine it (enforced in the engine). ``status``:
    ``withdrawn`` | ``suspended`` (ADR-0009 suspension) | ``disputed`` (an ``unfit`` verdict) |
    ``examined`` (at least one independent ``fit``) | ``unexamined``. Counts, never a rate."""
    fit, unfit = [], []
    for a in conn.execute("SELECT actor, verdict FROM assurance_events WHERE claim=? AND "
                          "kind='method_examination' ORDER BY seq", (method,)):
        (fit if a["verdict"] == "fit" else unfit).append(a["actor"])
    suspension = method_suspension(conn, method)
    m = conn.execute("SELECT state FROM nodes WHERE handle=?", (method,)).fetchone()
    if m is not None and m["state"] == "deprecated":
        status = "withdrawn"
    elif suspension:
        status = "suspended"
    elif unfit:
        status = "disputed"
    elif fit:
        status = "examined"
    else:
        status = "unexamined"
    return {"status": status, "fit_by": sorted(set(fit)), "unfit_by": sorted(set(unfit)),
            "suspension": suspension}


def method_suspension(conn: sqlite3.Connection, method: str) -> list[str]:
    """Why checks with this method have no effect at present (ADR-0009 rule 5, E6): an open or
    sustained objection against the method, a claim about the method that is refuted, contested
    or needs re-review, or the method was withdrawn. Empty: no reason known."""
    out: list[str] = []
    m = conn.execute("SELECT state FROM nodes WHERE handle=?", (method,)).fetchone()
    if m is not None and m["state"] == "deprecated":
        out.append(f"method {method} was withdrawn")
    for o in _objections(conn, method):
        if o["state"] in ("open", "sustained"):
            out.append(f"{o['state']} objection {o['handle']} against method {method}")
    for r in conn.execute(
        "SELECT l.src, n.epistemic_status FROM links l JOIN nodes n ON n.handle=l.src "
        "WHERE l.dst=? AND l.rel='CONCERNS_METHOD' AND l.state IN ('proposed', 'active') "
        "ORDER BY l.src",
        (method,),
    ):
        if r["epistemic_status"] in _SUSPENDING_CLAIM_STATES:
            out.append(f"claim {r['src']} about method {method} is {r['epistemic_status']}")
    return out


def check_states(conn: sqlite3.Connection, claim: str,
                 objections: list[dict[str, Any]] | None = None, *,
                 k1: bool = True) -> list[dict[str, Any]]:
    """Derived state of every primary check of ``claim`` (reproductions are evidence for the
    check they repeat, not checks of their own). Pure function of the materialised tables.

    * ``level``: claimed (described) < documented (input, output and, except for data checks,
      method artifact hashed) < reproduced (another identity ran the same method on the same
      input and got the same output hash). Reproduction shows reproducibility only, never
      mathematical correctness (ADR-0009 rule 2).
    * ``suspended``: open or sustained objections against the check or its method, or the
      method's suspension (rule 5). A suspended check has neither a refuting nor a verifying
      effect.
    * ``refutes``: a reproduced ``witness_against`` whose witness another identity, independent
      of the check's author and of the claim's authors, confirmed in both respects —
      preconditions met and the claim actually refuted (rule 1, rule 2).
    * ``verifies``: a reproduced ``holds`` of a formal kind with general scope and a
      formalisation confirmed faithful by an independent identity (E3, E5).
    * ``would_*``: the same without the suspension: a check that would have an effect but is
      suspended marks its claim for re-review; it never turns the verdict around (rule 6).
    """
    rows = conn.execute("SELECT * FROM checks WHERE claim=? ORDER BY seq", (claim,)).fetchall()
    if not rows:
        return []
    if objections is None:
        objections = _objections(conn, claim)
    against: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for o in objections:
        if o["against"] and o["state"] in ("open", "sustained"):
            against[o["against"]].append(o)
    events: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for a in conn.execute(
        "SELECT * FROM assurance_events WHERE claim=? AND kind IN "
        "('formalization_check', 'witness_check') ORDER BY seq", (claim,)
    ):
        events[a["subject"]].append(a)
    repro: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for r in rows:
        if r["reproduces"]:
            repro[r["reproduces"]].append(r)
    method_cache: dict[str, list[str]] = {}
    exam_cache: dict[str, str] = {}
    out = []
    for c in rows:
        if c["reproduces"]:
            continue
        documented = bool(c["input_sha"] and c["output_sha"]
                          and (c["method_sha"] or c["kind"] == "empirical_data"))
        for r in repro[c["handle"]]:
            if r["method"] not in method_cache:
                method_cache[r["method"]] = method_suspension(conn, r["method"])
        if c["method"] not in method_cache:
            method_cache[c["method"]] = method_suspension(conn, c["method"])
        matching_rows = [r for r in repro[c["handle"]]
                         if r["author"] != c["author"] and r["method_sha"] == c["method_sha"]
                         and r["input_sha"] == c["input_sha"]
                         and r["output_sha"] == c["output_sha"]]
        # A reproduction that is itself under an open or sustained objection, or whose method is
        # suspended, is no evidence of reproducibility while the objection stands (cross-review
        # of ff4e424). It still counts for ``would_*``: losing the last valid reproduction
        # suspends the check (claim -> needs_rereview), it never silently drops the effect.
        contested = {r["handle"]: [f"{o['state']} objection {o['handle']} against "
                                   f"reproduction {r['handle']}" for o in against[r["handle"]]]
                     + ([] if r["method"] == c["method"] else method_cache[r["method"]])
                     for r in matching_rows}
        if not k1:
            # F-21: the engine state ff4e424 (generation 5 before ADR-0009 K1) counted every
            # matching reproduction and had no contested_reproductions; read-only reconstruction
            contested = {h: [] for h in contested}
        matching = sorted(h for h, why in contested.items() if not why)
        contested_only = sorted(h for h, why in contested.items() if why)
        level = ("reproduced" if documented and matching
                 else "documented" if documented else "claimed")
        suspended = [f"{o['state']} objection {o['handle']} against {c['handle']}"
                     for o in against[c["handle"]]] + method_cache[c["method"]]
        if documented and contested_only and not matching:
            suspended += [why for h in contested_only for why in contested[h]]
        reproducible = documented and bool(matching or contested_only)
        evs = events[c["handle"]]
        faithful = sorted({a["actor"] for a in evs if a["kind"] == "formalization_check"
                           and a["verdict"] == "faithful"
                           and json.loads(a["data_json"]).get("formalization_sha")
                           == c["formalization_sha"]})
        witness = sorted({a["actor"] for a in evs if a["kind"] == "witness_check"
                          and a["verdict"] == "confirms"})
        would_refute = (c["result"] == "witness_against" and reproducible
                        and bool(witness))
        # ADR-0010 E2: from generation 6 an unexamined method cannot verify (refutation keeps
        # P1: the witness itself is examined independently)
        if c["method"] not in exam_cache:
            exam_cache[c["method"]] = method_examination(conn, c["method"])["status"]
        method_ok = c["gen"] < 6 or exam_cache[c["method"]] == "examined"
        would_verify = (c["result"] == "holds" and c["kind"] in vocab.FORMAL_CHECK_FLAG
                        and c["scope"] == "general" and reproducible
                        and bool(c["formalization_sha"]) and bool(faithful) and method_ok)
        out.append({
            "handle": c["handle"], "method": c["method"], "kind": c["kind"],
            "result": c["result"], "scope": c["scope"], "level": level,
            "reproduced_by": matching,
            **({"contested_reproductions": contested_only} if k1 else {}),
            "formalization_confirmed_by": faithful,
            "witness_confirmed_by": witness, "suspended": suspended,
            **({"method_status": exam_cache[c["method"]]} if c["gen"] >= 6 else {}),
            "would_refute": would_refute, "would_verify": would_verify,
            "refutes": would_refute and not suspended,
            "verifies": would_verify and not suspended,
        })
    return out


# ── the derivation ──────────────────────────────────────────────────────────────────────────

@dataclass
class Derived:
    status: str
    flags: int
    flag_evidence: dict[str, list[str]]
    levels: dict[str, str]
    reasons: list[str]
    checks: list[dict[str, Any]] = field(default_factory=list)
    # ADR-0011: under status logic 4 every ``validated`` names its route (review round or
    # deterministic) with the checks, examiners and model families it rests on; absent
    # otherwise, so every earlier status record stays byte-identical
    validation: dict[str, Any] | None = None
    # ADR-0013 (generation 12): the claim's own status, before doubt inherited along its
    # derivation branch, and that inherited doubt; absent before, so earlier records stay
    # byte-identical
    own_status: str | None = None
    branch: dict[str, Any] | None = None
    frozen: bool = False

    def as_json(self) -> str:
        out: dict[str, Any] = {"flags": self.flag_evidence, "levels": self.levels,
                               "reasons": self.reasons}
        if self.checks:
            # ADR-0009: only present when checks exist, so claims without checks (and every
            # journal written before generation 5) keep a byte-identical status record
            out["checks"] = self.checks
        if self.validation is not None:
            out["validation"] = self.validation
        if self.own_status is not None:
            out["own_status"] = self.own_status
        if self.branch:
            out["branch"] = self.branch
        return canonical_json(out)


def _active_links(conn: sqlite3.Connection, claim: str) -> list[sqlite3.Row]:
    return access.visible_links(conn, conn.execute(
        "SELECT l.*, n.type AS dst_type, n.data_json AS dst_data, n.state AS dst_state, "
        "n.epistemic_status AS dst_status FROM links l JOIN nodes n ON n.handle=l.dst "
        "WHERE l.src=? AND l.state='active'", (claim,)
    ).fetchall())


def _source_of(conn: sqlite3.Connection, handle: str) -> sqlite3.Row | None:
    n = conn.execute("SELECT * FROM nodes WHERE handle=?", (handle,)).fetchone()
    if n is None:
        return None
    if n["type"] == "evidence":
        return conn.execute(
            "SELECT * FROM nodes WHERE handle=?", (json.loads(n["data_json"])["source"],)
        ).fetchone()
    return n if n["type"] == "source" else None


class _Levels:
    def __init__(self) -> None:
        self.level: dict[str, str] = {}
        self.evidence: dict[str, list[str]] = defaultdict(list)

    def raise_to(self, feature: str, level: str, *evidence: str) -> None:
        if _RANK[level] > _RANK[self.level.get(feature, "none")]:
            self.level[feature] = level
            self.evidence[feature] = list(evidence)
        elif level == self.level.get(feature):
            self.evidence[feature] += list(evidence)


def _review_documented(r: sqlite3.Row) -> bool:
    body = json.loads(r["body_json"])
    comp = body.get("computation") or {}
    return (r["derivation_level"] == "documented" or bool(comp.get("work"))
            or bool(body.get("cross_examination")))


BRANCH_GEN = 12          # ADR-0013: doubt is inherited along the whole derivation branch
# an ancestor whose own status is one of these makes the branch below it doubtful
BRANCH_DOUBT = ("refuted", "superseded", "withdrawn", "needs_rereview", "contested")


def derive(conn: sqlite3.Connection, claim: str, *, force_logic: int | None = None,
           gen: int | None = None, variants: frozenset[str] = frozenset()) -> Derived:
    """The claim's derived state. From generation 12 (ADR-0013) the status the claim has on its
    own (``own_status``) is combined with the doubt it inherits along its derivation branch
    (:func:`branch_doubt`): any ancestor along active DERIVED_FROM whose own status is in
    :data:`BRANCH_DOUBT` makes the claim ``needs_rereview`` unless an independent derivation
    route carries it. Before generation 12 only direct premises counted, and ``contested`` did
    not (kept for older records)."""
    d = _derive(conn, claim, force_logic=force_logic, gen=gen, variants=variants)
    if gen is not None and gen < BRANCH_GEN:
        return d
    if d.frozen:
        return d
    own = d.status
    doubted, info, why = branch_doubt(conn, claim)
    d.own_status = own
    d.branch = info or None
    d.reasons = [*d.reasons, *why]
    if doubted and own not in ("superseded", "withdrawn", "refuted"):
        d.status = "needs_rereview"
        d.validation = None
    return d


def own_status(conn: sqlite3.Connection, handle: str) -> str | None:
    """The status a claim has on its own (generation 12); for a record written before, or a
    frozen claim without it, its stored status."""
    row = conn.execute("SELECT epistemic_status, status_json FROM nodes WHERE handle=?",
                       (handle,)).fetchone()
    if row is None:
        return None
    try:
        own = json.loads(row["status_json"] or "{}").get("own_status")
    except ValueError:
        own = None
    return own or row["epistemic_status"]


def _premises(conn: sqlite3.Connection, node: str) -> list[tuple[str, str]]:
    """(premise, derivation route) of the active, visible DERIVED_FROM links of ``node``. A
    route is the link field ``derivation``; links without it form the default route ''."""
    rows = access.visible_links(conn, conn.execute(
        "SELECT * FROM links WHERE src=? AND rel='DERIVED_FROM' AND state='active' "
        "ORDER BY handle", (node,)).fetchall())
    return sorted((r["dst"], str(json.loads(r["data_json"] or "{}").get("derivation") or ""))
                  for r in rows)


def branch_doubt(conn: sqlite3.Connection, claim: str
                 ) -> tuple[bool, dict[str, Any], list[str]]:
    """Doubt inherited along the derivation branch above ``claim`` (ADR-0013).

    A node of the branch is *doubtful* if its own status is in :data:`BRANCH_DOUBT`, or if one
    of its premises is doubtful and none of its routes *carries* it. A route carries a node if
    every premise of the route is validated on its own, no node above the route has a doubtful
    own status, and the route's graph contains neither that node nor the claim being judged
    (F-28: a circular route is never independent) — an independent valid derivation. The set of
    doubtful nodes is the least fixed point of this rule, computed over the branch above
    ``claim`` with ``claim`` itself left out: a cycle without a doubtful own status stays sound,
    and a claim's own doubt never returns to it through a cycle. The result depends only on the
    graph and the own statuses, not on the order of evaluation.

    Returns (doubted, info for ``status_json.branch``, reasons)."""
    premises: dict[str, list[tuple[str, str]]] = {}
    todo = [claim]
    while todo:
        n = todo.pop()
        if n in premises:
            continue
        premises[n] = _premises(conn, n)
        todo += [p for p, _ in premises[n] if p not in premises]
    if not premises[claim]:
        return False, {}, []
    own = {n: own_status(conn, n) for n in premises if n != claim}
    rooted = {n for n, st in own.items() if st in BRANCH_DOUBT}

    def above(starts: list[str]) -> set[str]:
        """The whole derivation graph of ``starts``, the claim included if it is reached
        (F-28: leaving it out made a circular route look independent)."""
        seen: set[str] = set()
        stack = list(starts)
        while stack:
            n = stack.pop()
            if n in seen:
                continue
            seen.add(n)
            stack += [p for p, _ in premises.get(n, [])]
        return seen

    def routes(n: str) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for p, r in premises[n]:
            out.setdefault(r, []).append(p)
        return out

    def carries(node: str, ps: list[str]) -> bool:
        """An independent valid route of ``node``: every premise validated on its own, no
        doubt above, and — F-28 — neither ``node`` nor the claim being judged in its graph (a
        route that rests on what it is to carry is circular, never independent)."""
        graph = above(ps)
        return (all(own.get(p) == "validated" for p in ps)
                and not (graph & rooted) and node not in graph and claim not in graph)

    doubtful = set(rooted)
    changed = True
    while changed:
        changed = False
        for n in sorted(set(premises) - {claim} - doubtful):
            rs = routes(n)
            if any(p in doubtful for ps in rs.values() for p in ps) and not any(
                    carries(n, ps) for ps in rs.values()):
                doubtful.add(n)
                changed = True

    rs = routes(claim)
    hit = {r: sorted(p for p in ps if p in doubtful) for r, ps in rs.items()}
    hit = {r: ps for r, ps in hit.items() if ps}
    if not hit:
        return False, {}, []
    carried = sorted(r for r, ps in rs.items() if r not in hit and carries(claim, ps))

    def name(r: str) -> str:
        return repr(r) if r else "(default)"

    roots: list[dict[str, Any]] = []
    for r in sorted(hit):
        for p in hit[r]:
            # shortest path from the premise through doubtful nodes to each own doubt
            paths = {p: [claim, p]}
            frontier = [p]
            while frontier:
                nxt = []
                for n in frontier:
                    if n in rooted:
                        continue
                    for q, _ in premises.get(n, []):
                        if q in doubtful and q not in paths and q != claim:
                            paths[q] = [*paths[n], q]
                            nxt.append(q)
                frontier = sorted(nxt)
            for root in sorted(set(paths) & rooted):
                roots.append({"route": r, "premise": p, "root": root, "root_status": own[root],
                              "path": paths[root]})
    info: dict[str, Any] = {"doubted_routes": sorted(hit), "roots": roots}
    why = [f"derivation branch: {x['root']} is {x['root_status']} "
           f"({' ← '.join(x['path'])}" + (f", route {name(x['route'])}" if len(rs) > 1 else "")
           + ")" for x in roots]
    if carried:
        info["carried_by"] = carried
        why.append("carried by independent derivation route(s) " + ", ".join(
            name(r) for r in carried) + ": every premise validated, no doubt above them; the "
            "doubted route(s) " + ", ".join(name(r) for r in sorted(hit)) + " stay marked")
    return not carried, info, why


def _derive(conn: sqlite3.Connection, claim: str, *, force_logic: int | None = None,
            gen: int | None = None, variants: frozenset[str] = frozenset()) -> Derived:
    """``force_logic`` is for read-only what-if evaluation only (ADR-0007 §5): it never runs
    inside the engine, so the stored status stays a function of the journal and its rule sets.

    ``gen`` is the generation of the record being applied (None: the current form); the status
    output is built as that generation built it (F-21). ``variants`` names engine states that
    wrote the same generation and cannot be told apart from the journal
    (:data:`HISTORICAL_VARIANTS`); only a read-only reconstruction passes them.
    """
    from .query import lit_status  # local import: query imports nothing from here

    node = conn.execute("SELECT * FROM nodes WHERE handle=?", (claim,)).fetchone()
    frozen = conn.execute(
        "SELECT handle, created_seq, frozen_json FROM rounds WHERE claim=? AND phase='blind' "
        "AND blind_closed_seq IS NULL AND frozen_json IS NOT NULL", (claim,)
    ).fetchone()
    if frozen is not None:
        # ADR-0003 §2: while a round is blind, the claim's derived state is the one computed when
        # the round opened. Nothing recorded later — by anyone — moves it before disclosure.
        f = json.loads(frozen["frozen_json"])
        return Derived(f["status"], f["flags"], f["flag_evidence"], f["levels"],
                       [*f["reasons"], f"information state frozen at seq "
                        f"{frozen['created_seq']} while {frozen['handle']} is blind"],
                       f.get("checks", []),
                       own_status=f.get("own_status") if (gen is None or gen >= BRANCH_GEN)
                       else None,
                       branch=f.get("branch") if (gen is None or gen >= BRANCH_GEN) else None,
                       frozen=True)
    ev: dict[str, list[str]] = defaultdict(list)
    reasons: list[str] = []
    lv = _Levels()

    rounds = conn.execute(
        "SELECT * FROM rounds WHERE claim=? ORDER BY created_seq", (claim,)
    ).fetchall()
    # sealed content does not exist for the derivation (ADR-0002 §2)
    reviews = access.visible_reviews(conn, "claim=?", (claim,))
    all_objections = _objections(conn, claim)
    # ADR-0009 rule 5: an objection against a check (against = U-n) suspends that check; it is
    # not an objection against the claim and does not enter the claim's precedence
    objections = [o for o in all_objections
                  if not (o["against"] or "").startswith(vocab.CHECK_PREFIX + "-")]
    cstates = check_states(conn, claim, all_objections,
                           k1=not (gen == 5 and "ff4e424" in variants))
    links = _active_links(conn, claim)
    by_handle = {r["handle"]: r for r in reviews}

    # ── flags without levels ────────────────────────────────────────────────────────────
    llm_families: set[str] = set()
    for r in reviews:
        if r["reviewer_kind"] == "llm":
            ev["LLM_REVIEWED"].append(r["handle"])
            llm_families.add(r["family"])
    if len(llm_families) >= 2:
        ev["MULTI_FAMILY_REVIEWED"] = [
            r["handle"] for r in reviews if r["reviewer_kind"] == "llm"
        ]

    # ── leveled features ────────────────────────────────────────────────────────────────
    held: dict[str, list[tuple[str, str]]] = defaultdict(list)  # review -> (examiner, finding)
    for rnd in rounds:
        if rnd["blind_closed_seq"] is not None:
            for examiner, examined, finding in examinations(conn, rnd["handle"]):
                held[examined].append((examiner, finding))

    for r in reviews:
        body = _body(r)
        if r["derivation_kind"] == "own":
            lv.raise_to("INDEPENDENT_DERIVATION", "claimed", r["handle"])
            if _documented_own(r):
                lv.raise_to("INDEPENDENT_DERIVATION", "documented", r["handle"])
                checks = [f for who, f in held.get(r["handle"], []) if who != r["reviewer"]]
                if "holds" in checks and "fails" not in checks:
                    lv.raise_to("INDEPENDENT_DERIVATION", "verified", r["handle"])
        comp = body.get("computation") or {}
        orig = by_handle.get(comp.get("reproduces") or "")
        if comp.get("matches") is True and orig is not None and orig["reviewer"] != r["reviewer"]:
            lv.raise_to("COMPUTATION_REPRODUCED", "claimed", r["handle"])
            if comp.get("work"):
                lv.raise_to("COMPUTATION_REPRODUCED", "documented", r["handle"])
                if ((_body(orig).get("computation") or {}).get("work")
                        and orig["family"] != r["family"]):
                    lv.raise_to("COMPUTATION_REPRODUCED", "reproduced", r["handle"])
        if r["reviewer_kind"] == "human":
            lv.raise_to("HUMAN_REVIEWED", "claimed", r["handle"])
            if _review_documented(r):
                lv.raise_to("HUMAN_REVIEWED", "documented", r["handle"])

    params_by_round = {r["handle"]: load_params(conn, r["ruleset"]) for r in rounds}
    logic = status_logic(params_by_round[rounds[-1]["handle"]]) if rounds else 1
    adopted = adopted_ruleset(conn)
    if adopted is not None:
        # ADR-0011 E5: a documented rule change governs every claim from its journal position on
        logic = max(logic, status_logic(adopted[1]))
    if force_logic is not None:
        logic = force_logic

    # ── checks (ADR-0009 E2-E5): effects are rule-derived; nothing here is set ──────────────
    for c in cstates:
        if c["verifies"]:
            ev["FORMALLY_VERIFIED"].append(c["handle"])
            ev[vocab.FORMAL_CHECK_FLAG[c["kind"]]].append(c["handle"])
    fv_line = 1 if ev.get("FORMALLY_VERIFIED") else 0   # one line, however many checks
    # ADR-0007: a review whose derivation was shown to fail does not carry a derivation line
    failed_derivations = {o["against"] for o in objections
                          if o["state"] == "sustained" and o["against"]
                          and vocab.OBJECTION_MEANING[o["kind"]] in ("derivation", "substantive")}
    round_lines: dict[str, Lines | None] = {}
    for rnd in rounds:
        p = params_by_round[rnd["handle"]]
        b = blind_level(conn, rnd, p)
        if b != "none":
            lv.raise_to("BLIND_REVIEW_COMPLETED", b, rnd["handle"])
        a = anti_delphi_level(conn, rnd)
        if a != "none":
            lv.raise_to("ANTI_DELPHI_COMPLETED", a, rnd["handle"])
        if rnd["phase"] == "closed":
            supporters = [r for r in final_reviews(conn, rnd["handle"])
                          if r["verdict"] == "support"
                          and not ((force_logic or status_logic(p)) >= 2 and _review_line_failed(
                              conn, rnd["handle"], r, failed_derivations))]
            lines = derivation_lines(conn, supporters) if supporters else None
            round_lines[rnd["handle"]] = lines
            extra = fv_line if status_logic(p) >= 3 else 0
            if (lines.independent if lines is not None else 0) + extra >= 2:
                lv.raise_to("INDEPENDENT_DERIVATION", "reproduced", rnd["handle"])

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
        data = json.loads(a["data_json"])
        if a["kind"] == "external_confirmation" and a["verdict"] == "confirm":
            ref = f"{a['subject']}@{a['seq']}"
            lv.raise_to("EXTERNAL_EXPERT_CONFIRMED",
                        "documented" if data.get("documented") else "claimed", ref)
        if a["kind"] == "extraction_check" and a["verdict"] == "faithful":
            ev["EXTRACTION_VERIFIED"].append(a["subject"])

    open_obj = [o for o in objections if o["state"] == "open"]
    if open_obj:
        ev["OPEN_OBJECTION"] = [o["handle"] for o in open_obj]

    closed = [r for r in rounds if r["phase"] == "closed"]
    last = closed[-1] if closed else None
    finals: list[sqlite3.Row] = []
    lines = None
    if last is not None:
        finals = final_reviews(conn, last["handle"])
        lines = round_lines.get(last["handle"])
        if lines is not None and (lines.shared_source or lines.merged_by_dependency):
            ev["SHARED_DEPENDENCY"] = sorted(lines.shared_source) or [
                h for g in lines.groups if len(g) > 1 for h in g
            ]

    if logic >= 2:
        conflict = _verdict_objection_conflict(conn, finals, objections)
        if conflict:
            ev["VERDICT_OBJECTION_CONFLICT"] = conflict
    refuting = [c["handle"] for c in cstates if c["refutes"]]
    if refuting and finals and any(r["verdict"] != "refute" for r in finals):
        # a verified counterexample against final verdicts that say otherwise: reported, and the
        # counterexample prevails (ADR-0009 rule 1); the dissent stays stored
        ev["VERDICT_OBJECTION_CONFLICT"] = sorted(
            set(ev.get("VERDICT_OBJECTION_CONFLICT", [])) | set(refuting))

    for feature, min_level in vocab.FLAG_MIN_LEVEL.items():
        if _RANK[lv.level.get(feature, "none")] >= _RANK[min_level]:
            ev[feature] = lv.evidence[feature]
    flags = 0
    for name in vocab.FLAGS:
        if ev.get(name):
            flags |= vocab.FLAG_BIT[name]
    flag_evidence = {k: sorted(set(v)) for k, v in sorted(ev.items()) if v}
    levels = {k: lv.level.get(k, "none") for k in sorted(vocab.FLAG_MIN_LEVEL)}

    voided = [c for c in cstates if (c["would_refute"] or c["would_verify"]) and c["suspended"]]

    def done(status: str, validation: dict[str, Any] | None = None) -> Derived:
        if voided and status not in ("superseded", "withdrawn", "refuted", "needs_rereview"):
            # ADR-0009 rule 6: a check that would decide or verify is suspended (objection,
            # faulty method): the claim is marked for re-review, its verdict is not reversed
            reasons.append("check(s) suspended, re-review needed: " + "; ".join(
                f"{c['handle']} ({', '.join(c['suspended'])})" for c in voided))
            status = "needs_rereview"
            validation = None
        return Derived(status, flags, flag_evidence, levels, reasons, cstates,
                       validation if status == "validated" else None)

    # ── status, in order of precedence (ADR-0001 §5.2) ─────────────────────────────────────
    if node["state"] == "superseded":
        return done("superseded")
    if node["state"] == "deprecated":
        return done("withdrawn")
    if refuting:
        # ADR-0009 rule 1: a reproduced counterexample whose witness was independently confirmed
        # refutes, without a human and whatever the verdicts; only an objection against the check
        # or its method suspends it
        reasons.append("verified counterexample: " + ", ".join(
            f"{c['handle']} (reproduced by {', '.join(c['reproduced_by'])}; witness confirmed by "
            f"{', '.join(c['witness_confirmed_by'])})" for c in cstates if c["refutes"]))
        return done("refuted")

    if logic >= 2:
        return _status_v2(conn, node, claim, rounds, objections, open_obj, links, last, finals,
                          lines, ev, params_by_round, failed_derivations, reasons, done,
                          logic=logic, adopted=adopted, cstates=cstates, gen=gen,
                          variants=variants)

    sustained_crit = [o for o in objections
                      if o["state"] == "sustained" and o["severity"] == "critical"]
    if sustained_crit:
        reasons.append("sustained critical objection: "
                       + ", ".join(o["handle"] for o in sustained_crit))
        return done("refuted")

    lost = _lost_foundation(conn, claim, links, last, gen)
    if lost:
        reasons += lost
        return done("needs_rereview")

    blocking = [o for o in open_obj if _SEVERITY_RANK[o["severity"]] >= 2]
    conflicts = [lk["handle"] for lk in links if lk["rel"] in vocab.CONFLICT_RELATIONS]
    conflicts += [
        r["handle"] for r in access.visible_links(conn, conn.execute(
            "SELECT * FROM links WHERE dst=? AND rel='CONTRADICTS' AND state='active'",
            (claim,),
        ).fetchall())
    ]
    if blocking or conflicts:
        if blocking:
            reasons.append("open objection(s): " + ", ".join(o["handle"] for o in blocking))
        if conflicts:
            reasons.append("active contradiction link(s): " + ", ".join(sorted(conflicts)))
        return done("contested")

    running = [r for r in rounds if r["phase"] in ("blind", "anti_delphi")]
    if running:
        reasons.append(f"review round {running[-1]['handle']} in phase {running[-1]['phase']}")
        return done("in_review")

    lit = lit_status(conn, claim)
    if last is not None:
        p = params_by_round[last["handle"]]
        verdicts = [r["verdict"] for r in finals]
        if "refute" in verdicts:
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


# ── status logic 2 (ADR-0007) ───────────────────────────────────────────────────────────────

def _meaning(o: dict[str, Any]) -> str:
    return vocab.OBJECTION_MEANING[o["kind"]]


def _review_line_failed(conn: sqlite3.Connection, rnd: str, r: sqlite3.Row,
                        failed: set[str]) -> bool:
    """True if this reviewer's derivation in the round (initial or any revision) was shown to
    fail by a sustained objection targeting it."""
    mine = {x[0] for x in conn.execute(
        "SELECT handle FROM reviews WHERE round=? AND reviewer=?", (rnd, r["reviewer"]))}
    return bool(mine & failed)


def _final_verdict_of(finals: list[sqlite3.Row], identity: str) -> str | None:
    return next((r["verdict"] for r in finals if r["reviewer"] == identity), None)


def _verdict_objection_conflict(conn: sqlite3.Connection, finals: list[sqlite3.Row],
                                objections: list[dict[str, Any]]) -> list[str]:
    """Final verdicts and objection states that contradict each other (reported, not resolved):
    a confirmed counterexample while not every final verdict is refute; an objection kept alive
    by someone whose own final verdict says the opposite; unanimous refute without any confirmed
    counterexample."""
    if not finals:
        return []
    out: list[str] = []
    verdicts = [r["verdict"] for r in finals]
    live = [o for o in objections if o["state"] in ("open", "sustained")]
    for o in live:
        own = _final_verdict_of(finals, o["raised_by"])
        if _meaning(o) == "refuting":
            confirmed_but_not_refuted = (o["state"] == "sustained"
                                         and any(v != "refute" for v in verdicts))
            raiser_disagrees = own is not None and own != "refute"
            if confirmed_but_not_refuted or raiser_disagrees:
                out.append(o["handle"])
        elif _meaning(o) == "information" and own == "support":
            out.append(o["handle"])
    refuting_sustained = [o for o in live if o["state"] == "sustained" and (
        _meaning(o) == "refuting"
        or (not o["against"] and _meaning(o) in ("derivation", "substantive")))]
    if all(v == "refute" for v in verdicts) and not refuting_sustained:
        out += [r["handle"] for r in finals]
    return sorted(set(out))


def _status_v2(conn, node, claim, rounds, objections, open_obj, links, last, finals, lines, ev,
               params_by_round, failed_derivations, reasons, done, *, logic=2, adopted=None,
               cstates=(), gen=None, variants=frozenset()) -> Derived:
    """Precedence of ADR-0007. The meaning of an objection comes from its kind; severity only
    decides whether an open objection blocks. A technical non-answer is no position."""
    from .query import lit_status

    if node["state"] == "superseded":
        return done("superseded")
    if node["state"] == "deprecated":
        return done("withdrawn")
    if ev.get("VERDICT_OBJECTION_CONFLICT"):
        reasons.append("final verdicts and objections disagree: "
                       + ", ".join(ev["VERDICT_OBJECTION_CONFLICT"]))

    counterproof = [o for o in objections
                    if o["state"] == "sustained" and _meaning(o) == "refuting"]
    if counterproof:
        # a confirmed counterexample is not undone by unanimous verdicts
        reasons.append("confirmed counterexample: " + ", ".join(o["handle"] for o in counterproof))
        return done("refuted")
    verdicts = [r["verdict"] for r in finals]
    if verdicts and all(v == "refute" for v in verdicts):
        # every reviewer concludes "fails as stated" and a reason aimed at the claim itself (not
        # at one review, not an information gap) is confirmed: that reason is the counterproof
        # (e.g. the gap in a proof, when the claim asserts the proof is valid)
        confirmed = [o for o in objections if o["state"] == "sustained" and not o["against"]
                     and _meaning(o) in ("derivation", "substantive")]
        if confirmed:
            reasons.append("every final verdict is refute and a reason against the claim itself "
                           "is confirmed: " + ", ".join(o["handle"] for o in confirmed))
            return done("refuted")

    lost = _lost_foundation(conn, claim, links, last, gen)
    if lost:
        reasons += lost
        return done("needs_rereview")

    agree_insufficient = bool(verdicts) and all(v == "insufficient_evidence" for v in verdicts)
    blocking = []
    for o in open_obj:
        if _SEVERITY_RANK[o["severity"]] < 2:
            continue
        m = _meaning(o)
        if m in ("refuting", "substantive") or (m == "information" and not agree_insufficient):
            blocking.append(o)
    blocking += [o for o in objections if o["state"] == "sustained"
                 and _meaning(o) == "substantive" and _SEVERITY_RANK[o["severity"]] >= 2]
    conflicts = [lk["handle"] for lk in links if lk["rel"] in vocab.CONFLICT_RELATIONS]
    conflicts += [
        r["handle"] for r in access.visible_links(conn, conn.execute(
            "SELECT * FROM links WHERE dst=? AND rel='CONTRADICTS' AND state='active'",
            (claim,),
        ).fetchall())
    ]
    if blocking or conflicts:
        if blocking:
            reasons.append("unresolved objection(s): "
                           + ", ".join(sorted({o["handle"] for o in blocking})))
        if conflicts:
            reasons.append("active contradiction link(s): " + ", ".join(sorted(conflicts)))
        return done("contested")

    running = [r for r in rounds if r["phase"] in ("blind", "anti_delphi")]
    if running:
        reasons.append(f"review round {running[-1]['handle']} in phase {running[-1]['phase']}")
        return done("in_review")

    failed_paths = [o["handle"] for o in objections
                    if o["state"] == "sustained" and _meaning(o) == "derivation"]
    if failed_paths:
        reasons.append("failed derivation path(s), claim judged separately: "
                       + ", ".join(failed_paths))

    lit = lit_status(conn, claim)
    det_gaps: list[str] = []
    if logic >= 4:
        # ADR-0011 E4: the deterministic route validates without a jury; a later round with a
        # reasoned refute (no confirmed counterexample) still makes the claim contested
        route, det_gaps = deterministic_route(
            conn, node, claim, cstates, objections, links,
            wording_3731d33=(gen == 10 and "3731d33" in variants), gen=gen)
        if route is not None and not (finals and "refute" in [r["verdict"] for r in finals]):
            route["ruleset"] = adopted[0] if adopted is not None else None
            reasons.append("validated on the deterministic route (ADR-0011, "
                           f"{route['mode']}): " + ", ".join(route["checks"]))
            return done("validated", route)
    if last is not None:
        failures = conn.execute("SELECT reviewer FROM review_failures WHERE round=?",
                                (last["handle"],)).fetchall()
        if failures:
            reasons.append("technical failure, no review: "
                           + ", ".join(f[0] for f in failures)
                           + f"; remaining final verdicts: {', '.join(verdicts) or 'none'}")
            return done("incomplete_review")
        p = params_by_round[last["handle"]]
        if "refute" in verdicts:
            reasons.append("final verdicts include refute without a confirmed counterexample")
            return done("contested")
        if agree_insufficient:
            reasons.append("every final verdict: information insufficient")
            return done("open_insufficient_evidence")
        gate = [o for o in open_obj
                if _meaning(o) != "derivation" or o["against"] in {r["handle"] for r in finals}]
        missing = _validation_gaps(conn, node, last, finals, lines, ev, lit, p, gate)
        for o in objections:
            if o["state"] == "sustained" and _meaning(o) == "procedural":
                missing.append(f"sustained procedural objection {o['handle']}")
        if not missing:
            reasons.append(f"all conditions of {last['ruleset']} met in {last['handle']}")
            return done("validated", None if logic < 4 else {
                "route": "review_round", "round": last["handle"], "ruleset": last["ruleset"],
                "families": sorted(lines.families) if lines is not None else [],
                "reviewers": sorted(r["reviewer"] for r in finals)})
        reasons += [f"not validated: {m}" for m in missing]
        reasons += [f"not validated (deterministic route): {g}" for g in det_gaps]
        n_insuff = verdicts.count("insufficient_evidence")
        if n_insuff * 2 >= len(verdicts) or _sustained_evidence_gap(objections, any_severity=True):
            return done("open_insufficient_evidence")
        support_fams = {r["family"] for r in finals if r["verdict"] == "support"
                        and not _review_line_failed(conn, last["handle"], r,
                                                    failed_derivations)}
        if len(support_fams) >= 2:
            return done("cross_model_checked")
        if support_fams:
            return done("provisionally_supported")
        return done("open_insufficient_evidence")

    reasons += [f"not validated (deterministic route): {g}" for g in det_gaps]
    if _sustained_evidence_gap(objections, any_severity=True):
        reasons.append("sustained evidence-gap objection")
        return done("open_insufficient_evidence")
    if lit == "supported" or any(r["verdict"] == "support" for r in
                                 access.visible_reviews(conn, "claim=?", (claim,))):
        return done("provisionally_supported")
    return done("unchecked")


def _sustained_evidence_gap(objections: list[dict[str, Any]], any_severity: bool = False) -> bool:
    if any_severity:
        return any(o["state"] == "sustained" and o["kind"] == "evidence_gap"
                   for o in objections)
    return any(o["state"] == "sustained" and o["kind"] == "evidence_gap"
               and o["severity"] != "minor" for o in objections)


def _lost_foundation(conn: sqlite3.Connection, claim: str, links: list[sqlite3.Row],
                     last: sqlite3.Row | None, gen: int | None = None) -> list[str]:
    out: list[str] = []
    for r in conn.execute(
        "SELECT l.dst, n.state FROM links l JOIN nodes n ON n.handle=l.dst "
        "WHERE l.src=? AND l.rel='DEPENDS_ON' AND l.state='active'", (claim,)
    ):
        if r["state"] in ("deprecated", "superseded"):
            out.append(f"assumption {r['dst']} was {r['state']}")
    for lk in links:
        if gen is not None and gen < BRANCH_GEN and lk["rel"] == "DERIVED_FROM" and (
                lk["dst_status"] in ("refuted", "superseded", "withdrawn", "needs_rereview")):
            # before generation 12: direct premises only; from 12 the whole branch is
            # judged by ``branch_doubt`` (ADR-0013)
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
                "SELECT kind, seq FROM source_amendments WHERE source=? AND seq>? "
                "AND applied_seq IS NOT NULL ORDER BY seq",
                (s, last["closed_seq"]),
            ):
                out.append(f"source {s} received a {a['kind']} after {last['handle']} closed")
    out += _withdrawn_basis(conn, claim, links, last)
    return out


def _withdrawn_basis(conn: sqlite3.Connection, claim: str, links: list[sqlite3.Row],
                     last: sqlite3.Row | None) -> list[str]:
    """F-15b (generation 9). A withdrawn source or evidence no longer counts; the remaining
    valid evidence is evaluated as it stands. If the withdrawn item carried the claim's status
    — it was in the basis of the last review round and withdrawn after the round closed, or,
    without a round, the literature support rested on it — the claim needs re-review. The loss
    of evidence never refutes and never reverses a verdict by itself (cf. ADR-0009 rule 6)."""
    from .query import lit_status, withdrawal

    out: list[str] = []
    items: set[str] = {lk["dst"] for lk in links if lk["rel"] in vocab.EVIDENTIAL_RELATIONS}
    if last is not None:
        for r in conn.execute("SELECT handle FROM reviews WHERE round=?", (last["handle"],)):
            items |= set(_basis(conn, r["handle"]))
        for h in sorted(items):
            w = withdrawal(conn, h)
            if w is not None and last["closed_seq"] is not None and w["seq"] > last["closed_seq"]:
                out.append(f"evidence {h} withdrawn ({w['handle']}) after {last['handle']} "
                           "closed: the basis of the review changed")
        return out
    if (lit_status(conn, claim, count_withdrawn=True) == "supported"
            and lit_status(conn, claim) != "supported"):
        gone = sorted(h for h in items if withdrawal(conn, h) is not None)
        out.append("literature support rested on withdrawn evidence: " + ", ".join(gone))
    return out


def _validation_gaps(conn, node, rnd, finals, lines, ev, lit, p, open_obj) -> list[str]:
    gaps: list[str] = []
    has_assumption = conn.execute(
        "SELECT COUNT(*) FROM links l JOIN nodes n ON n.handle=l.dst WHERE l.src=? "
        "AND l.rel='DEPENDS_ON' AND l.state='active' AND n.state='active'", (node["handle"],)
    ).fetchone()[0]
    if not has_assumption:
        gaps.append("no active assumption (Alexandria X.4)")
    if _RANK[blind_level(conn, rnd, p)] < _RANK["documented"]:
        gaps.append("blind phase not documented as complete: every planned initial review, "
                    f"regular disclosure, >= {p['min_blind_reviews']} declared and "
                    "uncontaminated reviews")
    if _RANK[anti_delphi_level(conn, rnd)] < _RANK["documented"]:
        gaps.append("anti-Delphi cross-examination not documented by every initial reviewer")
    verdicts = [r["verdict"] for r in finals]
    if not verdicts or any(v != "support" for v in verdicts):
        gaps.append("not every final verdict is support (majority does not validate)")
    if lines is None or len(lines.families) < p["min_families"]:
        gaps.append(f"fewer than {p['min_families']} model families support it")
    # ADR-0009 E5 (status logic 3): FORMALLY_VERIFIED counts as exactly one derivation line;
    # repeating the same derivation adds no independence
    extra = 1 if status_logic(p) >= 3 and ev.get("FORMALLY_VERIFIED") else 0
    n_lines = (lines.independent if lines is not None else 0) + extra
    if n_lines < p["min_independent_lines"]:
        gaps.append(f"fewer than {p['min_independent_lines']} independent derivation lines with "
                    "a documented own derivation (a claimed derivation does not count)")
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
    elif "independent_derivation" in p["non_empirical_needs"]:
        n = n_lines
        reached = "reproduced" if n >= 2 else ("documented" if n == 1 else "claimed")
        if _RANK[reached] < _RANK[p["min_derivation_level"]]:
            gaps.append(f"independent derivation in {rnd['handle']} only {reached}, "
                        f"{p['min_derivation_level']} required")
    if p["require_verified_human_auth"]:
        row = conn.execute(
            "SELECT 1 FROM rounds WHERE handle=? AND auth='verified'", (rnd["handle"],)
        ).fetchone()
        if row is None:
            gaps.append("round was not opened with verified human authentication")
    return gaps


def flag_names(mask: int) -> list[str]:
    return [n for n in vocab.FLAGS if mask & vocab.FLAG_BIT[n]]


# ── ADR-0011: the deterministic validation route (status logic 4) ───────────────────────────

def _artifact_shas(conn: sqlite3.Connection, method: str) -> set[str]:
    out = set()
    for h in method_lineage(conn, method):
        row = conn.execute("SELECT data_json FROM nodes WHERE handle=?", (h,)).fetchone()
        art = json.loads(row[0] or "{}").get("artifact") if row else None
        if isinstance(art, dict) and art.get("sha256"):
            out.add(art["sha256"])
    return out


def shared_derivation(conn: sqlite3.Connection, method_a: str, method_b: str) -> str | None:
    """F-19: why two methods are one derivation path, or None. The same lineage (SUPERSEDES), or
    the same executed artifact anywhere in either lineage: running the same script under another
    method handle shows reproducibility, never a second independent derivation."""
    la, lb = set(method_lineage(conn, method_a)), set(method_lineage(conn, method_b))
    if la & lb:
        return f"{method_a} and {method_b} belong to one method lineage"
    same = _artifact_shas(conn, method_a) & _artifact_shas(conn, method_b)
    if same:
        return (f"{method_a} and {method_b} run the same artifact (sha256 "
                f"{sorted(same)[0][:12]}…)")
    return None


# F-21: engine states that wrote records of one generation and cannot be told apart from the
# journal, with that generation. The default reconstruction of generation 5 is acc69a6 (ADR-0009
# K1), of generation 10 146b0e4; naming a variant rebuilds the other state, read-only.
HISTORICAL_VARIANTS = {"ff4e424": 5, "3731d33": 10}


def check_independence(conn: sqlite3.Connection, claim: str, chk: sqlite3.Row) -> list[str]:
    """Why a recorded check is *not* an independent derivation path (empty: independent).
    Derived from the journal (ADR-0011 E2): the author's principal asserted the claim, or had
    worked on it before the check (earlier checks, methods linked to it other than the check's
    own lineage, examinations, reviews, objections, support); a declared ``prior_exposure`` can
    only add a reason, never remove one."""
    from . import conflicts

    me = conflicts.principal(conn, chk["author"])
    out: list[str] = []
    if me in conflicts.claim_author_principals(conn, claim):
        out.append(f"{chk['author']} (principal {me}) asserted {claim}")
    own_lineage = set(method_lineage(conn, chk["method"]))
    prior = conflicts.prior_involvement(conn, claim, chk["seq"])
    for k, v in conflicts.check_involvement(conn, claim, chk["seq"]).items():
        prior[k] = sorted(set(prior.get(k, [])) | set(v))
    for who, why in sorted(prior.items()):
        if conflicts.principal(conn, who) != me:
            continue
        why = [w for w in why if not (w.startswith("authored method ")
                                       and w.split()[-1] in own_lineage)]
        if why:
            out.append(f"{who} (principal {me}) before {chk['handle']}: " + "; ".join(why))
    exposure = json.loads(chk["data_json"] or "{}").get("prior_exposure")
    if exposure:
        out.append(f"{chk['handle']} declares prior exposure to " + ", ".join(exposure))
    return out


def _family_of(conn: sqlite3.Connection, identity: str) -> str:
    row = conn.execute("SELECT kind, model_family, label FROM identities WHERE handle=?",
                       (identity,)).fetchone()
    if row is None:
        return "unknown"
    if row["kind"] == "human":
        return "human"
    if row["kind"] == "llm":
        return row["model_family"]
    return f"tool:{row['label'].lower()}"


def _verified_chain(conn: sqlite3.Connection, claim: str, st: dict[str, Any],
                    row: sqlite3.Row) -> tuple[dict[str, Any] | None, list[str]]:
    """Re-checks the verifying chain of one check at principal level (ADR-0011 E1): the
    reproduction by another principal, the method examined by another principal than its
    author, the formalisation confirmed by a principal independent of the check's and the
    claim's authors. Returns the documented chain (with model families) or the gaps."""
    from . import conflicts

    author_p = conflicts.principal(conn, row["author"])
    claim_ps = conflicts.claim_author_principals(conn, claim)
    gaps: list[str] = []
    repro = [h for h in st["reproduced_by"] if conflicts.principal(conn, conn.execute(
        "SELECT author FROM checks WHERE handle=?", (h,)).fetchone()[0]) != author_p]
    if not repro:
        gaps.append(f"{row['handle']}: no reproduction by another principal")
    faithful = [a for a in st["formalization_confirmed_by"]
                if conflicts.principal(conn, a) not in claim_ps | {author_p}]
    if not faithful:
        gaps.append(f"{row['handle']}: formalisation not confirmed faithful by a principal "
                    "independent of the check's and the claim's authors")
    m_author_p = conflicts.principal(conn, conflicts.node_author(conn, row["method"]))
    fit = [a for a in method_examination(conn, row["method"])["fit_by"]
           if conflicts.principal(conn, a) != m_author_p]
    if not fit:
        gaps.append(f"{row['handle']}: method {row['method']} not examined fit by a principal "
                    "other than its author")
    if gaps:
        return None, gaps
    authors_of = {h: conn.execute("SELECT author FROM checks WHERE handle=?", (h,)).fetchone()[0]
                  for h in repro}
    return {
        "check": row["handle"], "kind": row["kind"], "method": row["method"],
        "author": row["author"], "family": _family_of(conn, row["author"]),
        "reproduced_by": [{"check": h, "author": a, "family": _family_of(conn, a)}
                          for h, a in sorted(authors_of.items())],
        "formalization_confirmed_by": [{"identity": a, "family": _family_of(conn, a)}
                                       for a in faithful],
        "method_examined_by": [{"identity": a, "family": _family_of(conn, a)} for a in fit],
    }, []


def deterministic_route(conn: sqlite3.Connection, node: sqlite3.Row, claim: str,
                        cstates: list[dict[str, Any]], objections: list[dict[str, Any]],
                        links: list[sqlite3.Row], *, wording_3731d33: bool = False,
                        gen: int | None = None) -> tuple[dict[str, Any] | None, list[str]]:
    """ADR-0011 E4. ``validated`` without a review round if the chain source → faithful
    extraction → faithful formalisation → method examined for the general statement →
    reproduced run holds, and

    * as the rule: two verifying checks from different method lineages and different
      principals, each an independent derivation path (:func:`check_independence`); or
    * as the exception: one verifying machine-checked formal proof (``formal_proof``).

    Numerical checks, bounded scopes, juries and reviews never count. Model families are
    documented in the route, never grounds for exclusion. Returns (route, []) or (None, gaps).
    """
    from . import conflicts

    gaps: list[str] = []
    if node["state"] != "active":
        gaps.append(f"{claim} is not accepted ({node['state']})")
    if node["category"] == "EMPIRICAL":
        return None, ["an EMPIRICAL claim has no deterministic route"]
    if not conn.execute(
        "SELECT 1 FROM links l JOIN nodes n ON n.handle=l.dst WHERE l.src=? AND "
        "l.rel='DEPENDS_ON' AND l.state='active' AND n.state='active'", (claim,)
    ).fetchone():
        gaps.append("no active assumption (Alexandria X.4)")
    claim_ps = conflicts.claim_author_principals(conn, claim)
    # every located passage the claim was extracted from, proposed or active: an extraction
    # requirement must not vanish because the link was never accepted
    for lk in access.visible_links(conn, conn.execute(
            "SELECT * FROM links WHERE src=? AND rel='HAS_EVIDENCE' AND state IN "
            "('active', 'proposed') ORDER BY created_seq", (claim,)).fetchall()):
        extractor = json.loads(lk["data_json"] or "{}").get("extracted_by")
        ok = [a for a in conn.execute(
            "SELECT actor FROM assurance_events WHERE kind='extraction_check' AND subject=? "
            "AND verdict='faithful'", (lk["handle"],))
            if conflicts.principal(conn, a[0]) not in claim_ps
            and not conflicts.same_principal(conn, a[0], extractor)]
        if not ok:
            gaps.append(f"extraction via {lk['handle']} not confirmed faithful by a principal "
                        "independent of the claim's authors and the extractor")
    blocking = [o["handle"] for o in objections if o["state"] == "sustained"
                or (o["state"] == "open" and _SEVERITY_RANK[o["severity"]] >= 2)]
    if blocking:
        gaps.append("unresolved objection(s): " + ", ".join(sorted(blocking)))
    if [c for c in cstates if c["result"] == "witness_against" and not c["suspended"]]:
        gaps.append("a check reports a counterexample")
    rows = {r["handle"]: r for r in conn.execute("SELECT * FROM checks WHERE claim=?", (claim,))}
    chains: dict[str, dict[str, Any]] = {}
    verifying = [c for c in cstates if c["verifies"]]
    if not verifying:
        gaps.append("no verifying check (formal kind, general scope, reproduced, formalisation "
                    "confirmed faithful, method examined)")
    for c in verifying:
        chain, why = _verified_chain(conn, claim, c, rows[c["handle"]])
        if chain is None:
            gaps += why
        else:
            chains[c["handle"]] = chain
    mode, used = None, []
    proofs = [h for h in chains if rows[h]["kind"] == "formal_proof"]
    if proofs:
        mode, used = "formal_proof", [proofs[0]]
    else:
        indep = {h: check_independence(conn, claim, rows[h]) for h in chains}
        free = [h for h in sorted(chains, key=lambda x: rows[x]["seq"]) if not indep[h]]
        shared: list[str] = []      # F-19: pairs that are one derivation by a shared artifact
        shared_3731d33: list[str] = []  # the list as 3731d33 worded it (F-21 reconstruction)
        for i, a in enumerate(free):
            for b in free[i + 1:]:
                why = shared_derivation(conn, rows[a]["method"], rows[b]["method"])
                if why and "artifact" in why:
                    shared.append(f"{a}/{b}: {why}")
                one = not why and conflicts.same_principal(conn, rows[a]["author"],
                                                          rows[b]["author"])
                if why or one:
                    shared_3731d33.append(f"{a}/{b}: {why or 'one principal'}")
                    continue
                mode, used = "two_derivations", [a, b]
                break
            if mode:
                break
        if mode is None and chains and (wording_3731d33 or (gen == 10 and shared)):
            # F-21: a generation-10 record with a shared artifact can only have been written by
            # 3731d33 (146b0e4 validated it, which F-19 does not reproduce), so its wording is
            # rebuilt exactly; other generation-10 records get the 146b0e4 wording unless a
            # read-only reconstruction names 3731d33
            gaps.append("no two independent derivation paths (different method lineages and "
                        "artifacts, different principals, neither involved before) and no "
                        "machine-checked formal proof"
                        + ("; not independent: " + "; ".join(
                            f"{h}: {', '.join(w)}" for h, w in indep.items() if w)
                           if any(indep.values()) else "")
                        + ("; one derivation: " + "; ".join(shared_3731d33)
                           if shared_3731d33 else "")
                        + ("" if any(indep.values()) or shared_3731d33
                           else "; only one independent verifying derivation path"))
        elif mode is None and chains:
            # the wording before F-19 is kept byte for byte (journals of generation 10 rebuild
            # to the same cache); a shared artifact only adds its own clause
            gaps.append(("no two independent derivation paths (different method lineages, "
                         "different principals, neither involved before) and no machine-checked "
                         "formal proof; not independent: " + "; ".join(
                             f"{h}: {', '.join(w)}" for h, w in indep.items() if w)
                         if any(indep.values()) else
                         "only one independent verifying derivation path")
                        + ("; one derivation (same artifact, F-19): " + "; ".join(shared)
                           if shared else ""))
    if gaps or mode is None:
        return None, gaps
    fams = sorted({chains[h]["family"] for h in used})
    return {"route": "deterministic", "mode": mode, "checks": used,
            "chain": [chains[h] for h in used], "families": fams,
            "same_family": len(used) == 2 and len(fams) == 1}, []
