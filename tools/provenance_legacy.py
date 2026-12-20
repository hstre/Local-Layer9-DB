"""Proposal only (ADR-0016): translate the free-text ``relationship_provenance`` of older
proposal files into the journal form ``l9-link-provenance-1``.

Nothing is written to a proposal file or a node. The output is a report and a JSON mapping for
the project lead to check. Rules (deterministic, conservative):

* a party with a handle ``(I-n)`` is that identity; a bare name is looked up in ``NAMES``
  (checked by a human before use); anything else is ``external``;
* qualifiers of the first proposer ("frühere Quelle nicht festgestellt", "soweit … belegt")
  stay as ``note``; they do not open the field;
* a GitHub commit URL gives ``commit``; every origin is kept verbatim as ``locator``;
* a conditional or unassigned counter-reviewer ("vorgesehen, sofern …", "Offen") is
  ``{"open": <text>}``: an assignment must be made explicitly, never read into prose.

    python tools/provenance_legacy.py data research/kleinflasche/literatur/*/proposal.json
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_proposal  # noqa: E402

from layer9db import Layer9, linkprov  # noqa: E402
from layer9db.canonical import loads_strict  # noqa: E402

# Bare names in older records → identity. Claude's handles I-3/I-4/I-8 are one principal (one
# fingerprint); I-3 is its canonical member. To be confirmed by the project lead.
NAMES = {"Claude": "I-3", "ChatGPT": "I-2", "Dot": "I-7"}
_HANDLE = re.compile(r"\((I-\d+)\)")
_COMMIT = re.compile(r"github\.com/[^/]+/[^/]+/(?:commit|blob)/([0-9a-f]{40})")


def _party(text: str) -> tuple[dict[str, str], str]:
    """(party, rest of the text after the name)."""
    name, _, rest = text.partition(":")
    m = _HANDLE.search(name)
    if m:
        return {"identity": m.group(1)}, rest.strip()
    for n, h in NAMES.items():
        if re.match(rf"^\s*{n}\b", name):
            return {"identity": h}, rest.strip()
    return {"external": name.strip()}, rest.strip()


def convert(old: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    notes: list[str] = []
    first = old.get("first_recorded_proposer") or ""
    if not first.strip():
        orig: dict[str, Any] = {"open": "kein Ideengeber angegeben"}
    else:
        head, sep, qual = first.partition(",")
        party, _ = _party(head)
        orig = dict(party)
        if qual.strip():
            orig["note"] = qual.strip()
        origin = old.get("origin") or ""
        if origin:
            orig["locator"] = origin
            m = _COMMIT.search(origin)
            if m:
                orig["commit"] = m.group(1)
        else:
            orig = {"open": f"Ideengeber {head.strip()} ohne Fundstelle"}
            notes.append("Ideengeber ohne Fundstelle → offen")
        if "identity" in party and not _HANDLE.search(head):
            notes.append(f"Name {head.strip()!r} über NAMES auf {party['identity']} abgebildet")
    contribs = []
    for c in old.get("contributors") or []:
        party, role = _party(c)
        if "identity" in party and not _HANDLE.search(c.partition(":")[0]):
            notes.append(f"Name in {c.partition(':')[0].strip()!r} über NAMES abgebildet")
        if any(x.get("identity", x.get("external")) == party.get(
                "identity", party.get("external")) for x in contribs):
            notes.append(f"{c!r} doppelt genannt, zusammengefasst")
            continue
        contribs.append({**party, "role": role or "nicht angegeben"})
    new: dict[str, Any] = {"schema": linkprov.SCHEMA, "originator": orig,
                           "contributors": contribs,
                           "counterreviewer": {"open": (old.get("counterreview") or
                                                        "nicht angegeben").strip()}}
    sub = old.get("submitted_by")
    if sub:
        m = _HANDLE.search(sub)
        if m:
            new["submitter"] = {"identity": m.group(1)}
        else:
            notes.append(f"Einreicher {sub!r} ohne Kennung, nicht übernommen")
    return new, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("home")
    ap.add_argument("proposals", nargs="+")
    ap.add_argument("--json", help="write the mapping to this file")
    args = ap.parse_args(argv)
    mapping: dict[str, Any] = {}
    for f in args.proposals:
        prop = loads_strict(Path(f).read_text(encoding="utf-8"))
        old = prop.get(apply_proposal.PROVENANCE_KEY) or {}
        conv = {}
        for key, rec in old.items():
            if isinstance(rec, dict) and rec.get("schema") == linkprov.SCHEMA:
                continue
            new, notes = convert(rec)
            conv[key] = {"edge": rec.get("edge"), "new": new, "notes": notes}
        if not conv:
            continue
        trial = copy.deepcopy(prop)
        trial[apply_proposal.PROVENANCE_KEY] = {k: v["new"] for k, v in conv.items()}
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(args.home, Path(tmp) / "node")
            db = Layer9(Path(tmp) / "node")
            try:
                apply_proposal.apply(db, trial)
                dry = "ok"
            except Exception as exc:     # report, never write
                dry = f"refused: {exc}"
            finally:
                db.close()
        mapping[f] = {"dry_run_on_copy": dry, "edges": conv}
    out = json.dumps(mapping, ensure_ascii=False, indent=1)
    if args.json:
        Path(args.json).write_text(out + "\n", encoding="utf-8")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
