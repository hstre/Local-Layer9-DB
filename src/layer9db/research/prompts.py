"""Prompts and answer parsing for research runs (ADR-0006 §3).

Organisational blinding: an initial prompt is built from the case material and the round's
packet only — never from the journal's reviews. An anti-Delphi prompt is built from what the
access rules let *this* model read after disclosure. Other reviews are shown under their neutral
handles (V-n), without model names, so that brand reputation does not weigh in.

Every prompt ends with an answer template between ``<<VORLAGE>>`` and ``<<ENDE>>``; the handles
the engine will require (reviews to examine, objections to answer) are pre-filled.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .. import vocab

SYSTEM = (
    "Du bist ein unabhängiger wissenschaftlicher Gutachter in einem Prüfverfahren mit mehreren "
    "Gutachtern (Layer 9). Du arbeitest allein in einem frischen Kontext. Prüfe sorgfältig, "
    "rechne nach, suche aktiv nach Gegenbeispielen und versteckten Annahmen. Eine Aussage gilt "
    "nur, wenn sie wie formuliert gilt. Wenn die Angaben nicht ausreichen, sage das "
    "(insufficient_evidence). Erfinde keine Quellen. Antworte ausschließlich mit einem einzigen "
    "JSON-Objekt nach der Vorlage, ohne Text davor oder danach. Schreibe Texte auf Deutsch, "
    "knapp und nachprüfbar."
)

VERDICT_HELP = ("verdict: \"support\" (gilt wie formuliert), \"refute\" (gilt nicht wie "
                "formuliert; nenne Gegenbeispiel oder Einwand), \"insufficient_evidence\" (aus den "
                "Angaben nicht entscheidbar), \"undecided\" (du kommst zu keinem Urteil)")
OBJECTION_HELP = (
    "Einwand: {\"kind\": eines von " + ", ".join(vocab.OBJECTION_KINDS)
    + ", \"severity\": minor|major|critical, \"text\": Begründung, \"against\": optional V-n}. "
    "Die Bedeutung ergibt sich aus kind, nicht aus severity: counterexample = Gegenbeweis gegen "
    "die Aussage wie formuliert (ein Fall, der alle Annahmen, Quantoren und den "
    "Geltungsbereich erfüllt und die Aussage verletzt); evidence_gap = nötige Angaben fehlen "
    "(widerlegt nie); logical_gap / formal_error = Fehler in einer Herleitung, die Aussage wird "
    "davon getrennt beurteilt; scope = Streit über Geltungsbereich oder Lesart. Mit "
    "\"against\": \"V-n\" richtet sich ein Einwand gegen die Herleitung eines einzelnen "
    "Gutachtens statt gegen die Aussage. severity sagt nur, wie stark der Einwand wiegt.")


def _template(obj: Any) -> str:
    return "<<VORLAGE>>\n" + json.dumps(obj, ensure_ascii=False, indent=1) + "\n<<ENDE>>"


def template_of(prompt: str) -> Any:
    """The answer template embedded in a prompt (used by the simulated client)."""
    m = re.search(r"<<VORLAGE>>\n(.*)\n<<ENDE>>", prompt, re.S)
    return json.loads(m.group(1)) if m else None


def initial(case: dict[str, Any], props: list[dict[str, Any]], prior: list[str]) -> list[dict]:
    """``props``: [{label, handle, statement, assumptions, scope}] of one case."""
    lines = [f"Forschungsfrage: {case['question']}"]
    if case.get("material"):
        lines += ["", "Unterlagen:", case["material"]]
    if prior:
        lines += ["", "Frühere Arbeit in diesem Wissensspeicher (zur Berücksichtigung; "
                  "gescheiterte Wege nicht wiederholen, ohne es zu begründen):", *prior]
    lines += ["", "Zu prüfende Aussagen:"]
    for p in props:
        lines.append(f"- {p['handle']} ({p['label']}): {p['statement']}")
        lines.append(f"  Annahmen: {'; '.join(p['assumptions']) or 'keine angegeben'}")
        if p.get("scope"):
            lines.append(f"  Geltungsbereich: {p['scope']}")
    lines += [
        "", "Aufgabe: Erarbeite für jede Aussage eigenständig Lösungsansatz, verwendete Annahmen,"
        " Herleitung (nachprüfbare Einzelschritte), Ergebnis, mögliche Gegenbeispiele, "
        "Unsicherheiten und gescheiterte Lösungswege. Gilt eine Aussage nur unter einer "
        "zusätzlichen Bedingung, urteile \"refute\" und formuliere die verfeinerte Aussage in "
        "refined_statement. Offene Forschungsfragen (höchstens zwei) und Kritik am "
        "Prüfverfahren selbst sind willkommen. In counterexamples gehören nur Fälle, die die "
        "Aussage wie formuliert widerlegen; Beispiele, die nur veranschaulichen, gehören in "
        "derivation_steps.", VERDICT_HELP, OBJECTION_HELP, "",
        _template({
            "assessments": [{
                "proposition": p["handle"], "verdict": "", "approach": "",
                "assumptions_used": [""], "derivation_steps": ["", ""], "result": "",
                "counterexamples": [], "objections": [], "uncertainties": [],
                "abandoned_approaches": [{"approach": "", "why_failed": ""}],
                "refined_statement": None} for p in props],
            "open_questions": [], "protocol_critique": None}),
    ]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}]


def revision(case: dict[str, Any], items: list[dict[str, Any]], iteration: int) -> list[dict]:
    """``items``: per proposition {handle, label, statement, mine, others, examine, owed}:
    ``mine`` / ``others`` are review dicts {handle, verdict, body} (others: initial reviews and,
    from the second pass on, their latest revisions), ``examine`` the initial reviews the engine
    requires to be examined, ``owed`` the objections {handle, kind, severity, text} this model
    must answer."""
    lines = [f"Forschungsfrage: {case['question']}"]
    if case.get("material"):
        lines += ["", "Unterlagen:", case["material"]]
    lines += ["", f"Anti-Delphi-Phase, Durchgang {iteration}. Die Erstgutachten sind offengelegt."
              " Prüfe die anderen Gutachten kritisch: Suche Fehler, entwickle Gegenbeispiele, "
              "benenne gemeinsame unberechtigte Annahmen aller Gutachten (auch deiner eigenen), "
              "prüfe alternative Lösungswege. Ändere dein Urteil nur mit Begründung; eine Einigung"
              " ist nicht verlangt. Beantworte jeden offenen Einwand der anderen: \"rebut\" "
              "(widersprechen, mit Grund) oder \"concede\" (zustimmen, dass er die Aussage in der "
              "angegebenen Schwere trifft). Ein kritischer Einwand, dem alle anderen zustimmen, "
              "gilt als Widerlegung der Aussage. Ist nur die Rechnung des Einwands richtig, trifft "
              "er die Aussage aber nicht (etwa weil er eine andere Lesart voraussetzt), dann "
              "\"rebut\" mit diesem Grund.",
              VERDICT_HELP, OBJECTION_HELP]
    tmpl = []
    for it in items:
        lines += ["", f"=== Aussage {it['handle']} ({it['label']}): {it['statement']}",
                  f"Dein bisheriges Gutachten {it['mine']['handle']}:",
                  json.dumps(_digest(it["mine"]), ensure_ascii=False)]
        for o in it["others"]:
            lines += [f"Gutachten {o['handle']} (anderer Gutachter):",
                      json.dumps(_digest(o), ensure_ascii=False)]
        if it["owed"]:
            lines.append("Offene Einwände anderer, die du beantworten musst:")
            lines += [f"- {o['handle']} [{o['kind']}, {o['severity']}]: {o['text']}"
                      for o in it["owed"]]
        if it.get("own"):
            lines.append("Deine eigenen offenen Einwände. Ziehe einen zurück (\"withdraw\", mit "
                         "Grund), wenn er die Aussage nach deinem jetzigen Urteil nicht mehr "
                         "trifft; sonst \"keep\":")
            lines += [f"- {o['handle']} [{o['kind']}, {o['severity']}]: {o['text']}"
                      for o in it["own"]]
        tmpl.append({
            "proposition": it["handle"], "verdict": "", "rationale": "", "change_reason": None,
            "examined": [{"review": h, "finding": "holds|fails|unclear", "note": ""}
                         for h in it["examine"]],
            "weaknesses_sought": [""], "counterarguments_considered": [""],
            "common_failure_modes": [""], "remaining_objections": [], "verdict_reason": "",
            "responses": [{"objection": o["handle"], "stance": "rebut|concede", "reason": ""}
                          for o in it["owed"]],
            "own_objections": [{"objection": o["handle"], "stance": "keep|withdraw",
                                "reason": ""} for o in it.get("own") or []],
            "new_objections": [], "uncertainties": [], "refined_statement": None})
    lines += ["", _template({"revisions": tmpl, "open_questions": [],
                             "protocol_critique": None})]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}]


def self_revision(case: dict[str, Any], items: list[dict[str, Any]]) -> list[dict]:
    """Condition B of the efficacy test (ADR-0008): a second, independent check of one's own
    initial review, in a fresh context, with no information about any other review. ``items``:
    per proposition {handle, label, statement, mine} — ``mine`` is the model's own journaled
    initial review, shown exactly as in the anti-Delphi prompt (condition C)."""
    lines = [f"Forschungsfrage: {case['question']}"]
    if case.get("material"):
        lines += ["", "Unterlagen:", case["material"]]
    lines += ["", "Zweite Prüfung. Du siehst dein eigenes Erstgutachten erneut, in einem neuen "
              "Kontext. Prüfe es kritisch: Suche Fehler, entwickle Gegenbeispiele, benenne "
              "unberechtigte Annahmen, prüfe alternative Lösungswege. Ändere dein Urteil nur mit "
              "Begründung; ein unverändertes Urteil ist ebenso zulässig.",
              VERDICT_HELP, OBJECTION_HELP]
    tmpl = []
    for it in items:
        lines += ["", f"=== Aussage {it['handle']} ({it['label']}): {it['statement']}",
                  f"Dein bisheriges Gutachten {it['mine']['handle']}:",
                  json.dumps(_digest(it["mine"]), ensure_ascii=False)]
        tmpl.append({
            "proposition": it["handle"], "verdict": "", "rationale": "", "change_reason": None,
            "weaknesses_sought": [""], "counterarguments_considered": [""],
            "common_failure_modes": [""], "remaining_objections": [], "verdict_reason": "",
            "uncertainties": [], "refined_statement": None})
    lines += ["", _template({"revisions": tmpl, "open_questions": [],
                             "protocol_critique": None})]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}]


_DIGEST_KEYS = ("approach", "assumptions_used", "result", "rationale", "verdict_reason",
                "counterexamples", "objections", "uncertainties", "refined_statement",
                "change_reason")


def _digest(r: dict[str, Any]) -> dict[str, Any]:
    body = r["body"]
    out = {"verdict": r["verdict"]}
    steps = (body.get("derivation") or {}).get("steps")
    if steps:
        out["derivation_steps"] = steps
    out.update({k: body[k] for k in _DIGEST_KEYS if body.get(k)})
    return out


def formulate(question: str, prior: list[str], n_max: int = 3) -> list[dict]:
    """Phase A for a bare research question: state up to ``n_max`` checkable propositions."""
    lines = [f"Forschungsfrage: {question}"]
    if prior:
        lines += ["", "Frühere Arbeit in diesem Wissensspeicher:", *prior]
    lines += ["", f"Formuliere höchstens {n_max} prüfbare Aussagen, die die Frage beantworten "
              "würden, jeweils mit ausdrücklichen Annahmen und Geltungsbereich. Formuliere "
              "neutral; die Aussagen werden anschließend von anderen Gutachtern unabhängig "
              "geprüft, nicht von dir.", "",
              _template({"propositions": [{"statement": "", "assumptions": [""], "scope": ""}]})]
    sys_ = ("Du formulierst prüfbare wissenschaftliche Aussagen zu einer Forschungsfrage. "
            "Antworte ausschließlich mit einem JSON-Objekt nach der Vorlage, Texte auf Deutsch.")
    return [{"role": "system", "content": sys_}, {"role": "user", "content": "\n".join(lines)}]


def parse_formulation(text: str, n_max: int = 3) -> list[dict[str, Any]]:
    obj = extract_json(text)
    out = []
    for p in obj.get("propositions") or []:
        if isinstance(p, dict) and _text(p.get("statement")):
            out.append({"statement": _text(p["statement"]),
                        "assumptions": _strs(p.get("assumptions"), 6),
                        "scope": _text(p.get("scope")) or None})
    if not out:
        raise AnswerError("keine Aussage formuliert")
    return out[:n_max]


def repair(messages: list[dict], answer: str, problem: str) -> list[dict]:
    """One corrective follow-up in the same (stateless) exchange."""
    return [*messages, {"role": "assistant", "content": answer[:6000]},
            {"role": "user", "content": f"Die Antwort ist nicht verwendbar: {problem}. Antworte "
             "erneut, ausschließlich mit dem vollständigen JSON-Objekt nach der Vorlage."}]


# ── parsing ─────────────────────────────────────────────────────────────────────────────────

class AnswerError(Exception):
    pass


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """A key given twice is ambiguous (which verdict counts?): the answer is refused, never
    resolved silently by keeping the last value."""
    seen: dict[str, Any] = {}
    for k, v in pairs:
        if k in seen:
            raise AnswerError(f"doppelter JSON-Schlüssel {k!r}")
        seen[k] = v
    return seen


def _loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_no_duplicate_keys)


def extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?|\n?```$", "", text).strip()
    try:
        obj = _loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise AnswerError("kein JSON-Objekt gefunden") from None
        try:
            obj = _loads(text[start:end + 1])
        except ValueError as exc:
            raise AnswerError(f"ungültiges JSON ({exc.msg})") from None
    if not isinstance(obj, dict):
        raise AnswerError("die Antwort ist kein JSON-Objekt")
    return obj


def _strs(x: Any, limit: int = 12) -> list[str]:
    if isinstance(x, str):
        x = [x]
    if not isinstance(x, list):
        return []
    return [s.strip() for s in x if isinstance(s, str) and s.strip()][:limit]


def _text(x: Any) -> str:
    return x.strip() if isinstance(x, str) else ""


def _objections(x: Any) -> list[dict[str, str]]:
    out = []
    for o in x if isinstance(x, list) else []:
        if isinstance(o, str):
            o = {"text": o}
        if not isinstance(o, dict) or not _text(o.get("text")):
            continue
        kind = o.get("kind") if o.get("kind") in vocab.OBJECTION_KINDS else "other"
        sev = o.get("severity") if o.get("severity") in vocab.SEVERITIES else "major"
        item = {"kind": kind, "severity": sev, "text": _text(o["text"])}
        if isinstance(o.get("against"), str) and re.fullmatch(r"V-\d+", o["against"].strip()):
            item["against"] = o["against"].strip()
        out.append(item)
    return out[:6]


def _verdict(x: Any) -> str:
    v = _text(x).lower()
    if v not in vocab.VERDICTS:
        raise AnswerError(f"verdict {x!r} ist keines von {list(vocab.VERDICTS)}")
    return v


ENTRY_KEYS = ("assessments", "revisions")


def _by_proposition(x: Any, handles: list[str]) -> dict[str, dict[str, Any]]:
    """Entries by proposition (ADR-0008 v6). Refused as ambiguous: two entries for one
    proposition, an entry that is no object, and a proposition id that is no string or not one
    of the claim handles of the prompt (an unknown id cannot be attributed to any claim; it is
    never mapped to the nearest one). Only surrounding whitespace is removed; identity is case-
    and symbol-preserving (ADR-0003 §1)."""
    if x is None:
        return {}
    if not isinstance(x, list):
        raise AnswerError("Beurteilungen sind keine Liste")
    known = set(handles)
    by: dict[str, dict[str, Any]] = {}
    for a in x:
        if not isinstance(a, dict):
            raise AnswerError("ein Eintrag der Beurteilungen ist kein Objekt")
        pid = a.get("proposition")
        if not isinstance(pid, str) or pid.strip() not in known:
            raise AnswerError(f"ungültige Claim-Kennung {pid!r} (erwartet: "
                              f"{', '.join(handles)})")
        pid = pid.strip()
        if pid in by:
            raise AnswerError(f"doppelte Beurteilung für {pid}")
        by[pid] = a
    return by


def _entries(obj: dict[str, Any], key: str, handles: list[str]) -> dict[str, dict[str, Any]]:
    """The entries under ``key``. If the answer *also* carries the other list (assessments and
    revisions at once), a proposition judged differently in the two lists makes the answer
    contradictory and it is refused; neither list silently wins (ADR-0008 v6)."""
    lists = {k: _by_proposition(obj.get(k), handles) for k in ENTRY_KEYS if k in obj}
    by = lists.get(key, {})
    if len(lists) > 1:
        a, b = (lists[k] for k in ENTRY_KEYS)
        for h in sorted(set(a) & set(b)):
            va, vb = _text(a[h].get("verdict")).lower(), _text(b[h].get("verdict")).lower()
            if va != vb:
                raise AnswerError(f"widersprüchliche Urteile für {h}: assessments {va!r}, "
                                  f"revisions {vb!r}")
    return by


def parse_initial(text: str, handles: list[str]) -> dict[str, Any]:
    obj = extract_json(text)
    by = _entries(obj, "assessments", handles)
    missing = [h for h in handles if h not in by]
    if missing:
        raise AnswerError("Beurteilung fehlt für " + ", ".join(missing))
    out = {}
    for h in handles:
        a = by[h]
        out[h] = {
            "verdict": _verdict(a.get("verdict")),
            "approach": _text(a.get("approach")),
            "assumptions_used": _strs(a.get("assumptions_used")),
            "steps": _strs(a.get("derivation_steps"), 30),
            "result": _text(a.get("result")),
            "counterexamples": _strs(a.get("counterexamples"), 6),
            "objections": _objections(a.get("objections")),
            "uncertainties": _strs(a.get("uncertainties")),
            "abandoned": [
                {"approach": _text(x.get("approach")), "why_failed": _text(x.get("why_failed"))}
                for x in a.get("abandoned_approaches") or []
                if isinstance(x, dict) and _text(x.get("approach")) and _text(x.get("why_failed"))
            ][:3],
            "refined_statement": _text(a.get("refined_statement")) or None,
        }
        if not out[h]["result"] and not out[h]["approach"]:
            raise AnswerError(f"{h}: Ergebnis und Lösungsansatz fehlen")
    return {"items": out, "open_questions": _strs(obj.get("open_questions"), 2),
            "protocol_critique": _text(obj.get("protocol_critique")) or None}


def parse_revision(text: str, need: dict[str, dict[str, list[str]]]) -> dict[str, Any]:
    """``need``: handle → {"examine": [V-…], "answer": [O-…]} that the engine will require."""
    obj = extract_json(text)
    by = _entries(obj, "revisions", list(need))
    problems, out = [], {}
    for h, req in need.items():
        a = by.get(h)
        if a is None:
            problems.append(f"Revision fehlt für {h}")
            continue
        examined = [e for e in a.get("examined") or [] if isinstance(e, dict)
                    and e.get("review") in req["examine"]
                    and e.get("finding") in vocab.EXAMINATION_FINDINGS and _text(e.get("note"))]
        miss = sorted(set(req["examine"]) - {e["review"] for e in examined})
        if miss:
            problems.append(f"{h}: Prüfung fehlt oder unvollständig für {', '.join(miss)}")
        responses = [r for r in a.get("responses") or [] if isinstance(r, dict)
                     and r.get("objection") in req["answer"]
                     and r.get("stance") in ("rebut", "concede") and _text(r.get("reason"))]
        miss = sorted(set(req["answer"]) - {r["objection"] for r in responses})
        if miss:
            problems.append(f"{h}: Antwort fehlt auf {', '.join(miss)}")
        lists = {k: _strs(a.get(k)) for k in ("weaknesses_sought", "counterarguments_considered",
                                               "common_failure_modes")}
        empty = [k for k, v in lists.items() if not v]
        if empty:
            problems.append(f"{h}: leer: {', '.join(empty)}")
        try:
            verdict = _verdict(a.get("verdict"))
        except AnswerError as exc:
            problems.append(f"{h}: {exc}")
            continue
        out[h] = {
            "verdict": verdict, "rationale": _text(a.get("rationale")),
            "change_reason": _text(a.get("change_reason")) or None,
            "verdict_reason": _text(a.get("verdict_reason")),
            "examined": [{"review": e["review"], "finding": e["finding"],
                          "note": _text(e["note"])} for e in examined],
            **lists, "remaining_objections": _strs(a.get("remaining_objections")),
            "responses": [{"objection": r["objection"], "stance": r["stance"],
                           "reason": _text(r["reason"])} for r in responses] + [
                {"objection": w["objection"], "stance": "withdraw", "reason": _text(w["reason"])}
                for w in a.get("own_objections") or [] if isinstance(w, dict)
                and w.get("objection") in req.get("own", []) and w.get("stance") == "withdraw"
                and _text(w.get("reason"))],
            "new_objections": _objections(a.get("new_objections")),
            "uncertainties": _strs(a.get("uncertainties")),
            "refined_statement": _text(a.get("refined_statement")) or None,
        }
        if not out[h]["verdict_reason"]:
            problems.append(f"{h}: verdict_reason fehlt")
    if problems:
        raise AnswerError("; ".join(problems))
    return {"items": out, "open_questions": _strs(obj.get("open_questions"), 2),
            "protocol_critique": _text(obj.get("protocol_critique")) or None}


def stated_verdicts(text: str, handles: list[str]) -> dict[str, str]:
    """The verdict a model stated per proposition, read from an answer whose *form* is
    incomplete (missing examinations, empty lists, …), for separate documentation only
    (ADR-0008 §5). Read only from valid, unambiguous JSON: duplicate keys or two entries for one
    proposition give nothing, and free text is never searched for verdict words. Since v6 also
    nothing for unknown claim ids or for contradictory verdicts in assessments and revisions."""
    try:
        obj = extract_json(text)
        key = "assessments" if "assessments" in obj else "revisions"
        by = _entries(obj, key, handles)
    except AnswerError:
        return {}
    out = {}
    for h in handles:
        a = by.get(h)
        if isinstance(a, dict):
            v = _text(a.get("verdict")).lower()
            if v in vocab.VERDICTS:
                out[h] = v
    return out
