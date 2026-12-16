"""OpenRouter smoke test (ADR-0004 §9): does key, billing and answer format work?

Sends ONE synthetic task to ONE model and prints the answer and the cost reported by OpenRouter.
It writes nothing: no journal operation, no file in the repository.

Safety rails, all enforced before any paid call:
* runs only if ``L9_PAID_APIS=enabled`` and ``OPENROUTER_API_KEY`` is set;
* only models on ALLOWED_MODELS (cheap ones, several families);
* the worst-case cost (prompt + max_tokens at the model's *current* listed price) must stay
  below MAX_USD_PER_RUN, otherwise the call is refused;
* the key is never printed.

Standard library only. Run: python tools/openrouter_smoketest.py --model <id>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from typing import Any

API = "https://openrouter.ai/api/v1"
MAX_USD_PER_RUN = 0.02
MAX_TOKENS = 800
ALLOWED_MODELS = (
    "deepseek/deepseek-v4.1-flash",
    "openai/gpt-6-luna",
    "qwen/qwen3.8-flash",
    "google/gemini-3.5-flash-lite",
    "mistralai/mistral-large-4-0",
    "anthropic/claude-haiku-5.5",
)

SYNTHETIC_TASK = """You receive a SYNTHETIC test task. It is not real research.
Claim: "For every natural number n, n*(n+1) is even."
Assumption: "n is a natural number (n >= 0)."
Review the claim independently. Answer with ONE JSON object and nothing else:
{"verdict": "support|refute|undecided|insufficient_evidence",
 "rationale": "<your reason in one or two sentences>",
 "derivation": {"kind": "own", "steps": ["<step 1>", "<step 2>"]},
 "model_version": "<your model name>"}"""


class Refused(Exception):
    """A safety rail stopped the run before any paid call."""


def worst_case_usd(pricing: dict[str, Any], prompt_chars: int, max_tokens: int) -> float:
    """Upper bound: generous token estimate for the prompt (1 token per 2 characters) plus
    max_tokens of output, at the listed per-token prices (the highest price tier if any)."""
    tiers = [pricing, *(pricing.get("overrides") or [])]
    p_in = max(float(t.get("prompt", 0)) for t in tiers)
    p_out = max(float(t.get("completion", 0)) for t in tiers)
    p_reason = float(pricing.get("internal_reasoning", 0))
    return prompt_chars / 2 * p_in + max_tokens * max(p_out, p_reason)


def check(model: str, pricing: dict[str, Any] | None, env: dict[str, str]) -> float:
    if env.get("L9_PAID_APIS") != "enabled":
        raise Refused("L9_PAID_APIS is not 'enabled': paid API calls are switched off")
    if not env.get("OPENROUTER_API_KEY"):
        raise Refused("OPENROUTER_API_KEY is not set")
    if model not in ALLOWED_MODELS:
        raise Refused(f"{model!r} is not on the allow-list {ALLOWED_MODELS}")
    if pricing is None:
        raise Refused(f"{model!r} is not offered by OpenRouter right now")
    cost = worst_case_usd(pricing, len(SYNTHETIC_TASK), MAX_TOKENS)
    if cost > MAX_USD_PER_RUN:
        raise Refused(f"worst case ${cost:.4f} exceeds the cap ${MAX_USD_PER_RUN}")
    return cost


def extract_json(text: str) -> dict[str, Any] | None:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def _get(url: str, key: str | None = None) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"} if key else {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def _post(url: str, key: str, body: dict[str, Any]) -> dict[str, Any]:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=ALLOWED_MODELS[0])
    args = ap.parse_args(argv)
    env = dict(os.environ)
    try:
        if env.get("L9_PAID_APIS") != "enabled" or not env.get("OPENROUTER_API_KEY"):
            check(args.model, None, env)  # raises the precise reason, no network used
        models = {m["id"]: m for m in _get(f"{API}/models")["data"]}
        pricing = models[args.model]["pricing"] if args.model in models else None
        bound = check(args.model, pricing, env)
    except Refused as e:
        print(f"REFUSED (no paid call made): {e}")
        return 2
    key = env["OPENROUTER_API_KEY"]
    print(f"model {args.model}; worst case ${bound:.5f} (cap ${MAX_USD_PER_RUN})")
    credits = _get(f"{API}/credits", key).get("data", {})
    print(f"credits before: used {credits.get('total_usage')} of {credits.get('total_credits')}")
    resp = _post(f"{API}/chat/completions", key, {
        "model": args.model, "max_tokens": MAX_TOKENS, "temperature": 0,
        "messages": [{"role": "user", "content": SYNTHETIC_TASK}],
        "usage": {"include": True},
    })
    text = resp["choices"][0]["message"].get("content") or ""
    usage = resp.get("usage", {})
    print("usage:", json.dumps({k: usage.get(k) for k in
                                ("prompt_tokens", "completion_tokens", "cost")}))
    print("answer:\n" + text)
    block = extract_json(text)
    ok = isinstance(block, dict) and block.get("verdict") in (
        "support", "refute", "undecided", "insufficient_evidence") and bool(block.get("rationale"))
    print("format:", "OK — parseable review block" if ok else "NOT OK — no valid JSON block")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
