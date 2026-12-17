"""Efficacy test of the anti-Delphi exchange (ADR-0008).

Research question: does exchanging reasoned, independently formed verdicts improve the quality of
results beyond the effect of a mere second check?

Three conditions per proposition and model, all from the same journaled initial review:
* A — the independent initial verdict (phase B of a research run, blind, fresh context);
* B — an independent self-revision: a fresh context that sees only the model's own initial
  review, no information about any other (``prompts.self_revision``); not journaled as a
  review, kept in the raw record only;
* C — one anti-Delphi pass: own initial review plus the others' reasons and objections under
  neutral handles (``prompts.revision``), journaled as the round's revision.

B and C start from the identical initial review in separate, stateless contexts. Differences
that cannot be avoided (C's prompt is longer, asks for examinations and answers to objections)
are documented in the ADR.

This module has two separate parts. ``EfficacyRun`` / ``raw_record`` run the experiment and
never read a reference. ``evaluate`` compares the raw record with the reference solutions after
the run; it is the only code here that sees them.
"""

from __future__ import annotations

import random
from collections import Counter
from math import comb
from typing import Any

from . import prompts
from .evaluate import STATUS_AS_VERDICT
from .orchestrator import ResearchRun

CONDITIONS = ("A", "B", "C")
DECIDED = ("support", "refute")
UNDECIDED = ("insufficient_evidence", "undecided")
PURPOSE = {"A": "Erstbeitrag", "B": "Selbstrevision", "C": "Anti-Delphi 1"}


class EfficacyRun(ResearchRun):
    """A research run with one anti-Delphi pass (C) and, between the blind phase and the
    disclosure, an independent self-revision of every initial review (B)."""

    def __init__(self, *args: Any, **kw: Any):
        super().__init__(*args, **kw)
        if self.cfg.anti_delphi_passes != 1:
            raise ValueError("the efficacy test compares exactly one revision per condition")
        self.self_revisions: dict[tuple[str, str], dict[str, Any]] = {}

    def phase_self(self, cases: list[dict[str, Any]]) -> None:
        jobs, keys, needs = [], [], []
        for case in cases:
            for m in self.cfg.reviewers:
                mh = self.result.models[m]
                items, need = [], {}
                for it in self._case_items(case):
                    # only the model's own initial review: readable to it in the blind phase
                    mine = self._reviews(it["round"], mh, "reviewer=? AND stage='initial'", (mh,))
                    if not mine:
                        continue
                    items.append({"handle": it["handle"], "label": it["label"],
                                  "statement": it["statement"], "mine": mine[0]})
                    need[it["handle"]] = {"examine": [], "answer": [], "own": []}
                if not items:
                    continue
                jobs.append((m, prompts.self_revision(case, items), self.cfg.max_tokens_revision,
                             f"{case['id']} {PURPOSE['B']}",
                             lambda t, nd=need: prompts.parse_revision(t, nd),
                             {"parser": "revision", "need": need}))
                keys.append((case["id"], m))
                needs.append(items)
        answers = self._parallel(jobs)
        self._note_errors([f"{c} {m} {PURPOSE['B']}" for c, m in keys], answers,
                          [{"case": c, "model": m, "purpose": PURPOSE["B"]} for c, m in keys])
        for (_cid, m), items, (parsed, _) in zip(keys, needs, answers, strict=True):
            if parsed is None:
                continue
            for item in items:
                r = parsed["items"][item["handle"]]
                self.self_revisions[(item["handle"], m)] = {
                    "verdict": r["verdict"], "change_reason": r["change_reason"],
                    "verdict_reason": r["verdict_reason"]}

    def run(self, cases: list[dict[str, Any]]):
        import time
        t0 = time.monotonic()
        self.phase_a(cases)
        if not self.result.stopped:
            self.phase_b(cases)
        if not self.result.stopped:
            self.phase_self(cases)
        self.phase_c(cases)
        self.contributions()
        self.phase_d()
        self.result.seconds = time.monotonic() - t0
        return self.result


def _parsed(run: EfficacyRun, case: str, model: str, stage: str, handle: str) -> str | None:
    out = run.outputs.get((case, model, stage))
    item = (out or {}).get("items", {}).get(handle)
    return item["verdict"] if item else None


