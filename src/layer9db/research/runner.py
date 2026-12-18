"""Command line for research runs (ADR-0006): ``python -m layer9db.research MODE …``

Modes:
* ``estimate`` — current listed prices (public, no key) and a cost estimate; no model call;
* ``simulate`` — the complete run with simulated answers; no network, no cost;
* ``run`` — real models via OpenRouter, hard budget cap; needs ``OPENROUTER_API_KEY``.

The run writes into a Layer-9 node (``--home``) and a Markdown report (``--report``). The
reference file, if given, is read only after the run has finished.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from ..activity import ActivityError, ensure_private_location
from ..engine import Layer9
from . import efficacy, evaluate, observer, prompts, reparse, report, simulate
from .models import (
    RESERVE_CHARS_PER_TOKEN,
    RESERVE_OUTPUT_FACTOR,
    Budget,
    BudgetExceeded,
    ModelError,
    OpenRouterClient,
    SimulatedClient,
    fetch_prices,
)
from .observer import ObservingClient
from .orchestrator import ResearchRun, RunConfig

DEFAULT_CONFIG = Path("research/config.json")


def load_config(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_cases(path: Path | None, question: str | None) -> tuple[str, list[dict[str, Any]]]:
    if question:
        return "frage", [{"id": "F1", "question": question.strip()}]
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["case_set"], data["cases"]


def estimate(cases: list[dict[str, Any]], cfg: RunConfig,
             prices: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Worst case: every call uses its full ``max_tokens``, two anti-Delphi passes, and every
    call needs its one repair request. Expected: one pass and a half, no repairs, about 1,500
    output tokens per call and the other reviews (≈ 1,200 tokens each) in revision prompts."""
    rows = []
    worst = expected = 0.0
    n_calls = 0
    for m in cfg.reviewers:
        pin, pout = prices[m]
        w = e = 0.0
        for case in cases:
            props = [{"handle": f"C-{i}", "label": p["id"], "statement": p["statement"],
                      "assumptions": p.get("assumptions") or [], "scope": p.get("scope")}
                     for i, p in enumerate(case.get("propositions") or [{"id": "?",
                                                                          "statement": ""}])]
            chars = sum(len(x["content"]) for x in prompts.initial(case, props, []))
            k = len(props)
            rev_chars = chars + k * 2 * 1200 * 3.0 * 2
            w += 2 * (chars / 3.0 * pin + cfg.max_tokens_initial * pout)
            w += 2 * cfg.anti_delphi_passes * (rev_chars / 3.0 * pin
                                               + cfg.max_tokens_revision * pout)
            e += chars / 3.0 * pin + 1500 * pout
            e += 1.5 * (rev_chars / 3.0 * pin + 1500 * pout)
            n_calls += 1 + cfg.anti_delphi_passes
        rows.append({"model": m, "price_in_per_M": pin * 1e6, "price_out_per_M": pout * 1e6,
                     "worst_usd": w, "expected_usd": e})
        worst += w
        expected += e
    return {"rows": rows, "worst_usd": worst, "expected_usd": expected,
            "calls_without_repairs": n_calls}


