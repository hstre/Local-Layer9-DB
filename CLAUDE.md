# CLAUDE.md

Guidance for Claude Code in this repository.

## What this is

A local Layer-9 node: a claim-native store (claims, assumptions, sources, evidence, questions,
methods, branches) with an append-only hash-chained journal as source of truth and a SQLite
cache. Design: `ARCHITECTURE.md`. Basis: Layer-9 working paper (SSRN 6694758), Alexandria v2.2,
MIVP 2.1.

## Boundaries — keep them

- **The DB never decides truth.** `validated`/`sealed` are governed review states.
- **Only `Layer9.submit` writes.** Never write to SQLite directly; never edit `ops.jsonl`.
  The cache must stay a deterministic function of the journal (`_apply` runs for live writes and
  for rebuilds alike).
- **LLMs propose, humans govern.** Any identity chain containing an LLM or tool yields
  `proposed` objects; governance ops (`policy.GOVERNANCE_OPS`) require a human-only chain. Do not
  add a path by which an LLM accepts, validates, seals, merges or deprecates.
- **Rules, not estimates.** lit_status, support counts, contest/branch effects are rule-derived.
  No LLM call belongs in the engine.
- **Honest MIVP.** Hosted chat models get at most `declared` identity; never label it attested.

## Commands

```bash
make install   # pip install -e ".[dev]"
make test      # pytest
make lint      # ruff check .
python -m layer9db verify
```

CI runs ruff + pytest + journal verification on every push.

## Conventions

Ruff `E,F,I,UP,B,SIM`, line length 100, src layout. Code/comments in English; design documents
in German. Handles (`C-12`, `A-3`, `L-7`, `I-1`, `B-2`, `X-4`) are stable and never reused.
