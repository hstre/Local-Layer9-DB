"""WORK_QUEUE.md: a derived, public Markdown view of the work queue (ADR-0010 E5).

A pure function of the journal (through the cache): no wall clock, no hash of the output
inside it except the journal head it was derived from. It reads only through the shared access
paths (``tasks.list_tasks`` without a reader, ``query.checkability``, ``access.visible_checks``),
so anything embargoed or blind stays out of it. It decides nothing; it answers, per claim:
what is open and why, what has already been done, which methods exist, which task one may take,
what one may see before one's own blind work, and how to submit.
"""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from typing import Any

from . import access, query, tasks

# what a task's taker may look at before their own work (ADR-0003 §2, ADR-0009 §5, ADR-0010 E3)
_VISIBILITY = {
    "BLIND_REVIEW": "only the frozen packet of the round; no other review, no objection",
    "CHECK_REPRODUCTION": "the method and the input; the task pack omits the recorded output "
                          "hash. Blinding is organisational: the journal is public, so do not "
                          "read the earlier output before your own run",
    "INDEPENDENT_DERIVATION": "the claim and its assumptions; not the existing check's method "
                              "or output — another principle is the point. Whoever saw an "
                              "earlier result (author, reproducer, examiner) is excluded "
                              "(ADR-0011)",
    "CHECK_CLASSIFICATION": "everything public; earlier classifications are visible, so write "
                            "your own before reading them if you want an independent one",
    "REVIEW_ROUND": "an offer to the administrator, not a task to take: a human opens the round; "
                    "reviewers then see only the blind packet",
    "SOURCE_CHECK": "everything public; read the cited source itself, not only the extraction",
    "FORMALIZATION_CHECK": "the claim, its assumptions and source passage, and the formal "
                           "statement; judge whether it says the same (scope, assumptions, "
                           "definitions), not whether it is true (ADR-0009 E3, ADR-0011)",
}
_DEFAULT_VIS = "everything public about the claim"


def _cell(s: Any) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def render(conn: sqlite3.Connection, head: str) -> str:
    rows = tasks.list_tasks(conn)
    open_rows = [t for t in rows if t["status"] in ("open", "expired", "stalled")]
    by_claim: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
    for t in open_rows:
        by_claim[t["target_claim"]].append(t)
    counts = Counter(t["task_type"] for t in open_rows)
    blind = access.blind_claims(conn)

    out = [
        "# Arbeitsvorrat (WORK_QUEUE)",
        "",
        "Abgeleitete Ansicht, erzeugt mit `python -m layer9db --home data queue`. Nicht von Hand "
        "bearbeiten: Quelle ist das Journal. Sie entscheidet nichts. Eine Aufgabe ist "
        "Logistik, kein Wissen (ADR-0004 §3).",
        "",
        f"Journal-Kopf: `{head}`",
        "",
        "## Überblick",
        "",
        "| Aufgabentyp | offen |",
        "|---|---|",
    ]
    out += [f"| {k} | {v} |" for k, v in sorted(counts.items())]
    out += [
        "",
        "## So nimmst du eine Aufgabe",
        "",
        "1. Aufgabe ansehen, mit Eingabe und erlaubten Ergebnisoperationen: "
        "`python -m layer9db --home data task show <task_key>`.",
        "2. Übernehmen: `python -m layer9db --home data op task_claim "
        "'{\"task\": \"<task_key>\"}' --actor I-n [--via I-m]`.",
        "3. Arbeiten. Sichtbar ist nur, was in der Spalte „vor eigener Arbeit sichtbar“ steht.",
        "4. Einreichen: `op task_submit` mit `input_hash`, `request_id` und `result` (eine der "
        "`result_ops`). Das Ergebnis ist ein gewöhnlicher Vorschlag, nie eine Governance-"
        "Operation.",
        "",
        "REVIEW_ROUND ist ein Angebot an die Verwaltung: Ein Mensch öffnet die Runde "
        "(`open_review`), mit menschlichen Fachleuten oder einer Modelljury. Keine Aufgabe löst "
        "einen kostenpflichtigen Modellaufruf aus. Mathematische Prüfwege haben Vorrang; eine "
        "ergänzende Begutachtung deckt nur den nicht rechnerisch entscheidbaren Teil.",
        "",
        "Ausgeschlossen sind die Autoren des Claims und bei Prüfaufgaben die Autoren der Aufgabe "
        "(ADR-0005 §1). Eine Prüfung durch dieselbe Identität ist nie unabhängig.",
        "",
    ]
    if blind:
        out += [f"Claims in einer blinden Runde (hier ausgelassen, Informationsstand "
                f"eingefroren): {', '.join(sorted(blind))}.", ""]

    claims = [r["handle"] for r in conn.execute(
        "SELECT handle FROM nodes WHERE type='claim' ORDER BY created_seq")]
    out += ["## Je Claim", ""]
    for h in claims:
        if h in blind:
            continue
        own = by_claim.get(h, [])
        ck = query.checkability(conn, h)
        checks = access.visible_checks(conn, "claim=?", (h,))
        methods = query.methods_testing(conn, h)
        dead = query.dead_ends(conn, h)
        out.append(f"### {h}")
        out.append("")
        routes = ", ".join(f"{r['route']} ({r['reach']})" for r in ck["routes"]) or "–"
        out.append(f"- Prüfwege: {routes}"
                   + ("" if ck["settled"] else " · Klassifikation nicht unabhängig bestätigt"))
        if methods:
            out.append("- Methoden: " + ", ".join(
                f"{m['method']} ({m['kind']}, {m['status']})" for m in methods))
        if checks:
            out.append("- Vorarbeit: " + ", ".join(
                f"{c['handle']} {c['kind']} → {c['result']} ({c['scope']}, {c['author']}"
                + (f", reproduziert {c['reproduces']}" if c["reproduces"] else "") + ")"
                for c in checks))
        if dead:
            out.append("- Gescheiterte Wege (widerlegen nichts): "
                       + ", ".join(d["handle"] for d in dead))
        if own:
            out += ["", "| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | "
                        "task_key |", "|---|---|---|---|---|"]
            for t in own:
                out.append("| " + " | ".join(_cell(x) for x in (
                    t["task_type"], t.get("reason") or t["research_question"],
                    _VISIBILITY.get(t["task_type"], _DEFAULT_VIS),
                    ", ".join(t["excluded_reviewers"]) or "–", t["task_key"])) + " |")
        else:
            out.append("- keine offene Aufgabe")
        out.append("")
    rest = [t for c, ts in by_claim.items() if c not in claims for t in ts]
    if rest:
        out += ["## Aufgaben ohne Claim", "", "| Aufgabe | Grund | task_key |", "|---|---|---|"]
        out += [f"| {t['task_type']} | {_cell(t.get('reason') or t['research_question'])} | "
                f"{t['task_key']} |" for t in rest]
        out.append("")
    return "\n".join(out)
