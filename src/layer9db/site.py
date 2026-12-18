"""The dashboard (ADR-0012 §2.8): a static, self-contained page derived from the journals.

``build`` writes ``index.html`` (data embedded, so it opens from a file on an iPad) and
``data.json`` (fetched again on refresh). The page is a *derived view*, never a source: it is
rebuilt from the main journal and, if given, the activity journal. It is periodic, not real time;
it says when it was generated and that new data needs a new run.

Sections: overview · activity (filters) · document coverage · overclaim monitor · scientific
state. The scientific state reads through ``query`` and ``access`` only and shows the derived
statuses as they are. Public and private views come from ``activity.export``; the scientific
state is the same in both, since the main journal is public and its read paths already hide
sealed and embargoed content.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from . import access, activity, query

SITE_VERSION = 1

#: decision on ADR-0012 §5 question 4: public pages carry only synthetic demonstration data for
#: now. Changing this needs the project lead's explicit release.
PUBLIC_REAL_DATA = False


def science(conn: sqlite3.Connection) -> dict[str, Any]:
    """The scientific state as derived by the engine, through the regular read paths."""
    nodes = conn.execute("SELECT handle, type FROM nodes ORDER BY created_seq").fetchall()
    out: dict[str, list[dict[str, Any]]] = {
        "claims": [], "assumptions": [], "sources": [], "methods": [], "questions": [],
        "failed_paths": [], "branches": []}
    for n in nodes:
        g = query.get(conn, n["handle"])
        if g is None:
            continue
        base = {"handle": g["handle"], "state": g["state"], "text": g["text"]}
        if n["type"] == "claim":
            checks = access.visible_checks(conn, "claim=?", (g["handle"],))
            out["claims"].append({
                **base,
                "epistemic_status": g["epistemic_status"],
                "flags": g["flags"],
                "validation": _validation(conn, g),
                "reasons": g["status_reasons"],
                "scope": g.get("scope"),
                "assumptions": g["assumptions"],
                "lit_status": g["lit_status"],
                "objections": [{"handle": o["handle"], "kind": o["kind"], "state": o["state"]}
                               for o in g["objections"]],
                "checks": [{"handle": c["handle"], "kind": c["kind"], "result": c["result"],
                            "scope": c["scope"], "method": c["method"],
                            "author": c["author"], "reproduces": c["reproduces"]}
                           for c in checks],
                "derivations": sorted({c["method"] for c in checks if not c["reproduces"]}),
                "reproductions": [c["handle"] for c in checks if c["reproduces"]],
                "branch_parent": g.get("branch_parent"),
            })
        elif n["type"] in ("assumption", "source", "method", "question", "branch"):
            key = {"assumption": "assumptions", "source": "sources", "method": "methods",
                   "question": "questions", "branch": "branches"}[n["type"]]
            out[key].append(base)
        elif n["type"] == "attempt" and g.get("result") in ("failure", "inconclusive",
                                                             "partial"):
            out["failed_paths"].append({**base, "result": g.get("result")})
    out["refuted"] = [c for c in out["claims"] if c["epistemic_status"] == "refuted"]
    return out


def _validation(conn: sqlite3.Connection, g: dict[str, Any]) -> Any:
    row = conn.execute("SELECT status_json FROM nodes WHERE handle=?", (g["handle"],)).fetchone()
    return json.loads(row[0] or "{}").get("validation")


def data(main: Any, act: activity.Activity | None, *, view: str, reader: str | None,
         generated_at: str, synthetic: bool) -> dict[str, Any]:
    seq, head = main.journal.head()
    out = {
        "site_version": SITE_VERSION,
        "view": view,
        "synthetic": synthetic,
        "generated_at": generated_at,
        "refresh": "periodisch erzeugt, keine Echtzeit; neue Daten erst nach dem nächsten Lauf",
        "main_journal": {"operations": seq, "head": head[:16]},
        "science": science(main.conn),
        "activity": activity.export(act, view=view, reader=reader) if act else None,
    }
    return out


def build(main: Any, act: activity.Activity | None, out_dir: str | Path, *,
          view: str = "public", reader: str | None = None, generated_at: str,
          synthetic: bool = False) -> Path:
    if view == "public" and reader is not None:
        raise ValueError("the public view has no reader")
    if view == "public" and not synthetic and not PUBLIC_REAL_DATA:
        raise ValueError("public view: only synthetic demonstration data until the project "
                         "lead releases real data (ADR-0012 §7, decision on §5 question 4)")
    d = data(main, act, view=view, reader=reader, generated_at=generated_at,
             synthetic=synthetic)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True)
    (out / "data.json").write_text(text + "\n", encoding="utf-8")
    embedded = text.replace("</", "<\\/")
    (out / "index.html").write_text(PAGE.replace("/*DATA*/null", embedded), encoding="utf-8")
    return out


def demo(work: str | Path, out_dir: str | Path, *, view: str = "public") -> Path:
    """A fully synthetic world, labelled SYNTHETISCH: a main journal with claims, one of them in
    a blind round, and an activity journal with the typical cases (skipped appendix and its
    self-correction, complete work, reused result, aborted session, unobservable reader, and a
    hidden order on the blind claim). Deterministic: the same bytes on every run."""
    from .engine import Layer9

    work = Path(work)
    ticks = iter(range(1, 10_000))

    def clock() -> str:
        n = next(ticks)
        return f"2026-12-17T09:{n // 60:02d}:{n % 60:02d}.000000Z"

    main = Layer9(work / "main", clock=clock)
    sub = main.submit
    human = sub("register_identity", {"kind": "human", "label": "Projektleitung (synthetisch)"},
                actor=None).handle

    def llm(label: str, family: str) -> str:
        return sub("register_identity", {"kind": "llm", "label": label, "model_family": family,
                                         "declared_model": f"{family}-synthetic"},
                   actor=human).handle

    gpt, gem, mis = (llm("Modell A (synthetisch)", "openai"),
                     llm("Modell B (synthetisch)", "google"),
                     llm("Modell C (synthetisch)", "mistral"))
    rev = [llm(f"Gutachter {i} (synthetisch)", f) for i, f in enumerate(("meta", "qwen", "xai"))]
    harness = sub("register_identity", {"kind": "tool", "label": "Harness (synthetisch)"},
                  actor=human).handle
    ci = sub("register_identity", {"kind": "tool", "label": "CI-Runner (synthetisch)"},
             actor=human).handle
    a1 = sub("create", {"type": "assumption", "statement": "Die Fläche ist geschlossen."},
             actor=human).handle
    c1 = sub("claim", {"statement": "Synthetischer Satz: X folgt aus der Annahme.",
                       "category": "MODEL", "modality": "hypothesis", "assumptions": [a1]},
             actor=human).handle
    c2 = sub("claim", {"statement": "Synthetischer Satz in blinder Begutachtung.",
                       "category": "MODEL", "modality": "hypothesis"}, actor=human).handle
    sub("create", {"type": "question", "text": "Gilt X auch ohne die Annahme?"},
        actor=human)
    sub("open_review", {"target": c2, "reviewers": rev}, actor=human)

    act = activity.Activity(work / "activity", main, clock=clock)
    paper = {"rid": "paper", "sha256": "a" * 64}
    old = {"rid": "paper", "sha256": "b" * 64}
    script = {"rid": "count.py", "sha256": "c" * 64}

    def adm(op: str, p: dict[str, Any]) -> str:
        return act.submit(op, p, actor=human).handle

    def obs(op: str, p: dict[str, Any], by: str = harness) -> str:
        return act.submit(op, p, actor=by).handle

    def say(who: str, op: str, p: dict[str, Any]) -> str:
        return act.submit(op, p, actor=who).handle

    adm("register_observer", {"identity": harness, "channels": {
        "requested": "complete", "delivered": "complete", "processed": "partial",
        "executed": "complete", "search": "partial"}})
    adm("register_observer", {"identity": ci, "channels": {"executed": "complete"}})
    obs("register_resource", {**paper, "label": "Synthetisches Paper v2",
                              "public_label": "Synthetisches Paper (v2)", "unit": "page",
                              "size": 30})
    obs("register_resource", {**old, "label": "Synthetisches Paper v1",
                              "public_label": "Synthetisches Paper (v1)", "unit": "page",
                              "size": 28})
    obs("register_resource", {**script, "label": "count.py (synthetisch)",
                              "public_label": "Zählskript", "kind": "script", "unit": "line",
                              "size": 40})
    adm("define_order", {"order": "O-1", "question": "Ist X aus der Annahme herleitbar?",
                         "claims": [c1], "participants": {
                             gpt: "observed_only", gem: "observed_only", mis: "open"}})
    adm("define_scope", {"order": "O-1", "items": [{"resource": paper, "parts": [
        {"name": "Hauptteil", "ranges": [[1, 24]]}, {"name": "Anhang", "ranges": [[25, 30]]}]}]})
    # Modell A: skips the appendix, claims everything, corrects itself
    obs("session_open", {"session": "s-a1", "participant": gpt, "order": "O-1",
                         "complete": ["delivered", "executed", "requested"]})
    obs("requested", {"session": "s-a1", "resource": paper})
    obs("delivered", {"session": "s-a1", "resource": paper, "ranges": [[1, 12]]})
    obs("delivered", {"session": "s-a1", "resource": paper, "ranges": [[10, 24]],
                      "truncated": True})
    obs("session_close", {"session": "s-a1", "count": 3})
    w1 = say(gpt, "work_claim", {"order": "O-1", "items": [{"kind": "complete"}]})
    say(gpt, "correct_claim", {"of": w1, "reason": "Anhang lag nicht im Kontext",
                               "items": [{"kind": "read", "resource": {"rid": "paper"},
                                          "parts": ["Hauptteil"]}]})
    # Modell B: complete work, processed with an output, runs the script
    obs("session_open", {"session": "s-b1", "participant": gem, "order": "O-1",
                         "complete": ["delivered", "executed", "requested"]})
    obs("delivered", {"session": "s-b1", "resource": paper, "ranges": [[1, 30]]})
    obs("processed", {"session": "s-b1", "resource": paper, "ranges": [[1, 30]],
                      "output_sha256": "d" * 64})
    obs("executed", {"session": "s-b1", "script": script, "exit_code": 0,
                     "output_sha256": "e" * 64}, by=harness)
    obs("session_close", {"session": "s-b1", "count": 3})
    say(gem, "work_claim", {"order": "O-1", "items": [
        {"kind": "read", "resource": {"rid": "paper"}, "level": "processed"},
        {"kind": "executed", "script": script, "output_sha256": "e" * 64}]})
    # Modell A again: reuses B's result, claims to have run it; aborts on the old version
    obs("session_open", {"session": "s-a2", "participant": gpt, "order": "O-1",
                         "complete": ["delivered", "executed", "requested"]})
    obs("reused", {"session": "s-a2", "output_sha256": "e" * 64, "from": "s-b1"})
    obs("delivered", {"session": "s-a2", "resource": old, "ranges": [[1, 5]]})
    obs("failed", {"session": "s-a2", "step": "fetch appendix", "error": "timeout",
                   "resource": paper, "ranges": [[25, 30]]})
    obs("aborted", {"session": "s-a2", "reason": "Kontextgrenze", "count": 3})
    say(gpt, "work_claim", {"order": "O-1", "items": [
        {"kind": "executed", "script": script, "output_sha256": "e" * 64}]})
    # Modell C: works outside any observed channel
    say(mis, "work_claim", {"order": "O-1", "items": [
        {"kind": "read", "resource": {"rid": "paper"}}]})
    # a hidden order on the claim under blind review: never in the public view
    adm("define_order", {"order": "O-2", "question": "Begutachtung (blind)", "claims": [c2],
                         "participants": {rev[0]: "observed_only"}})
    obs("session_open", {"session": "s-r1", "participant": rev[0], "order": "O-2"})
    obs("delivered", {"session": "s-r1", "resource": paper, "ranges": [[1, 30]]})
    out = build(main, act, out_dir, view=view, generated_at="2026-12-17T12:00:00Z (Demo)",
                synthetic=True)
    act.close()
    main.close()
    return out


#: the page template (ships as package data); ``/*DATA*/null`` is replaced by the data
PAGE = (Path(__file__).parent / "site_page.html").read_text(encoding="utf-8")
