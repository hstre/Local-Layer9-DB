# CLAUDE.md

Guidance for Claude Code in this repository.

## What this is

A local Layer-9 node: a claim-native store (claims, assumptions, sources, evidence, questions,
methods, branches) with an append-only hash-chained journal as source of truth and a SQLite
cache. Design: `ARCHITECTURE.md`. Basis: Layer-9 working paper (SSRN 6694758), Alexandria v2.2,
MIVP 2.1.

## Boundaries — keep them

- **The DB never decides truth.** `epistemic_status` and `flags` are *derived* by
  `rules.derive` from recorded reviews, objections, evidence and lifecycle (ADR-0001). No
  operation sets them; `validated` means "procedure passed", not "true".
- **Only `Layer9.submit` writes.** Never write to SQLite directly; never edit `ops.jsonl`.
  The cache must stay a deterministic function of the journal (`_apply` + `_recompute` run for
  live writes and for rebuilds alike).
- **Four separate levels** (ADR-0001 §2): administrative authority (human-only chain:
  `policy.GOVERNANCE_OPS`), scientific review (any identity: `submit_review`, objections),
  derived epistemic status, release. A release is never a review. LLMs review, they never
  administer; review provenance (`reviewer`, `reviewer_kind`, family, independence) comes from the
  identity chain only and is never taken from a payload. No LLM may certify a human or external
  review.
- **Blindness and dissent:** initial reviews are immutable and blind; the anti-Delphi phase is
  never skipped; refutes need a reason; no majority rule; dissent stays stored.
- **One access rule (ADR-0002 §2).** Every read path for review content (queries, views,
  packets, metrics, CLI, future API/MCP) goes through `layer9db/access.py`; sealed rounds are
  invisible except to their author, and `rules.derive` ignores them. Never read `reviews` /
  `objections` directly in a new read path.
- **Frozen information state (ADR-0003 §2).** While a round is blind, its packet basis is frozen:
  anything later about it (objections from anyone, responses, dismissals, support, links,
  annotations, provenance, branches, source amendments) is journaled but embargoed — invisible
  except to its author, ignored by `rules.derive`; the claim's status is frozen. New read paths
  must use `access.visible_links` / `claim_embargoed` / `frozen_basis` for links, annotations
  and counts too. Administrative changes to a frozen basis are refused (`basis_frozen`):
  abort and reopen instead.
- **Claimed < documented < verified < reproduced (ADR-0002 §5).** A self-declaration never sets
  a flag bit; never derive a higher evidence level from a payload field alone. Justifications
  must not be empty or a bare verdict — but do not add length thresholds as fake quality checks.
- **Identity (ADR-0002 §3, ADR-0003 §1):** `claim_id` covers proposition, scope, assumptions,
  definitions, conditions; premises are immutable (new version instead). Identity is case-,
  symbol- and parenthesis-preserving (`l9-claim-2`); only typography is normalised. Similarity
  (`similarity_key`) may *suggest* duplicates, never merge them — two separate claims are
  preferable to a wrong merge. Sources dedupe only by DOI/arXiv; a source naming the file hash
  or URL of another only gets a hint, never stored, never merged (ADR-0015 E1a). Any change of the identity function is a new version stamped on
  the record (`idv`); behaviour that refuses or reshapes ops is gated on `gen`, so old journals
  replay unchanged.
- **Open research initiative (ADR-0003 §3).** Any participant, human or model, may propose
  questions, hypotheses, doubts, alternatives, contradictions, and reopen questions. Origin never
  decides admissibility or evaluation; no fixed roles. Administrative rights and independent-
  review requirements stay; no self-review yields independent confirmation.
- **Tasks are logistics, not knowledge (ADR-0004 §3).** Task state (open/claimed/done/expired/
  stalled/superseded) is derived from `task_events` and *journal* time, never a wall clock. A
  task result is an ordinary proposal op run inside `task_submit` (allow-list
  `tasks.RESULT_OPS`, never a governance op). Checking tasks exclude the authors of the task and
  of the claim. Paid model APIs run only via manually started workflows gated on
  `vars.L9_PAID_APIS == 'enabled'` with a cost cap; never call a model from the engine.
