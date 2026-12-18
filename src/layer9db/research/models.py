"""Model access for research runs (ADR-0006): one interface, a simulated and an OpenRouter client,
and a budget guard that refuses a call before it could exceed the cap.

The engine never calls a model; this module is a client of the journal like any agent. The API
key is read from the environment only and never printed. Every call is a fresh, stateless
context: the messages passed in are everything the model sees.
"""

from __future__ import annotations

import contextlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

OPENROUTER = "https://openrouter.ai/api/v1"
KEY_ENV = "OPENROUTER_API_KEY"
CHARS_PER_TOKEN = 3.0           # conservative (German, JSON): more tokens than usual estimates
# Reservation before a call (ADR-0008 §7), deliberately more conservative than the estimate:
# small-vocabulary tokenizers may need fewer than 3 characters per token; some providers bill
# hidden reasoning beyond max_tokens; OpenRouter may route to a provider above the listed price.
RESERVE_CHARS_PER_TOKEN = 2.0
# 2.5 since the pilot (run 49946181947): a DeepSeek call billed about 14,000 output tokens at a
# limit of 6,000 (hidden reasoning beyond max_tokens), 1.43 times its reservation at factor 1.5.
RESERVE_OUTPUT_FACTOR = 2.5
MAX_RETRIES = 2                 # technical errors only (HTTP 429/5xx, timeouts, empty answers)

FAMILY_BY_PREFIX = {"openai": "openai", "anthropic": "anthropic", "google": "google",
                    "deepseek": "deepseek", "qwen": "qwen", "mistralai": "mistral",
                    "meta-llama": "meta", "x-ai": "xai", "moonshotai": "moonshot",
                    "ibm-granite": "ibm"}


def family_of(model: str) -> str:
    prefix = model.split("/", 1)[0]
    return FAMILY_BY_PREFIX.get(prefix, prefix)


class BudgetExceeded(Exception):
    """The next call could exceed the budget: the run stops before spending it."""


class ModelError(Exception):
    """A call failed after the allowed retries. Never contains the key."""


@dataclass
class Call:
    model: str
    purpose: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    seconds: float
    attempts: int
    ok: bool
    error: str | None = None
    finish_reason: str | None = None    # as reported by the provider ("stop", "length", …)
    reasoning_tokens: int = 0           # hidden reasoning, billed as output
    provider: str | None = None         # serving provider as reported by OpenRouter (ADR-0008 v5)
    # where cost_usd comes from (F-27): "api_response" (reported by the provider), "listed_price"
    # (tokens × listed price, no reported cost), "reserved_worst_case" (no answer seen: the
    # reservation is booked so the cap holds), None (unknown, e.g. an HTTP error), "simulated"
    cost_source: str | None = None


@dataclass
class Budget:
    """Hard cap in USD. ``reserve`` adds the worst case of the next call (estimated prompt plus
    ``max_tokens`` at the listed price) to what was spent; if that could exceed the cap, the call
    is refused. ``settle`` books the actual cost reported by the provider."""

    cap_usd: float
    prices: dict[str, tuple[float, float]]          # model → (USD per prompt token, per output)
    spent_usd: float = 0.0
    calls: list[Call] = field(default_factory=list)
    # calls whose reported cost exceeded their reservation (evidence that the reserve is too low)
    exceeded: list[dict[str, Any]] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _reserved: float = 0.0

    def worst_case(self, model: str, prompt_chars: int, max_tokens: int) -> float:
        if model not in self.prices:
            raise BudgetExceeded(f"no listed price for {model}: refusing to call it")
        pin, pout = self.prices[model]
        return (prompt_chars / RESERVE_CHARS_PER_TOKEN * pin
                + max_tokens * RESERVE_OUTPUT_FACTOR * pout)

    def reserve(self, model: str, prompt_chars: int, max_tokens: int) -> float:
        wc = self.worst_case(model, prompt_chars, max_tokens)
        with self._lock:
            if self.spent_usd + self._reserved + wc > self.cap_usd:
                raise BudgetExceeded(
                    f"next call to {model} could cost up to ${wc:.4f}; spent ${self.spent_usd:.4f}"
                    f" of ${self.cap_usd:.2f}")
            self._reserved += wc
        return wc

    def settle(self, reserved: float, call: Call) -> None:
        with self._lock:
            self._reserved -= reserved
            self.spent_usd += call.cost_usd
            if call.cost_usd > reserved:
                self.exceeded.append({"model": call.model, "purpose": call.purpose,
                                      "reserved_usd": reserved, "cost_usd": call.cost_usd})
            self.calls.append(call)


