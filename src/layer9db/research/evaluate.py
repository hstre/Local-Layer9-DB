"""Comparison with reference solutions, after a run (ADR-0006 §6).

Only for controlled cases with an independent reference. The reference file is read here and
nowhere else; the orchestrator and the prompts never import this module. With a handful of
cases this is a count, not an error rate: nothing here generalises.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# How an epistemic status reads as a verdict, for the comparison only. contested and open
# states are no verdict of the procedure.
STATUS_AS_VERDICT = {
    "validated": "support", "cross_model_checked": "support",
    "provisionally_supported": "support", "refuted": "refute",
    "open_insufficient_evidence": "insufficient_evidence",
}


def load_references(path: str | Path) -> dict[str, dict[str, Any]]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["references"]


def compare(result, refs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    rows, totals = [], {"n": 0, "process": 0, "process_no_verdict": 0}
    per_model = {m: {"initial": 0, "final": 0, "n": 0} for m in result.models
                 if m in {mm for c in result.claims for mm in c["per_model"]}}
    for c in result.claims:
        ref = refs.get(c["label"])
        if ref is None:
            continue
        ok = set(ref["accept"])
        totals["n"] += 1
        models = {}
        for m, pm in c["per_model"].items():
            ini = pm["initial"]["verdict"] if pm["initial"] else None
            fin = pm["final"]["verdict"] if pm["final"] else None
            models[m] = {"initial": ini, "final": fin,
                         "initial_ok": ini in ok, "final_ok": fin in ok}
            per_model[m]["n"] += 1
            per_model[m]["initial"] += ini in ok
            per_model[m]["final"] += fin in ok
        pv = STATUS_AS_VERDICT.get(c["status"])
        totals["process"] += pv in ok
        totals["process_no_verdict"] += pv is None
        rows.append({"label": c["label"], "type": ref["type"], "reference": ref["verdict"],
                     "explanation": ref["explanation"], "status": c["status"],
                     "process_verdict": pv, "process_ok": pv in ok, "models": models})
    return {"rows": rows, "totals": totals, "per_model": per_model}
