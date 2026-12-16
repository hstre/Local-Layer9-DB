"""Simulated model answers for testing a research run without API costs (ADR-0006 §5).

The simulated "models" fill in the answer template of each prompt deterministically. Which
verdicts they give is set by a plan: proposition label → per reviewer position (initial, final).
The plan is test data, not knowledge: a simulated run proves that the procedure works, not that
any verdict is right.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from .prompts import template_of

# For controlled-v1 and -v2 (same labels): deliberately mixed so that every part of the report
# is exercised (agreement, change of mind after critique, persisting dissent, insufficient
# information).
PLAN_CONTROLLED_V1: dict[str, list[tuple[str, ...]]] = {
    "K1-a": [("support", "support")] * 3,
    "K2-a": [("support", "refute"), ("refute", "refute"), ("refute", "refute")],
    "K3-a": [("support", "support"), ("refute", "refute"), ("refute", "refute")],
    "K4-a": [("support", "support")] * 3,
    "K4-b": [("support", "refute"), ("refute", "refute"), ("support", "support")],
    "K5-a": [("insufficient_evidence", "insufficient_evidence"),
             ("insufficient_evidence", "insufficient_evidence"),
             ("support", "insufficient_evidence")],
}

_LABEL_RE = re.compile(r"(C-\d+) \(([^)]+)\)")


def responder(reviewers: list[str], plan: dict[str, list[tuple[str, ...]]] | None = None,
              default: tuple[str, str] = ("support", "support")
              ) -> Callable[[str, list[dict[str, str]], str], str]:
    plan = plan or {}

    def verdicts(model: str, label: str, purpose: str = "") -> tuple[str, str]:
        """(initial, this revision). A plan row may carry three positions (initial,
        self-revision, anti-Delphi) for the efficacy test."""
        i = reviewers.index(model) if model in reviewers else 0
        row = plan.get(label)
        pos = row[i] if row and i < len(row) else default
        if len(pos) == 3:
            return pos[0], pos[1] if "Selbstrevision" in purpose else pos[2]
        return pos

    def answer(model: str, messages: list[dict[str, str]], purpose: str) -> str:
        prompt = messages[-1]["content"]
        if messages[-1]["role"] == "user" and "nicht verwendbar" in prompt:
            prompt = messages[1]["content"]
        labels = dict(_LABEL_RE.findall(prompt))
        tmpl = template_of(prompt)
        fam = model.split("/")[0]
        if "propositions" in tmpl:
            return json.dumps({"propositions": [{
                "statement": "simuliert: die gefragte Größe ist beschränkt",
                "assumptions": ["simulierte Annahme"], "scope": "simuliert"}]})
        if "assessments" in tmpl:
            out = []
            for a in tmpl["assessments"]:
                h = a["proposition"]
                v = verdicts(model, labels.get(h, h))[0]
                item: dict[str, Any] = {
                    "proposition": h, "verdict": v,
                    "approach": f"{fam} (simuliert): direkte Prüfung von {h}",
                    "assumptions_used": ["die angegebenen Annahmen"],
                    "derivation_steps": [f"{fam}: Annahmen von {h} festhalten",
                                         f"{fam}: kleine Fälle von {h} durchrechnen",
                                         f"{fam}: allgemeines Argument für {h} prüfen"],
                    "result": f"{fam} (simuliert): Urteil {v} für {h}",
                    "counterexamples": [], "objections": [], "uncertainties": [
                        f"{fam} (simuliert): Rechenschritte nicht formal verifiziert"],
                    "abandoned_approaches": [],
                    "refined_statement": None}
                if v == "refute":
                    item["counterexamples"] = [f"{fam} (simuliert): Gegenbeispiel zu {h}"]
                    item["abandoned_approaches"] = [{"approach": f"{fam}: Induktion für {h}",
                                                     "why_failed": "simuliert: Schritt gilt "
                                                                   "nicht allgemein"}]
                    item["refined_statement"] = f"simuliert: {h} gilt unter Zusatzbedingung"
                out.append(item)
            return json.dumps({"assessments": out,
                               "open_questions": [f"{fam} (simuliert): Gilt das Muster auch "
                                                  "für verwandte Aussagen?"],
                               "protocol_critique": None})
        out = []
        for r in tmpl["revisions"]:
            h = r["proposition"]
            first, final = verdicts(model, labels.get(h, h), purpose)
            out.append({
                "proposition": h, "verdict": final,
                "rationale": f"{fam} (simuliert): nach Kreuzprüfung Urteil {final}",
                "change_reason": (f"{fam} (simuliert): Gegenbeispiel eines anderen Gutachtens "
                                  "nachgerechnet") if final != first else None,
                "examined": [{"review": e["review"],
                              "finding": "holds" if final != "refute" else "unclear",
                              "note": f"{fam} (simuliert): Schritte von {e['review']} geprüft"}
                             for e in r.get("examined", [])],
                "weaknesses_sought": [f"{fam} (simuliert): Randfälle geprüft"],
                "counterarguments_considered": [f"{fam} (simuliert): Gegenargument erwogen"],
                "common_failure_modes": [f"{fam} (simuliert): gemeinsame Lesart der Annahmen"],
                "remaining_objections": [],
                "verdict_reason": f"{fam} (simuliert): eigenes und fremde Argumente abgewogen",
                "responses": [{"objection": o["objection"],
                               "stance": "concede" if final == "refute" else "rebut",
                               "reason": f"{fam} (simuliert): Einwand nachgeprüft"}
                              for o in r.get("responses", [])],
                "new_objections": [], "uncertainties": [], "refined_statement": None})
        return json.dumps({"revisions": out, "open_questions": [], "protocol_critique": None})

    return answer


def plan_efficacy(labels: list[str], reviewers: list[str]) -> dict[str, list[tuple[str, ...]]]:
    """Synthetic verdicts (initial, self-revision, anti-Delphi) for a dry run of the efficacy
    test. Derived from a hash of label and model only — never from the reference solutions, so
    the dry run says nothing about any verdict; it exercises every branch of the evaluation
    (unchanged, changed, missing-free disagreement)."""
    import hashlib
    vs = ("support", "refute", "insufficient_evidence")
    plan = {}
    for lab in labels:
        row = []
        for m in reviewers:
            h = hashlib.sha256(f"{lab}|{m}".encode()).digest()
            a = vs[h[0] % 3]
            b = a if h[1] % 4 else vs[h[2] % 3]
            c = a if h[3] % 3 else vs[h[4] % 3]
            row.append((a, b, c))
        plan[lab] = row
    return plan