@dataclass
class Completion:
    text: str
    call: Call
    # every attempt of this request, the returned one last (F-27): retries inside ``complete``
    # are activity too and must not be hidden behind the successful one
    attempts: list[Call] = field(default_factory=list)


class Client:
    """Interface: ``complete(model, messages, max_tokens, purpose) -> Completion``."""

    name = "abstract"

    def complete(self, model: str, messages: list[dict[str, str]], max_tokens: int,
                 purpose: str) -> Completion:
        raise NotImplementedError


class SimulatedClient(Client):
    """Deterministic answers from a responder function; no network, no cost. Token counts are
    estimated from the text so that the report and the budget logic are exercised."""

    name = "simulated"

    def __init__(self, budget: Budget,
                 responder: Callable[[str, list[dict[str, str]], str], str]):
        self.budget, self.responder = budget, responder
        self.seen: list[tuple[str, str, list[dict[str, str]]]] = []   # for blinding tests

    def complete(self, model, messages, max_tokens, purpose):
        chars = sum(len(m["content"]) for m in messages)
        try:
            reserved = self.budget.reserve(model, chars, max_tokens)
        except BudgetExceeded as exc:
            exc.attempts = []                       # refused before any attempt (F-27)
            raise
        self.seen.append((model, purpose, messages))
        try:
            text = self.responder(model, messages, purpose)
        except Exception as exc:
            # the simulated model failed this one attempt; no answer came back
            exc.attempts = [Call(model, purpose, 0, 0, 0.0, 0.0, 1, False,  # type: ignore
                                 f"{type(exc).__name__}: {exc}")]
            raise
        pt, ct = int(chars / 4), int(len(text) / 4)
        pin, pout = self.budget.prices[model]
        call = Call(model, purpose, pt, ct, 0.0, 0.0, 1, True, cost_source="simulated")
        call.cost_usd = 0.0 if pin == pout == 0 else pt * pin + ct * pout
        self.budget.settle(reserved, call)
        return Completion(text, call, [call])


def fetch_prices(models: list[str], *, url: str = OPENROUTER + "/models"
                 ) -> dict[str, tuple[float, float]]:
    """Current listed prices (public endpoint, no key, no cost). Unknown models are omitted."""
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.load(r)["data"]
    by_id = {m["id"]: m for m in data}
    out = {}
    for m in models:
        p = by_id.get(m, {}).get("pricing")
        if p and p.get("prompt") is not None and p.get("completion") is not None:
            out[m] = (float(p["prompt"]), float(p["completion"]))
    return out