- **No self-review, anywhere (ADR-0005 §1).** Claim authors (`conflicts.claim_authors`) are
  refused as reviewers in `open_review`, `submit_review`, `commit_review` and checking tasks;
  reviewers involved before a round opened are recorded `contaminated`. Enforce rules in the
  engine or one shared function, never in a single read or task path (F-6/F-8 lesson).
- **Commit-reveal (ADR-0005 §3).** Sealed rounds journal only commitment + ciphertext until
  `disclose_round`; the engine re-computes commitments and never holds a key. Never log, print,
  cache or put into an error message a decrypted review or key material. A missing or damaged
  artifact is a failure, never a review. Only automation identities (tool, `automation: true`,
  registered by a human) or humans run `auto_advance` / `disclose_round`; exceptions
  (premature disclosure, closing with missing revisions, abort) stay human.
- **Rules, not estimates.** lit_status, support counts, contest/branch effects are rule-derived.
  No LLM call belongs in the engine.
- **Research runs (ADR-0006)** live in `layer9db/research/`, a journal client, never the engine.
  Each run writes to its own node under `experiments/`. Commit-reveal is optional there;
  blinding is organisational (fresh stateless contexts, other reviews only by `V-` handle),
  independence `declared`. The budget guard refuses a call whose worst case could exceed the
  cap. Never invent a missing model contribution; report it. Reference solutions
  (`research/references/`) must never reach a prompt; only `evaluate.py` reads them, after the
  run. Counts on a handful of cases are counts, never error rates.
- **Status logic 2 (ADR-0007).** An objection's meaning comes from its kind
  (`vocab.OBJECTION_MEANING`), never its severity: only a confirmed `counterexample` (or a
  confirmed reason against the claim with unanimous final refute) refutes; an `evidence_gap`
  never refutes; a failed derivation never refutes the claim. Logic is a rule-set parameter
  (`status_logic`), not in `DEFAULT_PARAMS`, so `rs-2` and journaled packet hashes stay
  byte-identical. A technical failure (`report_review_failure`) is no review and no position.
  `force_logic` is for read-only re-evaluation only, never inside the engine.
  Under logic 2 every revision of an anti-Delphi pass is checked against the same information
  state: objections raised with another reviewer's revision of the same pass bind only the next
  pass (`_same_pass_objections`, ADR-0008 §2).
- **Efficacy test (ADR-0008).** Conditions A (initial), B (independent self-revision, own initial
  only, not journaled), C (one anti-Delphi pass) from the same journaled initial review;
  `research/efficacy.py`. Cases, references, prompts, config and evaluation are frozen by the ADR
  commit: no change tuned on the new cases; any change is a new version and needs new approval.
  The paid run needs the user's approval and an independent cross-review first. Individual
  verdicts are the ones the model stated (kept even if the engine refuses the contribution);
  every missing or refused contribution goes into the structured `failures` log with its cause.
- **Strongest suitable check (ADR-0009, generation 5).** Prefer a deterministic check (formal
  proof, symbolic, exhaustive enumeration, numerical, data, source) over an LLM jury where one
  applies (`research/check_plan.py` lists skipped stronger checks with reasons). Checks run
  outside the engine and are journaled by hash (`record_check`); the engine never executes code.
  A reproduction (same method, same input, another identity, same output hash) shows
  reproducibility only. A counterexample refutes — without a human and against any verdict count
  — only when reproduced *and* its witness was confirmed by an identity independent of the check's
  and the claim's authors (`check_witness`). `FORMALLY_VERIFIED` (+ one bit per kind, kept
  distinct) needs general scope, reproduction and a formalisation confirmed faithful
  (`check_formalization`); numerical checks, reviews and juries never set it; under
  `status_logic: 3` it is exactly one derivation line. An open or sustained objection against a
  check (`against: U-n`) or its method (`target: M-n`) suspends both effects; a contested
  reproduction is no evidence, and with no valid reproduction left the check is suspended; a suspended
  decisive check marks the claim `needs_rereview`, never reverses it. Failed proofs never refute.
  Track record is a count, never a rate. Historical journals must replay byte-identically
  (`tests/test_replay_history.py`).
