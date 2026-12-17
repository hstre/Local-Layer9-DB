"""Check planning (ADR-0009 E7): the strongest suitable and economically justifiable check.

Rule-based and read-only. No model is called and nothing is written: the plan is a proposal for
the people who start checks and approve paid runs. A jury (anti-Delphi round with models) is
planned as the primary check only when no deterministic check is suitable and available; else it
appears only as a complement (examining a formalisation, a witness, a proof). Every stronger
check that is passed over is listed with its reason, so that skipping it can be audited.

``features`` are the claim's form markers as declared by the caller (they are not guessed from
the text):

* ``formal``: a formal statement of the claim exists or can be written (mathematical claim);
* ``finite_domain``: the claim ranges over a finite domain that can be enumerated completely;
* ``computational``: the claim is about the result of a computation or simulation;
* ``dataset``: a data set exists against which the claim can be checked;
* ``tools``: optional set of available tools; a method whose ``tool`` is not in it is skipped.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from .. import query, vocab

DETERMINISTIC = ("formal_proof", "symbolic", "enumeration", "numerical", "empirical_data",
                 "source_check")
JURY_KINDS = ("expert_review", "anti_delphi")

# Order of preference per category (ADR-0009 §3). Strength depends on the category and on the
# scope a result reaches; there is no total order across categories.
ORDER = {
    "formal": ("formal_proof", "symbolic", "enumeration", "numerical"),
    "computational": ("numerical",),
    "EMPIRICAL": ("empirical_data", "source_check"),
    "NORMATIVE": (),
    "SPECULATIVE": (),
}


def _applicable(kind: str, category: str, f: dict[str, Any], has_evidence: bool
                ) -> str | None:
    """None if the kind suits the claim, else the reason why not."""
    if kind in ("formal_proof", "symbolic") and not f.get("formal"):
        return "not_applicable: no formal statement"
    if kind == "enumeration" and not (f.get("formal") and f.get("finite_domain")):
        return "not_applicable: no finite domain"
    if kind == "numerical" and not (f.get("formal") or f.get("computational")):
        return "not_applicable: nothing to compute"
    if kind == "empirical_data" and not f.get("dataset"):
        return "not_applicable: no data set"
    if kind == "source_check" and not has_evidence:
        return "not_applicable: no source or evidence linked"
    if category in ("NORMATIVE", "SPECULATIVE") and kind in DETERMINISTIC:
        return f"not_applicable: a {category} claim has no deterministic check of itself"
    return None


def check_plan(conn: sqlite3.Connection, claim: str, *, features: dict[str, Any] | None = None,
               jury_cost_usd: float | None = None, max_cost_usd: float | None = None
               ) -> dict[str, Any]:
    node = query.get(conn, claim)
    if node is None or node["type"] != "claim":
        raise KeyError(f"{claim} is not a claim")
    f = dict(features or {})
    category = node.get("category") or "SPECULATIVE"
    has_evidence = any(lk["rel"] in vocab.EVIDENTIAL_RELATIONS
                       for lk in query.links_of(conn, claim))
    if category == "EMPIRICAL":
        order = ORDER["EMPIRICAL"]
    elif category == "MODEL":
        order = ORDER["formal"] if f.get("formal") else ORDER["computational"]
    else:
        order = ORDER.get(category, ())
    tools = f.get("tools")
    planned: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for kind in DETERMINISTIC:
        if kind not in order:
            reason = _applicable(kind, category, f, has_evidence) or (
                f"not_applicable: not a check for a {category} claim")
            skipped.append({"kind": kind, "reason": reason})
            continue
        why = _applicable(kind, category, f, has_evidence)
        if why:
            skipped.append({"kind": kind, "reason": why})
            continue
        if kind == "source_check":
            planned.append({"kind": kind, "methods": [], "scope": "provenance",
                            "cost_usd": 0.0, "via": "check_extraction / amend_source"})
            continue
        usable, unusable = [], []
        for m in query.methods_for(conn, kind):
            if m["suspension"]:
                unusable.append(f"{m['method']}: suspended ({'; '.join(m['suspension'])})")
            elif tools is not None and m.get("tool") and m["tool"] not in tools:
                unusable.append(f"{m['method']}: tool {m['tool']} unavailable")
            else:
                usable.append(m)
        if not usable:
            skipped.append({"kind": kind, "reason": "no_method" + (
                " (" + "; ".join(unusable) + ")" if unusable else "")})
            continue
        scope = vocab.KIND_SCOPES[kind][0]
        if kind == "numerical":
            scope = "bounded"   # never a general proof (rule 2): a counterexample search
        planned.append({
            "kind": kind, "scope": scope, "cost_usd": 0.0,
            "methods": [{"method": m["method"], "uses": m["uses"],
                         "reproduced": m["reproduced"], "results": m["results"]}
                        for m in usable],
        })
    deterministic_general = [p for p in planned if p["scope"] in ("general", "sample",
                                                                   "provenance")]
    jury: dict[str, Any] = {"kinds": list(JURY_KINDS), "cost_usd": jury_cost_usd,
                            "approval_required": True}
    if not deterministic_general:
        jury["role"] = "primary"
        jury["why"] = ("no deterministic check reaching the claim itself is suitable and "
                       "available")
    else:
        jury["role"] = "complement"
        jury["why"] = ("deterministic checks come first; a jury may examine formalisations, "
                       "witnesses and proofs (check_formalization, check_witness), it creates "
                       "no proof by vote")
    if (jury["role"] == "primary" and max_cost_usd is not None and jury_cost_usd is not None
            and jury_cost_usd > max_cost_usd):
        skipped.append({"kind": "anti_delphi",
                        "reason": f"cost: estimated ${jury_cost_usd:.2f} above "
                                  f"${max_cost_usd:.2f}"})
        jury["role"] = "not_planned"
    return {"claim": claim, "category": category, "features": f, "planned": planned,
            "skipped": skipped, "jury": jury}
