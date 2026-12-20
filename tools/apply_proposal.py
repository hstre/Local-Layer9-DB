"""Apply a proposal (a list of journal operations) to a Layer-9 node.

A proposal is the way results are handed in for approval before they enter a shared journal
(ADR-0010, real pilot: "zunächst als nachvollziehbare Prüfvorschläge"). Format::

    {"ops": [{"ref": "$name", "op": "...", "actor": "I-1", "via": ["$claude"],
              "payload": {...}}, ...]}

Strings of the form ``$name`` anywhere in actor, via or payload are replaced by the first handle
returned by the operation that carried ``"ref": "$name"``. Every operation goes through
``Layer9.submit``; nothing else writes.

Provenance of relations (ADR-0016, generation 13): ``relationship_provenance`` maps the ``ref``
of a ``link`` op to a record in the form ``l9-link-provenance-1`` (originator with locator or
commit, contributors, counterreviewer; unknown entries marked ``{"open": "<why>"}``). It is put
into the link's payload as ``relation_provenance`` and so reaches the journal. Every link between
two claims must carry one. The whole proposal is checked before anything is written: references
defined before use and unique, identity references naming identities, no orphaned or duplicate
provenance entries, every record valid. ``--write`` first runs the proposal on a copy and only
then on the node, so a refusal never leaves a partial import.

Default is a dry run on a temporary copy of the node: it prints the handles and the work queue
before and after. ``--write`` applies the proposal to the node itself and needs the explicit
approval of the project lead.

    python tools/apply_proposal.py data research/kleinflasche/pilot/proposal.json
    python tools/apply_proposal.py data research/kleinflasche/pilot/proposal.json --write
"""

from __future__ import annotations

import argparse
import collections
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from layer9db import Layer9, linkprov, tasks, vocab
from layer9db.canonical import DuplicateKeyError, loads_strict

PROVENANCE_KEY = "relationship_provenance"
CLAIM_RELATIONS = frozenset(r for r, (a, b) in vocab.RELATIONS.items()
                            if a == {"claim"} and b == {"claim"})


class ProposalError(ValueError):
    """The proposal is refused as a whole; nothing was written."""


def _resolve(obj: Any, refs: dict[str, str]) -> Any:
    if isinstance(obj, str) and obj.startswith("$"):
        if obj not in refs:
            raise KeyError(f"unresolved reference {obj}")
        return refs[obj]
    if isinstance(obj, list):
        return [_resolve(x, refs) for x in obj]
    if isinstance(obj, dict):
        return {k: _resolve(v, refs) for k, v in obj.items()}
    return obj


def _strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, list):
        return [s for x in obj for s in _strings(x)]
    if isinstance(obj, dict):
        return [s for x in obj.values() for s in _strings(x)]
    return []


def _identity_refs(raw: Any) -> list[Any]:
    """The values a provenance record uses as identities."""
    out = []
    if isinstance(raw, dict):
        for k in ("originator", "counterreviewer", "submitter"):
            if isinstance(raw.get(k), dict) and "identity" in raw[k]:
                out.append(raw[k]["identity"])
        if isinstance(raw.get("contributors"), list):
            out += [c["identity"] for c in raw["contributors"]
                    if isinstance(c, dict) and "identity" in c]
    return out


