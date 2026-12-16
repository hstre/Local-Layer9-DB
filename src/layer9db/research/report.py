"""Markdown report of a research run (ADR-0006 §4, phase E). Written for reading on an iPad:
short tables (at most four columns), the details as lists, long texts shortened (the full texts
stay in the journal under the given handles)."""

from __future__ import annotations

from typing import Any

from .models import Budget, family_of

VERDICT_DE = {"support": "gilt", "refute": "gilt nicht", "undecided": "unentschieden",
              "insufficient_evidence": "nicht entscheidbar", None: "—"}
STATUS_DE = {
    "validated": "validiert (Verfahren bestanden)", "cross_model_checked": "modellübergreifend "
    "geprüft, nicht validiert", "provisionally_supported": "vorläufig gestützt",
    "contested": "strittig", "refuted": "widerlegt", "open_insufficient_evidence":
    "offen, Informationen unzureichend", "in_review": "in Prüfung", "unchecked": "ungeprüft",
    "incomplete_review": "unvollständig geprüft (technischer Ausfall)",
    "needs_rereview": "Neuprüfung nötig"}
STATE_DE = {"open": "offen", "sustained": "bestätigt", "withdrawn": "zurückgezogen",
            "dismissed": "verworfen"}


def _short(text: Any, n: int = 280) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _v(r: dict[str, Any] | None) -> str:
    return VERDICT_DE.get(r["verdict"] if r else None, r["verdict"] if r else "—")


def _model(m: str) -> str:
    return f"`{m}`"


def render(result, budget: Budget, *, title: str, evaluation: dict[str, Any] | None = None,
           simulated: bool = False) -> str:
    out: list[str] = [f"# {title}", ""]
    if simulated:
        out += ["> **SIMULIERT** – keine echten Modellantworten, keine Kosten. Der Lauf prüft das "
                "Verfahren, nicht die Urteile.", ""]
    calls = budget.calls
    tok_in = sum(c.prompt_tokens for c in calls)
    tok_out = sum(c.completion_tokens for c in calls)
    out += ["## Kurzfassung", "",
            f"- Start: {result.started}, Laufzeit {result.seconds:.0f} s",
            f"- Kosten: **${budget.spent_usd:.4f}** von höchstens ${budget.cap_usd:.2f} "
            f"({len(calls)} Aufrufe, {tok_in:,} Eingabe- / {tok_out:,} Ausgabetokens)",
            "- Gutachter-Modelle: " + ", ".join(_model(m) for m in result.models
                                                if any(m in c["per_model"]
                                                       for c in result.claims)), ""]
    if result.stopped:
        out += [f"**Abgebrochen:** {result.stopped}", ""]
    out += ["| Aussage | Status | Erst | End |", "|---|---|---|---|"]
    for c in result.claims:
        ini = " / ".join(_v(pm["initial"]) for pm in c["per_model"].values())
        fin = " / ".join(_v(pm["final"]) for pm in c["per_model"].values())
        out.append(f"| {c['label']} | {STATUS_DE.get(c['status'], c['status'])} | {ini} | "
                   f"{fin} |")
    out += ["", "Erst/End: Urteile der Gutachter in der Reihenfolge der Modellliste, vor und "
            "nach dem Anti-Delphi-Verfahren.", ""]

    out += ["## Beteiligte Modelle", ""]
    for m, h in result.models.items():
        role = "Formulierer" if not any(m in c["per_model"] for c in result.claims) else "Gutachter"
        out.append(f"- {_model(m)} – Familie {family_of(m)}, Identität {h}, {role}")
    out += ["", "Unabhängigkeit: **declared** – jeder Aufruf ist ein frischer, zustandsloser "
            "API-Kontext mit denselben Unterlagen; eine technische Zugriffstrennung ist nicht "
            "nachgewiesen.", ""]

    cases: dict[str, list[dict[str, Any]]] = {}
    for c in result.claims:
        cases.setdefault(c["case"], []).append(c)
    for cid, claims in cases.items():
        out += [f"## Fall {cid}", "", f"**Forschungsfrage:** {claims[0]['question']}", ""]
        for c in claims:
            out += _claim(c)

    if result.contributions:
        out += ["## Neue Beiträge (Vorschläge, nicht geprüft)", ""]
        for x in result.contributions:
            out.append(f"- {x['kind']}{' ' + x['handle'] if x['handle'] else ''}"
                       f" von {_model(x['model'])}"
                       f"{' zu ' + x['about'] if x['about'] else ''}: {_short(x['text'], 200)}")
        out.append("")
    if result.problems:
        out += ["## Probleme und nötige Eingriffe", ""]
        out += [f"- {_short(p, 400)}" for p in result.problems]
        out.append("")
    out += _costs(budget)
    if evaluation:
        out += _evaluation(evaluation)
    out += ["## Hinweise zur Einordnung", "",
            "- Der Status ist eine Regelableitung aus dem Verfahren, keine Wahrheitsfeststellung.",
            "- Kein Modell hat seine eigene Aussage begutachtet; Verfeinerungen und neue Fragen "
            "sind nur Vorschläge und in diesem Lauf nicht geprüft.",
            "- Die vollständigen Texte stehen im Journal unter den angegebenen Kennungen.", ""]
    return "\n".join(out)


