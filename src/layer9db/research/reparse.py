"""Re-read stored model answers with the current parser, without any model call (ADR-0008 §5).

The DESi jury pilot lost 337 of 800 answers of one reviewer to a too strict parser; only the
stored raw answers made the correction possible. Every research run therefore keeps each answer
as received (``RunResult.responses``, written to ``responses.jsonl``). This module applies the
parser to them again and reports what changes. It never calls a model and never writes to a
Layer-9 node.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import prompts


def load(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()]


def handles_of(spec: dict[str, Any] | None) -> list[str]:
    if not spec:
        return []
    if spec.get("parser") == "initial":
        return list(spec["handles"])
    if spec.get("parser") == "revision":
        return list(spec["need"])
    return []


def parse(entry: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """(parsed, error) for one stored answer under the current parser."""
    spec = entry.get("parser") or {}
    try:
        if spec.get("parser") == "initial":
            return prompts.parse_initial(entry["text"], spec["handles"]), None
        if spec.get("parser") == "revision":
            return prompts.parse_revision(entry["text"], spec["need"]), None
        if spec.get("parser") == "formulation":
            return {"propositions": prompts.parse_formulation(entry["text"])}, None
        return None, "no parser recorded"
    except prompts.AnswerError as exc:
        return None, str(exc)


def reparse(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per stored answer: was it usable then, is it usable now, and the verdicts it states."""
    out = []
    for e in entries:
        parsed, err = parse(e)
        hs = handles_of(e.get("parser"))
        verdicts = ({h: v["verdict"] for h, v in parsed["items"].items()}
                    if parsed and "items" in parsed else prompts.stated_verdicts(e["text"], hs))
        out.append({"model": e["model"], "purpose": e["purpose"], "attempt": e["attempt"],
                    "was_usable": e.get("parse_error") is None, "usable_now": err is None,
                    "error_now": err, "verdicts": verdicts})
    return out


def write(path: str | Path, entries: list[dict[str, Any]]) -> None:
    """Deterministic order (answers arrive in parallel, in any order)."""
    rows = sorted(entries, key=lambda e: (e["purpose"], e["model"], e["attempt"]))
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n"
                                  for r in rows), encoding="utf-8")