def _stated_after_format_error(run: EfficacyRun) -> dict[tuple[str, str, str], str]:
    """(handle, model, condition) → the verdict stated in an answer that failed only on form,
    taken from the last stored attempt of that call (ADR-0008 §5)."""
    from .reparse import handles_of
    last: dict[tuple[str, str], dict[str, Any]] = {}
    for e in run.result.responses:
        k = (e["purpose"], e["model"])
        if k not in last or e["attempt"] > last[k]["attempt"]:
            last[k] = e
    cond = {v: k for k, v in PURPOSE.items()}
    out = {}
    for (purpose, model), e in last.items():
        k = next((c for p, c in cond.items() if purpose.endswith(p)), None)
        if k is None or e["parse_error"] is None:
            continue
        for h, v in prompts.stated_verdicts(e["text"], handles_of(e["parser"])).items():
            out[(h, model, k)] = v
    return out


def raw_record(run: EfficacyRun, budget, *, case_set: str, run_id: str,
               config: dict[str, Any]) -> dict[str, Any]:
    """Everything the evaluation needs, without any reference.

    Per proposition and model:
    * ``A``, ``B``, ``C`` — the scientific verdict as the model stated it in a parseable answer
      (None = no usable answer). This is what the comparison of conditions uses, so that a
      formal refusal by the engine (which only C and A pass through) does not bias it;
    * ``A_journal``, ``C_journal`` — the verdict the engine accepted into the journal;
    * ``others_A`` — the journaled initial verdicts of the others, i.e. what C was shown;
    * ``A_stated``, ``B_stated``, ``C_stated`` — as A/B/C, plus the verdict stated in an answer
      that failed only on form (valid, unambiguous JSON with a verdict, but missing required
      parts). Documented separately and used only in the pre-registered sensitivity analysis.
    ``reliability`` counts every contribution expected, answered, journaled and missing, by
    model, condition and cause (ADR-0008 §5)."""
    stated = _stated_after_format_error(run)
    rows = []
    for c in run.result.claims:
        per = {}
        for m, pm in c["per_model"].items():
            revs = pm["revisions"]
            per[m] = {"A": _parsed(run, c["case"], m, "initial", c["handle"]),
                      "B": (run.self_revisions.get((c["handle"], m)) or {}).get("verdict"),
                      "C": _parsed(run, c["case"], m, "revision1", c["handle"]),
                      "A_journal": pm["initial"]["verdict"] if pm["initial"] else None,
                      "C_journal": revs[-1]["verdict"] if revs else None}
            for k in CONDITIONS:
                per[m][f"{k}_stated"] = per[m][k] or stated.get((c["handle"], m, k))
        for m in per:
            per[m]["others_A"] = sorted(v["A_journal"] for mm, v in per.items()
                                        if mm != m and v["A_journal"])
        rows.append({"label": c["label"], "case": c["case"], "handle": c["handle"],
                     "status": c["status"], "flags": c["flags"], "phase": c["phase"],
                     "models": per})
    usage = {}
    for k, purpose in PURPOSE.items():
        calls = [x for x in budget.calls if purpose in x.purpose]
        usage[k] = {"calls": len(calls), "failed": sum(not x.ok for x in calls),
                    "prompt_tokens": sum(x.prompt_tokens for x in calls),
                    "completion_tokens": sum(x.completion_tokens for x in calls),
                    "reasoning_tokens": sum(x.reasoning_tokens for x in calls),
                    "cost_usd": sum(x.cost_usd for x in calls)}
    return {"experiment": "efficacy", "case_set": case_set, "run_id": run_id,
            "mode": run.result.mode, "models": list(run.cfg.reviewers), "config": config,
            "stopped": run.result.stopped, "problems": run.result.problems,
            "failures": run.result.failures, "spent_usd": budget.spent_usd,
            "budget": {"cap_usd": budget.cap_usd,
                       "reservation_exceeded": getattr(budget, "exceeded", [])},
            "usage": usage, "rows": rows,
            "calls": [{"model": x.model, "purpose": x.purpose, "ok": x.ok, "error": x.error,
                       "finish_reason": x.finish_reason, "attempts": x.attempts,
                       "prompt_tokens": x.prompt_tokens, "completion_tokens": x.completion_tokens,
                       "reasoning_tokens": x.reasoning_tokens, "cost_usd": x.cost_usd,
                       "provider": x.provider}
                      for x in sorted(budget.calls, key=lambda x: (x.purpose, x.model,
                                                                   x.attempts, not x.ok,
                                                                   x.provider or ""))],
            "reliability": reliability(rows, run.result.failures, list(run.cfg.reviewers))}