- **Work queue and checkability (ADR-0010, generation 6).** Tasks are derived from the state
  (`tasks.research_tasks`, each with a `reason`), never stored or assigned by hand. A method is
  found for a claim only via a `TESTS` link; a method's fitness is its own object of review
  (`examine_method`, never by its author); a check whose claim concerns its own method is refused;
  `verifies` needs an examined method. The planner never makes a jury primary where a
  deterministic route is classified: missing method → METHOD_DEVELOPMENT. `WORK_QUEUE.md` is a
  derived view (`python -m layer9db --home data queue`), never edited by hand. Results of real
  pilots are written as proposals (`tools/apply_proposal.py`, dry run by default), not applied to
  `data/` without the user's approval.
  Since generation 7 (F-11/F-12) a task result must match everything the task names — method
  handle (= version), check, question, link, method kind, formal statement — via the single
  function `tasks.result_mismatch`, checked before the result op runs; a failed attempt never
  answers a question or refutes a claim.
  Since generation 8 (F-14) a need disappears only by state, never because a task was done:
  a persisting need is derived again with `prior_results` (`tasks._persisting`; exception
  REASSESSMENT). Judgement routes yield REVIEW_ROUND, an offer to the administrator that
  cannot be taken as a task and never triggers a model call; `source_check` yields SOURCE_CHECK.
  The journal keeps the past; the queue reads the present (F-15): a relation counts only while
  it is live (`tasks._link_live` / `_node_live`: link not retired, ends and an evidence's source
  neither deprecated nor superseded; objections only while open or sustained).
  Since generation 9 (F-15b) the same holds for status: a withdrawn (deprecated) source or
  evidence no longer counts in `query.lit_status` / `support_counts`; the rest is evaluated as it
  stands; if it carried the status the claim is `needs_rereview` (`rules._withdrawn_basis`),
  never refuted. Only withdrawals journaled at gen ≥ 9 are recorded (`withdrawals` table).
- **Deterministic validation and principals (ADR-0011, generation 10, rule set rs-3 /
  `status_logic` 4).** One fingerprint (`cih`) is one principal (`conflicts.principal`); every
  independence rule compares principals from gen 10 (`Layer9._same`, `_is_claim_author`); the
  model family is documented, never grounds for exclusion. Prior involvement of a check is derived
  from the journal (`rules.check_independence`: claim author, earlier checks incl. reproductions,
  methods, examinations, reviews); `prior_exposure` can only remove independence. `validated` has
  two routes and always names it in `status_json.validation`: a review round, or the
  deterministic route (`rules.deterministic_route`: faithful extraction → faithful formalisation →
  examined method → reproduced run; two independent derivation paths from different lineages,
  artifacts (`rules.shared_derivation`: one artifact sha run twice is one derivation, F-19) and
  principals as the rule, one verifying `formal_proof` as the exception; numerical checks never
  count). A documented rule change (`adopt_ruleset`, human only, with reason) governs every claim
  from its seq on; the evaluation before it is kept in `reevaluations`.
  Since generation 11 (F-20) a derived task's key — a hash of its pack — is part of the journal
  contract: a record names it, so any change to a pack needs a new generation and
  `tasks.derived_tasks(conn, gen)` must still build the older form (`tasks.key_generations`).
  `tests/test_cross_generation_replay.py` rebuilds journals written by earlier engines.
  The same holds for every derived output (status, reasons, fields, task rows): a change needs a
  new generation and the older form is kept, built from the generation of the record being
  applied (`rules.derive(…, gen=ctx.gen)`, F-21). Generations 5 and 10 were each written by two
  engine states the journal cannot tell apart; the default is acc69a6 / 146b0e4, the other
  (`rules.HISTORICAL_VARIANTS`) only via the read-only `Layer9(home, variants=[…])`, which
  keeps its own cache and never writes. Never rewrite a journal to settle such a question.
- **Branch doubt (ADR-0013, generation 12, adopted; `data/` transitioned at op 285).** A claim's `own_status`
  is derived without its DERIVED_FROM premises; `rules.branch_doubt` adds doubt inherited from
  the whole branch above (any ancestor whose *own* status is refuted, superseded, withdrawn,
  needs_rereview or contested) as `needs_rereview`, never as refutation; own refuted/withdrawn/
  superseded win. Doubt is a least fixed point over active, visible links with the claim left
  out, so cycles never hold themselves in doubt. Alternative routes: link field `derivation`;
  premises of one route are a conjunction; a route carries only if every premise is validated
  on its own, nothing above it is in doubt, and its whole derivation graph contains neither the
  carried node nor the claim being judged (F-28: a circular route is never independent; the
  doubted route stays marked). `_recompute`
  re-derives the whole branch below and refuses (`propagation_limit`) instead of stopping
  silently. It skips only no-op re-derivations (`_settle`, ADR-0013 §7): below a claim touched
  other than by a link, below the *source* of a changed DERIVED_FROM link, below a changed own
  status — in the reference order. Links go into `_Ctx.links`, not their ends into `touched`;
  `_settle_eager` is the reference, and `tests/test_branch_settle_equivalence.py` must keep
  both byte-identical. Before gen 12 the old form (direct premises, silent stop) is kept; the first gen-12
  record re-evaluates every claim once (`reevaluations`).