def validate(db: Layer9 | None, proposal: dict[str, Any], *,
             require_provenance: bool = True) -> dict[str, dict[str, Any]]:
    """Check the whole proposal before the first write; return provenance by link ref.

    Refuses: a reference used before (or without) its definition, a reference defined twice,
    a provenance entry for no link op (orphaned), a link carrying provenance twice
    (contradictory), an identity reference that names no identity, an invalid record, and a
    link between claims without provenance (unless ``require_provenance`` is off, which only a
    dry run may do)."""
    ops = proposal.get("ops")
    if not isinstance(ops, list):
        raise ProposalError("ops must be a list")
    defined: dict[str, str] = {}
    for n, op in enumerate(ops, 1):
        used = _strings([op.get("actor"), op.get("via") or [], op.get("payload") or {}])
        for s in used:
            if s.startswith("$") and s not in defined:
                raise ProposalError(f"op {n} ({op.get('op')}): reference {s} is not defined by "
                                    "an earlier op")
        ref = op.get("ref")
        if ref is not None:
            if not isinstance(ref, str) or not ref.startswith("$"):
                raise ProposalError(f"op {n}: ref must look like $name")
            if ref in defined:
                raise ProposalError(f"op {n}: reference {ref} is defined twice")
            defined[ref] = op.get("op")
    prov = proposal.get(PROVENANCE_KEY) or {}
    if not isinstance(prov, dict):
        raise ProposalError(f"{PROVENANCE_KEY} must map link refs to records")
    links = {op["ref"]: op for op in ops if op.get("op") == "link" and op.get("ref")}
    for key in prov:
        if key not in links:
            raise ProposalError(f"{PROVENANCE_KEY}[{key!r}] belongs to no link op (orphaned)")
    known = set() if db is None else {
        r[0] for r in db.conn.execute("SELECT handle FROM identities")}
    out: dict[str, dict[str, Any]] = {}
    placeholder: dict[str, str] = {}
    for n, op in enumerate(ops, 1):
        if op.get("op") != "link":
            continue
        payload = op.get("payload") or {}
        raw = prov.get(op.get("ref")) if op.get("ref") else None
        if raw is not None and linkprov.FIELD in payload:
            raise ProposalError(f"op {n}: provenance given both in the payload and in "
                                f"{PROVENANCE_KEY} (contradictory)")
        raw = raw if raw is not None else payload.get(linkprov.FIELD)
        if raw is None:
            if require_provenance and payload.get("rel") in CLAIM_RELATIONS:
                raise ProposalError(
                    f"op {n}: {payload.get('rel')} between claims needs provenance "
                    f"({linkprov.SCHEMA}; mark unknown fields {{'open': '<why>'}})")
            continue
        for ident in _identity_refs(raw):
            if isinstance(ident, str) and ident.startswith("$"):
                if defined.get(ident) != "register_identity":
                    raise ProposalError(f"op {n}: provenance names {ident}, which is not an "
                                        "identity registered in this proposal")
                placeholder.setdefault(ident, f"I-{900000 + len(placeholder)}")
            elif db is not None and ident not in known:
                raise ProposalError(f"op {n}: provenance names {ident!r}, which is not a "
                                    "registered identity")
        try:
            linkprov.normalize(_resolve(raw, placeholder | {
                k: f"I-{800000 + i}" for i, k in enumerate(defined) if k not in placeholder}))
        except linkprov.ProvenanceError as exc:
            raise ProposalError(f"op {n}: {exc}") from exc
        if op.get("ref"):
            out[op["ref"]] = raw
    return out


def apply(db: Layer9, proposal: dict[str, Any], *,
          require_provenance: bool = True) -> dict[str, str]:
    prov = validate(db, proposal, require_provenance=require_provenance)
    refs: dict[str, str] = {}
    for n, op in enumerate(proposal["ops"], 1):
        payload = dict(op["payload"])
        if op.get("ref") in prov:
            payload[linkprov.FIELD] = prov[op["ref"]]
        res = db.submit(op["op"], _resolve(payload, refs),
                        actor=_resolve(op.get("actor"), refs),
                        via=_resolve(op.get("via") or [], refs))
        if op.get("ref"):
            refs[op["ref"]] = res.handle
        print(f"{n:3d} {op['op']:<18} -> {', '.join(res.handles) or '-'}")
    return refs


def queue_summary(db: Layer9) -> dict[str, int]:
    return dict(sorted(collections.Counter(
        t["task_type"] for t in tasks.list_tasks(db.conn) if t["status"] == "open").items()))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("home", help="Layer-9 node (e.g. data)")
    ap.add_argument("proposal", help="proposal JSON")
    ap.add_argument("--write", action="store_true",
                    help="apply to the node itself (needs the project lead's approval)")
    ap.add_argument("--without-provenance", action="store_true",
                    help="dry run only: allow links between claims without provenance "
                         "(older proposals, ADR-0016)")
    args = ap.parse_args(argv)
    if args.write and args.without_provenance:
        ap.error("--without-provenance is for dry runs only")
    try:
        proposal = loads_strict(Path(args.proposal).read_text(encoding="utf-8"))
    except (DuplicateKeyError, json.JSONDecodeError) as exc:
        print(f"refused, nothing written: {exc}", file=sys.stderr)
        return 1
    req = not args.without_provenance
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(args.home)
        shutil.copytree(home, Path(tmp) / "node")
        db = Layer9(Path(tmp) / "node")
        try:
            before = queue_summary(db)
            refs = apply(db, proposal, require_provenance=req)
            after = queue_summary(db)
        except Exception as exc:   # OpError, ProposalError, KeyError: refused as a whole
            print(f"refused, nothing written: {exc}", file=sys.stderr)
            return 1
        finally:
            db.close()
        if args.write:     # the copy ran through: now the node itself
            db = Layer9(home)
            try:
                refs = apply(db, proposal, require_provenance=req)
                after = queue_summary(db)
            finally:
                db.close()
    print(json.dumps({"written": args.write, "refs": refs, "queue_before": before,
                      "queue_after": after}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