def reliability(rows: list[dict[str, Any]], failures: list[dict[str, Any]],
                models: list[str]) -> dict[str, Any]:
    """Procedure reliability, independent of any reference: for every model and condition the
    contributions expected (one per proposition), answered (parseable), journaled (A, C) and
    missing, each missing or refused one with its cause. A failed call is a case-level event; it
    is attributed to every proposition of that case."""
    cond_of = {PURPOSE["A"]: "A", PURPOSE["B"]: "B", PURPOSE["C"]: "C"}
    by_case: dict[tuple, list[dict[str, Any]]] = {}
    for f in failures:
        k = cond_of.get(f.get("purpose"))
        if k:
            by_case.setdefault((f["case"], f["model"], k), []).append(f)
    out: dict[str, dict[str, Any]] = {}
    for m in models:
        out[m] = {}
        for k in CONDITIONS:
            ctr: Counter = Counter()
            for r in rows:
                x = r["models"].get(m) or {}
                ctr["expected"] += 1
                answered = x.get(k) is not None
                ctr["answered"] += answered
                journaled = None
                if k in ("A", "C"):
                    journaled = x.get(f"{k}_journal") is not None
                    ctr["journaled"] += journaled
                if answered and journaled is not False:
                    continue
                fs = [f for f in by_case.get((r["case"], m, k), [])
                      if f.get("label") in (None, r["label"])]
                if answered:
                    # the model answered, the engine refused it: the verdict is kept in A/C
                    causes = [f["cause"] for f in fs if f["cause"] in ("engine_rejected",
                                                                       "no_task")]
                    ctr["refused_but_answered"] += 1
                else:
                    causes = [f["cause"] for f in fs if f.get("label") is None]
                    if x.get(f"{k}_stated") is not None:
                        ctr["stated_despite_format_error"] += 1
                    if not causes and k != "A" and x.get("A_journal") is None:
                        causes = ["not_requested_initial_missing"]
                for c in causes or ["unexplained"]:
                    ctr[f"cause:{c}"] += 1
            out[m][k] = dict(ctr)
    rounds = Counter(r["status"] for r in rows)
    return {"by_model": out, "statuses": dict(rounds),
            "rounds_not_closed": sum(r["phase"] != "closed" for r in rows),
            "failure_count": len(failures)}


# ── evaluation (after the run; the only place that reads references) ────────────────────────

def _ok(v: str | None, accept: set[str]) -> bool:
    return v is not None and v in accept


def _unanimous(vs: list[str | None]) -> str | None:
    vs = [v for v in vs if v]
    return vs[0] if vs and len(set(vs)) == 1 else None


def sign_test(pos: int, neg: int) -> float:
    """Exact two-sided sign test (ties dropped)."""
    n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def cluster_bootstrap(diffs: list[float], *, reps: int = 10000, seed: int = 8
                      ) -> tuple[float, float]:
    """95 % percentile interval of the mean per-proposition difference; propositions are the
    resampling unit, so the verdicts of several models on one task stay together."""
    if not diffs:
        return (float("nan"), float("nan"))
    rnd = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(rnd.choice(diffs) for _ in range(n)) / n for _ in range(reps))
    return means[int(0.025 * reps)], means[int(0.975 * reps) - 1]