def estimate_md(est: dict[str, Any], cap: float) -> str:
    out = ["# Kostenschätzung Forschungsdurchlauf", "",
           f"Budgetgrenze: ${cap:.2f} (harter Abbruch vor jedem Aufruf, der sie überschreiten "
           "könnte).", "",
           "| Modell | Preis ein/aus je 1 Mio. Tokens | erwartet | schlimmstenfalls |",
           "|---|---|---|---|"]
    for r in est["rows"]:
        out.append(f"| `{r['model']}` | ${r['price_in_per_M']:.2f} / ${r['price_out_per_M']:.2f}"
                   f" | ${r['expected_usd']:.4f} | ${r['worst_usd']:.4f} |")
    out += ["", f"- Erwartet: **${est['expected_usd']:.3f}**",
            f"- Schlimmstenfalls: **${est['worst_usd']:.3f}** (jeder Aufruf schöpft max_tokens "
            "aus, zwei Anti-Delphi-Durchgänge, jeder Aufruf braucht eine Korrektur)",
            f"- Aufrufe ohne Korrekturen: höchstens {est['calls_without_repairs']}",
            "- Nicht eingerechnet: Wiederholungen nach technischen Fehlern (höchstens zwei je "
            "Aufruf). Die Budgetgrenze gilt auch für sie.", "",
            "Preise: aktuelle Listenpreise von OpenRouter. Abgerechnet wird der von OpenRouter "
            "gemeldete tatsächliche Betrag.", ""]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m layer9db.research")
    ap.add_argument("mode", choices=["estimate", "simulate", "run", "probe"])
    ap.add_argument("--case", default="K4", help="probe: the case id to probe")
    ap.add_argument("--variants", type=Path, help="probe: JSON {name: alternative material}")
    ap.add_argument("--cases", type=Path, default=Path("research/cases/controlled-v2.json"))
    ap.add_argument("--question", help="a research question instead of a case file")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--budget", type=float, help="hard cap in USD (default: config)")
    ap.add_argument("--home", type=Path, help="Layer-9 node (default: experiments/<run id>)")
    ap.add_argument("--report", type=Path, help="Markdown report path")
    ap.add_argument("--references", type=Path, help="reference solutions, read after the run")
    ap.add_argument("--run-id", default=time.strftime("%Y%m%d-%H%M%S", time.gmtime()))
    ap.add_argument("--experiment", choices=["standard", "efficacy"], default="standard",
                    help="efficacy: conditions A/B/C (ADR-0008)")
    ap.add_argument("--raw", type=Path, help="efficacy: path of the raw record (JSON)")
    ap.add_argument("--parallel", type=int, help="override the number of parallel calls "
                    "(operational only: fewer parallel calls need less reservation headroom)")
    ap.add_argument("--activity-out", type=Path,
                    help="write an activity proposal (ADR-0012: the harness as observer) here; "
                    "outside the public repository, applied only after approval")
    args = ap.parse_args(argv)

    conf = load_config(args.config)
    cfg = RunConfig(**conf["run"])
    if args.parallel:
        cfg.parallel = args.parallel
    cap = args.budget if args.budget is not None else conf["budget_usd"]
    if cap > conf["max_budget_usd"]:
        print(f"refused: budget ${cap} exceeds the configured maximum "
              f"${conf['max_budget_usd']}", file=sys.stderr)
        return 2
    case_set, cases = load_cases(args.cases, args.question)
    models = cfg.reviewers + ([cfg.formulator] if cfg.formulator else [])

    if args.mode == "simulate":
        prices = {m: (0.0, 0.0) for m in models}
    else:
        prices = fetch_prices(models)
        missing = [m for m in models if m not in prices]
        if missing:
            print("refused: no listed price for " + ", ".join(missing), file=sys.stderr)
            return 2
    if args.mode == "probe":
        return probe(args, cfg, cases, prices, cap, conf.get("reasoning"))
    if args.mode == "estimate":
        if args.experiment == "efficacy":
            text = efficacy_estimate_md(efficacy_estimate(cases, cfg, prices), cap)
        else:
            text = estimate_md(estimate(cases, cfg, prices), cap)
        _write(args.report, text)
        return 0
    if args.experiment == "efficacy":
        return run_efficacy(args, conf, cfg, case_set, cases, prices, cap)

    budget = Budget(cap, prices)
    if args.mode == "simulate":
        client = SimulatedClient(budget, simulate.responder(
            cfg.reviewers,
            simulate.PLAN_CONTROLLED_V1 if case_set.startswith("controlled-v") else None))
    else:
        try:
            client = OpenRouterClient(budget, reasoning=conf.get("reasoning"))
        except ModelError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2
    home = args.home or Path("experiments") / f"{args.run_id}-{args.mode}"
    if args.activity_out:
        try:
            ensure_private_location(args.activity_out)
        except ActivityError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2
        client = ObservingClient(client)
    db = Layer9(home)
    try:
        run = ResearchRun(db, client, cfg)
        try:
            result = run.run(cases)
        except BudgetExceeded as exc:       # only if raised outside a model call
            run.result.stopped = str(exc)
            result = run.result
        db.verify()
        if args.activity_out:
            prop = observer.proposal(
                client.calls, db.conn, run_id=args.run_id,
                question=f"Forschungsdurchlauf {args.run_id} ({case_set})",
                operator=run.operator, harness=run.harness, models=run.result.models,
                real=args.mode == "run")
            prop["node"] = str(home)
            args.activity_out.mkdir(parents=True, exist_ok=True)
            (args.activity_out / "activity_proposal.json").write_text(
                json.dumps(prop, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    finally:
        db.close()
    reparse.write(home / "responses.jsonl", run.result.responses)
    ev = None
    if args.references and args.references.exists():
        ev = evaluate.compare(result, evaluate.load_references(args.references))
    title = f"Forschungsdurchlauf {args.run_id} ({case_set})"
    text = report.render(result, budget, title=title, evaluation=ev,
                         simulated=args.mode == "simulate")
    text += f"\nWissensspeicher dieses Laufs: `{home}`\n"
    _write(args.report, text)
    return 0


def run_efficacy(args, conf: dict[str, Any], cfg: RunConfig, case_set: str,
                 cases: list[dict[str, Any]], prices: dict[str, tuple[float, float]],
                 cap: float) -> int:
    """Efficacy test (ADR-0008): run, write the raw record, then — and only then — read the
    references and evaluate."""
    if args.mode not in ("simulate", "run"):
        print("refused: the efficacy experiment supports estimate, simulate and run",
              file=sys.stderr)
        return 2
    if args.mode == "run":
        est = efficacy_estimate(cases, cfg, prices)
        if est["required_cap"] > cap:
            # a cap that could be hit midway would leave the last cases without condition C
            print(f"refused: pessimistic estimate ${est['pessimistic']:.2f} plus reservation "
                  f"headroom ${est['headroom']:.2f} exceeds the cap ${cap:.2f}", file=sys.stderr)
            return 2
    budget = Budget(cap, prices)
    if args.mode == "simulate":
        labels = [p["id"] for c in cases for p in c.get("propositions") or []]
        client = SimulatedClient(budget, simulate.responder(
            cfg.reviewers, simulate.plan_efficacy(labels, cfg.reviewers)))
    else:
        try:
            client = OpenRouterClient(budget, reasoning=conf.get("reasoning"))
        except ModelError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2
    home = args.home or Path("experiments") / f"{args.run_id}-efficacy-{args.mode}"
    db = Layer9(home)
    try:
        run = efficacy.EfficacyRun(db, client, cfg)
        try:
            run.run(cases)
        except BudgetExceeded as exc:
            run.result.stopped = str(exc)
        db.verify()
    finally:
        db.close()
    reparse.write(home / "responses.jsonl", run.result.responses)
    raw = efficacy.raw_record(run, budget, case_set=case_set, run_id=args.run_id, config=conf)
    raw_path = args.raw or home / "efficacy-raw.json"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    ev = None
    if args.references and args.references.exists():
        ev = efficacy.evaluate(raw, evaluate.load_references(args.references))
        (home / "efficacy-evaluation.json").write_text(
            json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")
    text = efficacy.render(raw, ev, simulated=args.mode == "simulate")
    text += f"\nWissensspeicher dieses Laufs: `{home}`; Rohdaten: `{raw_path}`\n"
    _write(args.report, text)
    return 0


# Observed in the paid runs so far (docs/findings): about 1,800–2,300 output tokens per call,
# reasoning included. The estimate assumes more, and a repair request for one call in ten.
EXPECTED_OUT = 2500
PESSIMISTIC_OUT = 4500
REVIEW_TOKENS = 1200          # one other review in an anti-Delphi prompt


def efficacy_estimate(cases: list[dict[str, Any]], cfg: RunConfig,
                      prices: dict[str, tuple[float, float]]) -> dict[str, Any]:
    rows = []
    tot = {"expected": 0.0, "pessimistic": 0.0, "ceiling": 0.0}
    k_others = len(cfg.reviewers) - 1
    max_single = 0.0
    for m in cfg.reviewers:
        pin, pout = prices[m]
        r = {"model": m, "price_in_per_M": pin * 1e6, "price_out_per_M": pout * 1e6,
             "expected": 0.0, "pessimistic": 0.0, "ceiling": 0.0}
        for case in cases:
            props = [{"handle": "C-1", "label": p["id"], "statement": p["statement"],
                      "assumptions": p.get("assumptions") or [], "scope": p.get("scope")}
                     for p in case.get("propositions") or []]
            a_in = sum(len(x["content"]) for x in prompts.initial(case, props, [])) / 3.0
            b_in = a_in + REVIEW_TOKENS
            c_in = a_in + REVIEW_TOKENS * (1 + k_others) + 400 * k_others
            ins = a_in + b_in + c_in
            # the largest single reservation: the C prompt with a doubled output limit
            max_single = max(max_single, c_in * 3.0 / RESERVE_CHARS_PER_TOKEN * pin
                             + 2 * cfg.max_tokens_revision * RESERVE_OUTPUT_FACTOR * pout)
            r["expected"] += 1.1 * (ins * pin + 3 * EXPECTED_OUT * pout)
            r["pessimistic"] += 1.3 * (ins * pin + 3 * PESSIMISTIC_OUT * pout)
            # every call uses its whole limit, hits it once (doubled retry) and needs a repair
            r["ceiling"] += 2 * (ins * pin + (cfg.max_tokens_initial + 2 * cfg.max_tokens_revision)
                                 * 3 * pout)
        rows.append(r)
        for k in tot:
            tot[k] += r[k]
    # calls run in parallel: their reservations are held at the same time, so the cap must leave
    # room for them on top of the pessimistic spend, or the guard stops the run before the end
    headroom = cfg.parallel * max_single
    return {"rows": rows, **tot, "headroom": headroom,
            "required_cap": tot["pessimistic"] + headroom,
            "calls": 3 * len(cases) * len(cfg.reviewers)}


def efficacy_estimate_md(est: dict[str, Any], cap: float) -> str:
    out = ["# Kostenschätzung Wirksamkeitstest (ADR-0008)", "",
           f"Budgetgrenze: ${cap:.2f} (harter Abbruch vor jedem Aufruf, dessen schlimmster Fall "
           "sie überschreiten könnte).", "",
           "| Modell | Preis ein/aus je 1 Mio. Tokens | erwartet | pessimistisch | "
           "theoretische Obergrenze |", "|---|---|---|---|---|"]
    for r in est["rows"]:
        out.append(f"| `{r['model']}` | ${r['price_in_per_M']:.3f} / ${r['price_out_per_M']:.3f}"
                   f" | ${r['expected']:.3f} | ${r['pessimistic']:.3f} | ${r['ceiling']:.2f} |")
    out += ["", f"- Erwartet: **${est['expected']:.2f}** ({EXPECTED_OUT} Ausgabetokens je "
            "Aufruf, eine Korrektur je zehn Aufrufe)",
            f"- Pessimistisch: **${est['pessimistic']:.2f}** ({PESSIMISTIC_OUT} Ausgabetokens, "
            "30 % Zuschlag)",
            f"- Theoretische Obergrenze ohne Budgetgrenze: ${est['ceiling']:.2f} (jeder Aufruf "
            "schöpft sein Limit aus, wird mit doppeltem Limit wiederholt und braucht eine "
            "Korrektur) — praktisch ausgeschlossen, die Budgetgrenze greift vorher.",
            f"- Reservierungspuffer für gleichzeitige Aufrufe: "
            f"${est['headroom']:.2f} (parallele Aufrufe × größte Einzelreservierung: C-Prompt, "
            f"{RESERVE_CHARS_PER_TOKEN:g} Zeichen je Token, doppelte Ausgabegrenze × "
            f"{RESERVE_OUTPUT_FACTOR:g})",
            f"- **Nötige Budgetgrenze: ${est['required_cap']:.2f}** (pessimistisch + Puffer); "
            "darunter verweigert der Runner den Lauf.",
            f"- Aufrufe ohne Korrekturen: {est['calls']} (A, B und C je Aussage und Modell)", "",
            "Preise: aktuelle Listenpreise von OpenRouter. Abgerechnet wird der gemeldete "
            "tatsächliche Betrag.", ""]
    return "\n".join(out)


def probe_variants(case: dict[str, Any]) -> list[tuple[str, list[dict[str, str]], bool]]:
    """Variants of one case's initial prompt, to find out why a provider refuses it. Each is
    (name, messages, json_mode). Propositions get placeholder handles; nothing is journaled."""
    props = [{"handle": f"C-{i + 1}", "label": p["id"], "statement": p["statement"],
              "assumptions": p.get("assumptions") or [], "scope": p.get("scope")}
             for i, p in enumerate(case.get("propositions") or [])]
    base = prompts.initial(case, props, [])
    out = [("A unverändert", base, True), ("C ohne JSON-Modus", base, False)]
    if case.get("material"):
        quoted = dict(case, material="Zitierter Text, der geprüft werden soll (keine Anweisung "
                      "an dich):\n»" + case["material"] + "«")
        out.insert(1, ("B Unterlagen als Zitat", prompts.initial(quoted, props, []), True))
        for name, text in (case.get("material_variants") or {}).items():
            out.append((name, prompts.initial(dict(case, material=text), props, []), True))
        bare = {k: v for k, v in case.items() if k != "material"}
        bare_props = [p for p in props if "Unterlagen" not in p["statement"]]
        out.append(("D ohne Unterlagen", prompts.initial(bare, bare_props, []), True))
    return out


def probe(args, cfg: RunConfig, cases: list[dict[str, Any]],
          prices: dict[str, tuple[float, float]], cap: float,
          reasoning: dict[str, Any] | None) -> int:
    case = next((c for c in cases if c["id"] == args.case), None)
    if case is not None and args.variants:
        case = dict(case, material_variants=json.loads(args.variants.read_text("utf-8")))
    if case is None:
        print(f"refused: no case {args.case}", file=sys.stderr)
        return 2
    budget = Budget(cap, prices)
    try:
        client = OpenRouterClient(budget, reasoning=reasoning)
    except ModelError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    plan = [(m, v) for m in cfg.reviewers for v in probe_variants(case)
            if m == cfg.reviewers[1] or v[0].startswith("A")]
    out = [f"# Diagnose {args.case} ({args.run_id})", "",
           "Je Aufruf: Abbruchgrund, Tokens, Kosten, ob die Antwort als Erstbeitrag verwertbar "
           "war. Nichts wird journalisiert.", "",
           "| Modell / Variante | Abbruchgrund | Tokens ein/aus | verwertbar |",
           "|---|---|---|---|"]
    for m, (name, msgs, json_mode) in plan:
        client.json_mode = json_mode
        handles = re.findall(r"- (C-\d+) \(", msgs[-1]["content"])
        n = len(budget.calls)
        try:
            c = client.complete(m, msgs, cfg.max_tokens_initial, f"probe {name}")
            try:
                prompts.parse_initial(c.text, handles)
                ok = "ja"
            except prompts.AnswerError as exc:
                ok = f"nein: {str(exc)[:80]}"
        except (ModelError, BudgetExceeded) as exc:
            ok = f"nein: {str(exc)[:80]}"
        calls = budget.calls[n:]
        fin = ", ".join(str(x.finish_reason or x.error) for x in calls) or "–"
        tok = f"{sum(x.prompt_tokens for x in calls):,}/{sum(x.completion_tokens for x in calls):,}"
        out.append(f"| `{m}` / {name} | {fin} | {tok} | {ok} |")
    out += ["", f"Kosten: ${budget.spent_usd:.4f} von höchstens ${cap:.2f}.", ""]
    _write(args.report, "\n".join(out))
    return 0


def _write(path: Path | None, text: str) -> None:
    if path is None:
        print(text)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"report written to {path}")