- **Relation provenance (ADR-0016, generation 13, implemented 20.12., cross-review open).** A
  `link` may carry `relation_provenance` (`l9-link-provenance-1`, one validator
  `linkprov.normalize`): originator with locator or commit, contributors, counterreviewer;
  unknown parts explicitly `{"open": why}`; the submitter comes from the chain, never the payload.
  `amend_link_provenance` adds versions; involvement is the union over all versions (can be
  added, never removed). `review_link` (G-n) records a counter-check, never a status or an
  acceptance: originators, contributors, every participant of a submitting chain (a human who
  only relays as first actor excepted) and the claim ends' authors cannot `confirms`, compared by
  principal; unclear or absent origin keeps independence `open`. Read only via `linkprov.view`
  (embargo as ADR-0003 §2). `tools/apply_proposal.py` checks the whole proposal before writing
  and runs `--write` on a copy first; claim-claim links need provenance.
- **Activity evidence (ADR-0012, draft, synthetic only).** `layer9db/activity.py` is a second
  journal beside the main one; it reads the main journal, never writes it, and never changes a
  status. Technical evidence (`observed`) only by a tool identity a human registered as observer,
  never for its own principal's session — checked on write *and* rebuild; participants write only
  `declared` claims. Missing evidence is "unknown" unless a human declared the participant
  `observed_only` and the channel is complete; "processed" is never complete. Coverage is
  interval sets (no double counting), percentages only for a known size; verdicts per item and
  level, no score. Public export: only `PUBLIC_FIELDS`, orders on blind/frozen claims dropped
  entirely (also counts), events renumbered; a blind order shows each participant only their own
  records. Every view numbers only what it shows (`P-n`); no journal handle (`AE-n`) or `seq`
  reaches any view, private ones included — `export` fails closed (F-26). A claim is judged
  against the version it names; an empty or unresolvable target is
  never covered (F-23/F-24). Decisions (ADR-0012 §8): activity data only in the private
  repository (`ensure_private_location`); completeness is set by a human and monitored (a session
  counts only when ended by its own observer with a matching `count`); public pages carry only
  synthetic data (`site.PUBLIC_REAL_DATA`); the CI reproduction run is the first observer (proposal
  only); the research harness is the second (`research/observer.py`, standard runs only, never
  the efficacy test; prompt hashes and sizes, never prompt text; a failed call is never
  `delivered`; the unit is the attempt — every retry inside the client is recorded, a cost only
  when the provider reported it (`Call.cost_source`), and a session's cost channel is complete
  only if every attempt's cost was reported (F-27)). The dashboard (`site.py`) is a derived,
  periodic view; no Pages deploy.
- **Honest MIVP.** Hosted chat models get at most `declared` identity; never label it attested.

## Working rules

- **Look back before you build (since ADR-0008 v4).** Before planning a new experiment or
  implementing a new methodological component, search for comparable earlier work, documented
  errors, failed approaches and corrections already developed — in this repo (`docs/`,
  `docs/findings/`, `HANDOVER.md`) and in related projects (e.g. `hstre/DESi`, `ab_evidence/`).
  Name what you found, or that you found nothing, in the plan. A working rule, not
  infrastructure: do not build tooling for it.
- **Keep `HANDOVER.md` current.** Update it at every completed work step (commit, decisions,
  open tasks, known errors and attempts, related earlier work, budget spent and approved, next
  concrete step), so that any model can resume after an interruption without the project lead
  reconstructing the state from memory.
- **Keep every raw model answer** of a research run (`responses.jsonl`); a parser correction
  re-reads them (`research/reparse.py`) and is reported next to, never instead of, the
  original evaluation.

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