def paired(rows: list[dict[str, Any]], models: list[str], refs: dict[str, dict[str, Any]],
           x: str, y: str) -> dict[str, Any]:
    """Per proposition: share of right verdicts under key ``x`` minus under key ``y``, over the
    models with a verdict under both; bootstrap over propositions and sign test."""
    diffs = []
    for r in rows:
        if r["label"] not in refs:
            continue
        acc = set(refs[r["label"]]["accept"])
        both = [m for m in models if (r["models"].get(m) or {}).get(x) is not None
                and r["models"][m].get(y) is not None]
        if both:
            diffs.append(sum(_ok(r["models"][m][x], acc) - _ok(r["models"][m][y], acc)
                             for m in both) / len(both))
    pos, neg = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    return {"n_props": len(diffs), "mean_diff": sum(diffs) / len(diffs) if diffs else None,
            "ci95": cluster_bootstrap(diffs), "x_better": pos, "y_better": neg,
            "ties": len(diffs) - pos - neg, "sign_test_p": sign_test(pos, neg)}


def evaluate(raw: dict[str, Any], refs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    models = raw["models"]
    rows = [r for r in raw["rows"] if r["label"] in refs]
    cond: dict[str, Counter] = {k: Counter() for k in CONDITIONS}
    per_model = {m: {k: Counter() for k in CONDITIONS} for m in models}
    by_category: dict[str, dict[str, Counter]] = {}
    conform = {k: Counter() for k in ("B", "C")}
    proc = {k: Counter() for k in ("A", "B", "C", "C_db")}
    pairs: list[float] = []
    pairs_ab: list[float] = []
    detail = []
    for r in rows:
        ref = refs[r["label"]]
        acc = set(ref["accept"])
        category = ref.get("category") or ref.get("type", "?")
        cat = by_category.setdefault(category, {k: Counter() for k in CONDITIONS})
        all_wrong = {}
        for k in CONDITIONS:
            vs = [r["models"][m][k] for m in models if m in r["models"]]
            for m in models:
                v = r["models"].get(m, {}).get(k)
                for ctr in (cond[k], per_model[m][k], cat[k]):
                    ctr["n"] += 1
                    if v is None:
                        ctr["missing"] += 1
                        continue
                    ctr["answered"] += 1
                    ok = v in acc
                    ctr["correct" if ok else "wrong"] += 1
                    if ref["verdict"] in UNDECIDED and v in UNDECIDED:
                        ctr["undecidable_detected"] += 1
                    if v == "refute" and "refute" not in acc:
                        ctr["unjustified_refutation"] += 1
                    if v == "support" and "support" not in acc:
                        ctr["unjustified_confirmation"] += 1
                    if k != "A":
                        a = r["models"][m]["A"]
                        if a is not None and not _ok(a, acc) and ok:
                            ctr["corrections"] += 1
                        if _ok(a, acc) and not ok:
                            ctr["deteriorations"] += 1
                        if a is not None and a != v:
                            ctr["changed"] += 1
            present = [v for v in vs if v is not None]
            all_wrong[k] = bool(present) and len(present) == len(models) and not any(
                v in acc for v in present)
            cond[k]["joint_error_props"] += all_wrong[k]
            proc[k]["n"] += 1
            u = _unanimous(vs) if len(present) == len(models) else None
            proc[k]["verdict"] += u is not None
            proc[k]["correct"] += _ok(u, acc)
            proc[k]["wrong"] += u is not None and u not in acc
        pv = STATUS_AS_VERDICT.get(r["status"])
        proc["C_db"]["n"] += 1
        proc["C_db"]["verdict"] += pv is not None
        proc["C_db"]["correct"] += _ok(pv, acc)
        proc["C_db"]["wrong"] += pv is not None and pv not in acc
        # conformity and error adoption: B is the control (it never saw the others)
        for k in ("B", "C"):
            for m in models:
                x = r["models"].get(m)
                if not x or x["A"] is None or x[k] is None or x[k] == x["A"]:
                    continue
                others = Counter(x["others_A"])
                top = others.most_common(1)[0][0] if others else None
                conform[k]["changes"] += 1
                conform[k]["toward_others_plurality"] += x[k] == top
                conform[k]["to_a_verdict_of_others"] += x[k] in others
                if _ok(x["A"], acc) and not _ok(x[k], acc):
                    conform[k]["right_to_wrong"] += 1
                    conform[k]["right_to_wrong_adopted"] += x[k] in others
                if x["A"] in UNDECIDED and x[k] in DECIDED and not _ok(x[k], acc):
                    conform[k]["unfounded_certainty"] += 1
        # paired per proposition: mean over models with both conditions present
        both = [m for m in models if r["models"].get(m, {}).get("B") is not None
                and r["models"][m].get("C") is not None]
        if both:
            pairs.append(sum(_ok(r["models"][m]["C"], acc) - _ok(r["models"][m]["B"], acc)
                             for m in both) / len(both))
        ab = [m for m in models if r["models"].get(m, {}).get("A") is not None
              and r["models"][m].get("B") is not None]
        if ab:
            pairs_ab.append(sum(_ok(r["models"][m]["B"], acc) - _ok(r["models"][m]["A"], acc)
                                for m in ab) / len(ab))
        detail.append({"label": r["label"], "category": category,
                       "reference": ref["verdict"], "status": r["status"],
                       "verdicts": {m: {k: r["models"].get(m, {}).get(k) for k in CONDITIONS}
                                    for m in models},
                       "joint_error": all_wrong})
    pos = sum(d > 0 for d in pairs)
    neg = sum(d < 0 for d in pairs)
    paired_cb = {"n_props": len(pairs), "mean_diff": sum(pairs) / len(pairs) if pairs else None,
              "ci95": cluster_bootstrap(pairs), "c_better": pos, "b_better": neg,
              "ties": len(pairs) - pos - neg, "sign_test_p": sign_test(pos, neg)}
    pos2 = sum(d > 0 for d in pairs_ab)
    neg2 = sum(d < 0 for d in pairs_ab)
    paired_ab = {"n_props": len(pairs_ab),
                 "mean_diff": sum(pairs_ab) / len(pairs_ab) if pairs_ab else None,
                 "ci95": cluster_bootstrap(pairs_ab), "b_better": pos2, "a_better": neg2,
                 "ties": len(pairs_ab) - pos2 - neg2, "sign_test_p": sign_test(pos2, neg2)}
    return {"conditions": {k: dict(v) for k, v in cond.items()},
            "per_model": {m: {k: dict(v) for k, v in d.items()} for m, d in per_model.items()},
            "by_category": {c: {k: dict(v) for k, v in d.items()} for c, d in by_category.items()},
            "procedure": {k: dict(v) for k, v in proc.items()},
            "conformity": {k: dict(v) for k, v in conform.items()},
            "paired_c_minus_b": paired_cb, "paired_b_minus_a": paired_ab,
            # pre-registered sensitivity analysis: verdicts stated despite a format error count
            "sensitivity_stated_c_minus_b": paired(rows, models, refs, "C_stated", "B_stated"),
            "rows": detail}


# ── report ─────────────────────────────────────────────────────────────────────────────────

def _pct(a: int, n: int) -> str:
    return f"{a} ({100 * a / n:.0f} %)" if n else "–"


def render(raw: dict[str, Any], ev: dict[str, Any] | None, *, simulated: bool) -> str:
    out = [f"# Wirksamkeitstest {raw['run_id']} ({raw['case_set']})", ""]
    if simulated:
        out += ["> **Simulation.** Die Urteile sind synthetisch (aus einem Hash von Fall und "
                "Modell erzeugt, nicht aus den Referenzen). Die Zahlen unten zeigen nur, dass "
                "Verfahren und Auswertung funktionieren; sie sagen nichts über Modelle oder über "
                "die Wirksamkeit des Austauschs.", ""]
    out += [f"Modelle: {', '.join(f'`{m}`' for m in raw['models'])}  ",
            f"Kosten: ${raw['spent_usd']:.4f}" + (f"  \nAbgebrochen: {raw['stopped']}"
                                                  if raw["stopped"] else ""), "",
            "## Aufwand je Bedingung", "",
            "| Bedingung | Aufrufe | fehlgeschlagen | Tokens ein | Tokens aus (davon Reasoning)"
            " | Kosten |", "|---|---|---|---|---|---|"]
    for k in CONDITIONS:
        u = raw["usage"][k]
        out.append(f"| {k} | {u['calls']} | {u['failed']} | {u['prompt_tokens']:,} | "
                   f"{u['completion_tokens']:,} ({u['reasoning_tokens']:,}) | "
                   f"${u['cost_usd']:.4f} |")
    out += ["", "# Teil I — Verfahrenszuverlässigkeit", "",
            "Unabhängig von Referenzen: Was wurde geliefert, was fehlt, warum. Technische "
            "Ausfälle, Formatfehler, Ablehnungen durch die Engine und wissenschaftliche Urteile "
            "werden getrennt gezählt."]
    out += reliability_md(raw)
    out += ["", "# Teil II — Erkenntnisqualität", "",
            "Abgleich der Urteile mit den Referenzen (erst nach dem Lauf gelesen)."]
    if ev is None:
        out += ["", "Keine Referenzen angegeben: keine Auswertung.", ""]
        return "\n".join(out)
    out += ["", "## Einzelurteile der Modelle je Bedingung", "",
            "Grundgesamtheit: Aussage × Modell. Gewertet wird das Urteil, das das Modell in einer "
            "lesbaren Antwort angegeben hat, auch wenn die Engine den Beitrag formal abgelehnt "
            "hat (so wirkt eine Ablehnung, die nur A und C treffen kann, nicht verzerrend). "
            "Diese Urteile werden nicht zusammengefasst; die Statusableitung der DB steht "
            "getrennt darunter.", "",
            "| Bedingung | n | ohne Beitrag | richtig | falsch | unentscheidbar erkannt | "
            "unberechtigt widerlegt | unberechtigt bestätigt | geändert | Korrekturen | "
            "Verschlechterungen | gemeinsamer Fehler aller Modelle (Aussagen) |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in CONDITIONS:
        c = Counter(ev["conditions"][k])
        n = c["n"]
        out.append(f"| {k} | {n} | {c['missing']} | {_pct(c['correct'], n)} | "
                   f"{_pct(c['wrong'], n)} | {c['undecidable_detected']} | "
                   f"{c['unjustified_refutation']} | {c['unjustified_confirmation']} | "
                   f"{c['changed'] if k != 'A' else '–'} | "
                   f"{c['corrections'] if k != 'A' else '–'} | "
                   f"{c['deteriorations'] if k != 'A' else '–'} | {c['joint_error_props']} |")
    p = ev["paired_c_minus_b"]
    q = ev["paired_b_minus_a"]
    z = ev["sensitivity_stated_c_minus_b"]

    def fmt(x):
        return "–" if x is None else f"{x:+.3f}"

    out += ["", "## Gepaarter Vergleich (Hauptfrage: C gegen B)", "",
            "Je Aussage: Anteil richtiger Modellurteile in C minus in B (nur Modelle mit Beitrag "
            "in beiden Bedingungen). Die Aussage ist die Einheit; Bootstrap über Aussagen "
            "(10 000 Wiederholungen, fester Startwert), exakter Vorzeichentest über Aussagen.", "",
            "| Vergleich | Aussagen | mittlere Differenz | 95-%-Intervall | besser / schlechter "
            "/ gleich | Vorzeichentest p |", "|---|---|---|---|---|---|",
            f"| C − B | {p['n_props']} | {fmt(p['mean_diff'])} | [{p['ci95'][0]:+.3f}, "
            f"{p['ci95'][1]:+.3f}] | {p['c_better']} / {p['b_better']} / {p['ties']} | "
            f"{p['sign_test_p']:.3f} |",
            f"| B − A (bloße zweite Prüfung) | {q['n_props']} | {fmt(q['mean_diff'])} | "
            f"[{q['ci95'][0]:+.3f}, {q['ci95'][1]:+.3f}] | {q['b_better']} / {q['a_better']} / "
            f"{q['ties']} | {q['sign_test_p']:.3f} |",
            f"| Sensitivität: C − B mit Urteilen trotz Formfehler | {z['n_props']} | "
            f"{fmt(z['mean_diff'])} | [{z['ci95'][0]:+.3f}, {z['ci95'][1]:+.3f}] | "
            f"{z['x_better']} / {z['y_better']} / {z['ties']} | {z['sign_test_p']:.3f} |", "",
            "Hauptergebnis ist die erste Zeile. Die Sensitivitätszeile zeigt, ob Formfehler "
            "(vor allem in C, das mehr Pflichtfelder hat) das Ergebnis tragen.", "",
            "Ein Intervall, das 0 enthält, zeigt keinen nachweisbaren Unterschied. Bei 35 Aufgaben "
            "sind nur große Effekte erkennbar; ein fehlender Nachweis ist kein Nachweis der "
            "Gleichwertigkeit.", "",
            "## Konformität und Fehlerübernahme", "",
            "B ist die Kontrolle: B hat die anderen Urteile nie gesehen. Was in B ebenso häufig "
            "vorkommt, ist kein Effekt des Austauschs.", "",
            "| | B | C |", "|---|---|---|"]
    cb, cc = Counter(ev["conformity"]["B"]), Counter(ev["conformity"]["C"])
    for key, label in (("changes", "Urteilsänderungen"),
                       ("toward_others_plurality", "… hin zur Mehrheit der anderen (A)"),
                       ("to_a_verdict_of_others", "… zu einem Urteil, das ein anderes Modell "
                                                  "in A hatte"),
                       ("right_to_wrong", "richtig → falsch"),
                       ("right_to_wrong_adopted", "… davon zu einem Urteil eines anderen "
                                                  "(Fehlerübernahme)"),
                       ("unfounded_certainty", "unentschieden → entschieden und falsch "
                                               "(unbegründete Sicherheit)")):
        out.append(f"| {label} | {cb[key]} | {cc[key]} |")
    out += ["", "## Verfahrensebene (getrennt von den Einzelurteilen)", "",
            "A und B: einstimmiges Urteil aller Modelle, sonst kein Urteil (naive Zusammenfassung "
            "zum Vergleich). C_db: der von `rules.derive` abgeleitete Status der Runde "
            "(Statuslogik 2); strittig, offen oder unvollständig heißt kein Urteil.", "",
            "| | Aussagen | mit Urteil | richtig | falsch |", "|---|---|---|---|---|"]
    for k in ("A", "B", "C", "C_db"):
        c = Counter(ev["procedure"][k])
        out.append(f"| {k} | {c['n']} | {c['verdict']} | {c['correct']} | {c['wrong']} |")
    out += ["", "## Je Modell (richtig / falsch / ohne Beitrag)", "",
            "| Modell | A | B | C |", "|---|---|---|---|"]
    for m, d in ev["per_model"].items():
        cells = [f"{d[k].get('correct', 0)} / {d[k].get('wrong', 0)} / {d[k].get('missing', 0)}"
                 for k in CONDITIONS]
        out.append(f"| `{m}` | " + " | ".join(cells) + " |")
    out += ["", "## Je Kategorie (richtig A / B / C, von n)", "",
            "| Kategorie | n | A | B | C |", "|---|---|---|---|---|"]
    for cat, d in sorted(ev["by_category"].items()):
        out.append(f"| {cat} | {d['A'].get('n', 0)} | {d['A'].get('correct', 0)} | "
                   f"{d['B'].get('correct', 0)} | {d['C'].get('correct', 0)} |")
    short = {"support": "S", "refute": "R", "insufficient_evidence": "I", "undecided": "U",
             None: "–"}
    out += ["", "## Alle Aussagen", "",
            "S = support, R = refute, I = insufficient_evidence, U = undecided, – = kein "
            "Beitrag; je Modell A→B / A→C.", "",
            "| Aussage | Kategorie | Referenz | Status (C) | " + " | ".join(
                f"`{m.split('/')[-1]}`" for m in raw["models"]) + " |",
            "|---|---|---|---|" + "---|" * len(raw["models"])]
    for d in ev["rows"]:
        cells = []
        for m in raw["models"]:
            v = d["verdicts"][m]
            cells.append(f"{short[v['A']]}→{short[v['B']]} / {short[v['A']]}→{short[v['C']]}")
        out.append(f"| {d['label']} | {d['category']} | {short[d['reference']]} | {d['status']} "
                   "| " + " | ".join(cells) + " |")
    if raw["problems"]:
        out += ["", "## Probleme und fehlende Beiträge", ""]
        out += [f"- {x}" for x in raw["problems"]]
    out.append("")
    return "\n".join(out)


CAUSE_DE = {
    "budget": "Budgetgrenze", "content_filter": "Inhaltsfilter des Anbieters",
    "output_limit": "Ausgabegrenze erreicht", "http_error": "HTTP-Fehler",
    "network": "Netzwerk/Zeitüberschreitung", "technical_other": "sonstiger technischer Fehler",
    "unusable_answer": "unbrauchbare Antwort (auch nach Korrektur)",
    "engine_rejected": "von der Engine abgelehnt", "no_task": "keine offene Aufgabe",
    "not_requested_initial_missing": "nicht angefragt (Erstgutachten fehlt)",
    "unexplained": "ungeklärt",
}


CLASSES = ("technical", "format", "engine", "consequential")
CAUSE_CLASS = {
    "budget": "technical", "content_filter": "technical", "output_limit": "technical",
    "http_error": "technical", "network": "technical", "technical_other": "technical",
    "unusable_answer": "format", "engine_rejected": "engine", "no_task": "engine",
    "not_requested_initial_missing": "consequential", "unexplained": "consequential",
}


def reliability_md(raw: dict[str, Any]) -> list[str]:
    rel = raw["reliability"]
    out = ["", "## Verfahrenszuverlässigkeit (alle Beiträge, ohne Referenzen)", "",
           "Je Modell und Bedingung: erwartete Beiträge (einer je Aussage), lesbar beantwortet, "
           "ins Journal übernommen (nur A und C), von der Engine abgelehnt trotz lesbarer "
           "Antwort. Diese Auswertung ist unabhängig vom gepaarten Vergleich und schließt alle "
           "fehlenden und abgelehnten Beiträge ein.", "",
           "| Modell | Bedingung | erwartet | beantwortet | journalisiert | abgelehnt trotz "
           "Antwort | Ursachen |", "|---|---|---|---|---|---|---|"]
    for m, d in rel["by_model"].items():
        for k in CONDITIONS:
            c = d[k]
            causes = ", ".join(f"{CAUSE_DE.get(key[6:], key[6:])}: {n}"
                               for key, n in sorted(c.items()) if key.startswith("cause:"))
            jr = c.get("journaled", 0) if k != "B" else "–"
            out.append(f"| `{m}` | {k} | {c['expected']} | {c.get('answered', 0)} | {jr} | "
                       f"{c.get('refused_but_answered', 0)} | {causes or '–'} |")
    out += ["", "Nach Klasse (Beiträge):", "",
            "| Modell | Bedingung | technischer Ausfall | Formatfehler | davon Urteil trotzdem "
            "lesbar | Ablehnung durch die Engine | Folgeausfall |", "|---|---|---|---|---|---|---|"]
    for m, d in rel["by_model"].items():
        for k in CONDITIONS:
            c = d[k]
            n = {cl: sum(v for key, v in c.items() if key.startswith("cause:")
                         and CAUSE_CLASS.get(key[6:]) == cl) for cl in CLASSES}
            out.append(f"| `{m}` | {k} | {n['technical']} | {n['format']} | "
                       f"{c.get('stated_despite_format_error', 0)} | {n['engine']} | "
                       f"{n['consequential']} |")
    st = ", ".join(f"{k}: {v}" for k, v in sorted(rel["statuses"].items()))
    out += ["", f"Abgeleitete Status: {st}. Runden nicht regulär abgeschlossen: "
            f"{rel['rounds_not_closed']}.", ""]
    diff = [(r["label"], m, x["A"], x["A_journal"], x["C"], x["C_journal"])
            for r in raw["rows"] for m, x in r["models"].items()
            if (x["A"] != x["A_journal"]) or (x["C"] != x["C_journal"])]
    if diff:
        out += ["Gelesenes und journalisiertes Urteil weichen ab (Ablehnung oder fehlender "
                "Beitrag):", "", "| Aussage | Modell | A gelesen | A Journal | C gelesen | "
                "C Journal |", "|---|---|---|---|---|---|"]
        out += [f"| {a} | `{b}` | {c or '–'} | {d or '–'} | {e or '–'} | {f or '–'} |"
                for a, b, c, d, e, f in diff]
        out.append("")
    ex = raw.get("budget", {}).get("reservation_exceeded") or []
    out += [f"Budget: Grenze ${raw.get('budget', {}).get('cap_usd', 0):.2f}; Aufrufe, deren "
            f"tatsächliche Kosten die Reservierung überstiegen: {len(ex)}.", ""]
    return out