class OpenRouterClient(Client):
    """Real calls via OpenRouter. Each call is stateless (fresh context). The cost reported by
    OpenRouter (``usage.cost``) is booked; if absent, tokens × listed price."""

    name = "openrouter"

    def __init__(self, budget: Budget, *, key: str | None = None, timeout: float = 180.0,
                 sleep: Callable[[float], None] = time.sleep,
                 reasoning: dict[str, Any] | None = None):
        self.budget, self.reasoning = budget, reasoning
        self.json_mode = True
        self._key = key or os.environ.get(KEY_ENV) or ""
        if not self._key:
            raise ModelError(f"{KEY_ENV} is not set")
        self.timeout, self._sleep = timeout, sleep

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            OPENROUTER + "/chat/completions", data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self._key}", "Content-Type": "application/json",
                     "X-Title": "Layer-9 research run"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.load(r)

    def complete(self, model, messages, max_tokens, purpose):
        """One request with its retries. Every attempt is booked and listed: on the returned
        ``Completion.attempts``, or on the raised exception's ``attempts`` (F-27)."""
        attempts: list[Call] = []
        try:
            return self._complete(model, messages, max_tokens, purpose, attempts)
        except Exception as exc:
            exc.attempts = attempts  # type: ignore[attr-defined]
            raise

    def _settle(self, reserved: float, call: Call, attempts: list[Call]) -> None:
        self.budget.settle(reserved, call)
        attempts.append(call)

    def _complete(self, model, messages, max_tokens, purpose, attempts):
        chars = sum(len(m["content"]) for m in messages)
        pin, pout = self.budget.prices.get(model, (0.0, 0.0))
        body = {"model": model, "messages": messages, "max_tokens": max_tokens,
                "temperature": 0.2, "usage": {"include": True}}
        if self.json_mode:
            body["response_format"] = {"type": "json_object"}
        if self.reasoning:
            body["reasoning"] = self.reasoning
        last_err, t0, limit = "", time.monotonic(), max_tokens
        for attempt in range(1, MAX_RETRIES + 2):
            reserved = self.budget.reserve(model, chars, limit)   # every attempt counts
            try:
                resp = self._post(dict(body))
            except urllib.error.HTTPError as exc:
                self._settle(reserved, Call(model, purpose, 0, 0, 0.0,
                                            time.monotonic() - t0, attempt, False,
                                            f"HTTP {exc.code}"), attempts)
                last_err = f"HTTP {exc.code}"
                if exc.code in (408, 429) or exc.code >= 500:
                    self._sleep(2.0 * attempt)
                    continue
                raise ModelError(f"{model}: {last_err}") from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                # the provider may have billed a call we never saw an answer to: book the
                # reserved worst case, so that the cap still holds
                self._settle(reserved, Call(model, purpose, 0, 0, reserved,
                                            time.monotonic() - t0, attempt, False,
                                            type(exc).__name__,
                                            cost_source="reserved_worst_case"), attempts)
                last_err = type(exc).__name__
                self._sleep(2.0 * attempt)
                continue
            usage = resp.get("usage") or {}
            pt, ct = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
            cost = usage.get("cost")
            source = "api_response" if cost is not None else "listed_price"
            cost = float(cost) if cost is not None else pt * pin + ct * pout
            text, finish = "", None
            with contextlib.suppress(KeyError, IndexError, TypeError, AttributeError):
                finish = resp["choices"][0].get("finish_reason")
                text = resp["choices"][0]["message"].get("content") or ""
            rt = 0
            with contextlib.suppress(TypeError, ValueError, AttributeError):
                rt = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
                         or 0)
            empty = not text.strip()
            err = None
            if empty:
                err = (f"empty answer, output limit reached ({rt} reasoning tokens)"
                       if finish == "length" else f"empty answer (finish_reason {finish})")
            provider = resp.get("provider")
            call = Call(model, purpose, pt, ct, cost, time.monotonic() - t0, attempt,
                        not empty, err, finish, rt,
                        str(provider) if isinstance(provider, str) and provider else None,
                        cost_source=source)
            self._settle(reserved, call, attempts)
            if not empty:
                return Completion(text, call, list(attempts))
            if finish == "content_filter":
                # the provider refused this content; repeating the same request changes nothing
                raise ModelError(f"{model}: {err}")
            if finish == "length":
                # an identical retry would hit the same limit again: one retry with a doubled
                # limit (the budget guard reserves its worst case), otherwise give up
                if body["max_tokens"] >= 2 * max_tokens or attempt > MAX_RETRIES:
                    raise ModelError(f"{model}: {err}")
                body["max_tokens"] = 2 * max_tokens
                limit = body["max_tokens"]
                last_err = err
                continue
            last_err = err
        raise ModelError(f"{model}: failed after {MAX_RETRIES + 1} attempts ({last_err})")
