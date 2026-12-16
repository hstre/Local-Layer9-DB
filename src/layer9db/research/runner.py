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
import sys
import time
from pathlib import Path
from typing import Any

from ..engine import Layer9
from . import evaluate, prompts, report, simulate
from .models import (
    Budget,
    BudgetExceeded,
    ModelError,
    OpenRouterClient,
    SimulatedClient,
    fetch_prices,
)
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
    ap.add_argument("mode", choices=["estimate", "simulate", "run"])
    ap.add_argument("--cases", type=Path, default=Path("research/cases/controlled-v2.json"))
    ap.add_argument("--question", help="a research question instead of a case file")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--budget", type=float, help="hard cap in USD (default: config)")
    ap.add_argument("--home", type=Path, help="Layer-9 node (default: experiments/<run id>)")
    ap.add_argument("--report", type=Path, help="Markdown report path")
    ap.add_argument("--references", type=Path, help="reference solutions, read after the run")
    ap.add_argument("--run-id", default=time.strftime("%Y%m%d-%H%M%S", time.gmtime()))
    args = ap.parse_args(argv)

    conf = load_config(args.config)
    cfg = RunConfig(**conf["run"])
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
    if args.mode == "estimate":
        text = estimate_md(estimate(cases, cfg, prices), cap)
        _write(args.report, text)
        return 0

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
    db = Layer9(home)
    try:
        run = ResearchRun(db, client, cfg)
        try:
            result = run.run(cases)
        except BudgetExceeded as exc:       # only if raised outside a model call
            run.result.stopped = str(exc)
            result = run.result
        db.verify()
    finally:
        db.close()
    ev = None
    if args.references and args.references.exists():
        ev = evaluate.compare(result, evaluate.load_references(args.references))
    title = f"Forschungsdurchlauf {args.run_id} ({case_set})"
    text = report.render(result, budget, title=title, evaluation=ev,
                         simulated=args.mode == "simulate")
    text += f"\nWissensspeicher dieses Laufs: `{home}`\n"
    _write(args.report, text)
    return 0


def _write(path: Path | None, text: str) -> None:
    if path is None:
        print(text)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"report written to {path}")