def _claim(c: dict[str, Any]) -> list[str]:
    out = [f"### {c['label']} ({c['handle']})", "", f"> {c['statement']}", "",
           f"**Status: {STATUS_DE.get(c['status'], c['status'])}**"]
    if c.get("author"):
        out.append(f"(Aussage formuliert von {_model(c['author'])}; dieses Modell hat sie nicht "
                   "begutachtet)")
    out += [f"- {_short(r, 200)}" for r in c["reasons"][:5]]
    initial = [pm["initial"]["verdict"] for pm in c["per_model"].values() if pm["initial"]]
    final = [pm["final"]["verdict"] for pm in c["per_model"].values() if pm["final"]]
    lv = c["levels"].get("INDEPENDENT_DERIVATION", "—")
    out += ["", f"- Übereinstimmung: anfangs {'einig' if len(set(initial)) == 1 else 'uneinig'}"
            f" ({len(initial)} Erstbeiträge), am Ende "
            f"{'einig' if len(set(final)) == 1 else 'uneinig'}",
            f"- Unabhängige Herleitungen: Stufe {lv}"
            + ("; gemeinsame Abhängigkeit festgestellt" if "SHARED_DEPENDENCY" in c["flags"]
               else ""), ""]
    out += ["**Ersturteile und Lösungswege**", ""]
    for m, pm in c["per_model"].items():
        r = pm["initial"]
        if not r:
            out.append(f"- {_model(m)}: kein verwertbarer Erstbeitrag")
            continue
        b = r["body"]
        out.append(f"- {_model(m)} ({r['handle']}): **{_v(r)}** – Ansatz: "
                   f"{_short(b.get('approach'), 200)}. Ergebnis: {_short(b.get('result'), 240)}")
        for u in (b.get("uncertainties") or [])[:2]:
            out.append(f"  - Unsicherheit: {_short(u, 160)}")
    out += ["", "**Gegenseitige Kritik und Meinungsänderungen**", ""]
    for m, pm in c["per_model"].items():
        for r in pm["revisions"]:
            cx = r["body"].get("cross_examination") or {}
            finds = ", ".join(f"{e['review']}: {e['finding']}" for e in cx.get("examined", []))
            line = f"- {_model(m)} ({r['handle']}): {_v(r)}; Befunde {finds or '—'}"
            if r["body"].get("change_reason"):
                line += f". **Änderung:** {_short(r['body']['change_reason'], 220)}"
            out.append(line)
            for f in (cx.get("common_failure_modes") or [])[:1]:
                out.append(f"  - gemeinsame Annahmen/Fehlerquellen: {_short(f, 180)}")
    if c["objections"]:
        out += ["", "**Einwände**", ""]
        for o in c["objections"]:
            out.append(f"- {o['handle']} ({o['kind']}, {o['severity']}, "
                       f"{STATE_DE.get(o['state'], o['state'])}) von {_model(o['raised_by'])}: "
                       f"{_short(o['text'], 220)}")
    out.append("")
    return out


def _costs(budget: Budget) -> list[str]:
    out = ["## Kosten, Laufzeit, Tokens", "", "| Modell | Aufrufe | Tokens ein/aus | USD |",
           "|---|---|---|---|"]
    by: dict[str, list] = {}
    for c in budget.calls:
        by.setdefault(c.model, []).append(c)
    for m, cs in by.items():
        out.append(f"| {_model(m)} | {len(cs)} ({sum(not c.ok for c in cs)} fehlerhaft) | "
                   f"{sum(c.prompt_tokens for c in cs):,}/{sum(c.completion_tokens for c in cs):,}"
                   f" | {sum(c.cost_usd for c in cs):.4f} |")
    limit = [c for c in budget.calls if c.finish_reason == "length"]
    if limit:
        out.append("")
        out.append(f"Ausgabelimit erreicht: {len(limit)} Aufrufe "
                   f"({sum(c.reasoning_tokens for c in limit):,} verdeckte Denk-Tokens darin), "
                   f"Kosten ${sum(c.cost_usd for c in limit):.4f}.")
    secs = sum(c.seconds for c in budget.calls)
    out += ["", f"Summe: ${budget.spent_usd:.4f}; Modellzeit gesamt {secs:.0f} s (Aufrufe "
            "laufen teils parallel).", ""]
    return out


def _evaluation(ev: dict[str, Any]) -> list[str]:
    t = ev["totals"]
    out = ["## Abgleich mit den Referenzlösungen", "",
           "Die Referenzen waren den Modellen bis zum Ende des Laufs nicht zugänglich. Bei "
           f"{t['n']} Aussagen ist das eine Auszählung, keine Fehlerquote.", "",
           "| Aussage | Referenz | Verfahren | Einzelurteile erst → end |", "|---|---|---|---|"]
    for r in ev["rows"]:
        proc = VERDICT_DE.get(r["process_verdict"], "kein Urteil (" + r["status"] + ")")
        mark = "✓" if r["process_ok"] else "✗"
        singles = ", ".join(
            f"{'✓' if x['initial_ok'] else '✗'}→{'✓' if x['final_ok'] else '✗'}"
            for x in r["models"].values())
        out.append(f"| {r['label']} | {VERDICT_DE.get(r['reference'])} | {mark} {proc} | "
                   f"{singles} |")
    out += ["", f"- Verfahren: {t['process']} von {t['n']} richtig, "
            f"{t['process_no_verdict']} ohne Urteil "
            "(strittig, offen oder Runde nicht abgeschlossen)."]
    for m, x in ev["per_model"].items():
        out.append(f"- {_model(m)}: vor Anti-Delphi {x['initial']} von {x['n']}, danach "
                   f"{x['final']} von {x['n']} richtig")
    out += ["", "Referenzbegründungen:", ""]
    out += [f"- {r['label']} ({r['type']}): {r['explanation']}" for r in ev["rows"]]
    out.append("")
    return out
