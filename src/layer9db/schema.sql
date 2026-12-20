-- Local Layer-9 DB — materialised state (cache).
-- The source of truth is data/journal/ops.jsonl. This database is rebuilt from it at any time;
-- it is never edited directly.

PRAGMA foreign_keys = ON;

CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE counters (
    prefix TEXT PRIMARY KEY,
    n      INTEGER NOT NULL
);

-- Actors (MIVP, Layer-9 paper §5.5 / §10.8).
CREATE TABLE identities (
    handle        TEXT PRIMARY KEY,           -- I-1
    kind          TEXT NOT NULL CHECK (kind IN ('human', 'llm', 'tool')),
    label         TEXT NOT NULL,
    model_family  TEXT,
    verification  TEXT NOT NULL,
    mh TEXT, ph TEXT, rh TEXT, cih TEXT,
    pubkey        TEXT,
    data_json     TEXT NOT NULL DEFAULT '{}',   -- e.g. {"harness": true} for isolating tools
    created_seq   INTEGER NOT NULL
);

-- Every epistemic object: claims, assumptions, sources, evidence, concepts, entities,
-- questions, methods, branches. Claim-specific columns are NULL for other types.
CREATE TABLE nodes (
    handle          TEXT PRIMARY KEY,         -- C-42, A-3, S-13 …
    type            TEXT NOT NULL,
    space           TEXT NOT NULL CHECK (space IN ('content', 'question', 'method')),
    state           TEXT NOT NULL CHECK (state IN ('proposed','active','deprecated','superseded')),
    -- derived (ADR-0001 §5): never set by an operation, recomputed by rules.derive
    epistemic_status TEXT,
    flags           INTEGER,
    status_json     TEXT,                     -- reasons + per-flag evidence
    release_state   TEXT,                     -- administrative (claims only)
    text            TEXT NOT NULL,            -- statement / title / label
    claim_id        TEXT UNIQUE,              -- proposition under its premises (ADR-0002 §3)
    proposition_id  TEXT,                     -- bare proposition (text / s|p|o)
    identity_json   TEXT,                     -- the canonical identity components
    canonical_form  TEXT,
    spl_version     TEXT,
    dedupe_key      TEXT UNIQUE,              -- e.g. doi for sources, canonical text for assumptions
    similarity_key  TEXT,                     -- coarse look-alike key: hints only, never merges
    category        TEXT,
    modality        TEXT,
    predicate       TEXT,
    subject         TEXT,
    object          TEXT,
    scope_json      TEXT,
    uncertainty_json TEXT,
    domain_context  TEXT,
    half_life       TEXT,
    impact          TEXT,
    genesis         INTEGER NOT NULL DEFAULT 0,
    branch_parent   TEXT,
    branch_depth    INTEGER NOT NULL DEFAULT 0,
    data_json       TEXT NOT NULL DEFAULT '{}',
    created_seq     INTEGER NOT NULL,
    updated_seq     INTEGER NOT NULL
);
CREATE INDEX ix_nodes_type_state ON nodes (type, state, epistemic_status);
CREATE INDEX ix_nodes_proposition ON nodes (proposition_id);
CREATE INDEX ix_nodes_similarity ON nodes (similarity_key);

CREATE TABLE links (
    handle       TEXT PRIMARY KEY,            -- L-7
    src          TEXT NOT NULL REFERENCES nodes (handle),
    rel          TEXT NOT NULL,
    dst          TEXT NOT NULL REFERENCES nodes (handle),
    state        TEXT NOT NULL CHECK (state IN ('proposed', 'active', 'retired')),
    data_json    TEXT NOT NULL DEFAULT '{}',
    created_seq  INTEGER NOT NULL,
    updated_seq  INTEGER NOT NULL
);
CREATE INDEX ix_links_src ON links (src, rel, state);
CREATE INDEX ix_links_dst ON links (dst, rel, state);
CREATE UNIQUE INDEX ux_links_live ON links (src, rel, dst) WHERE state != 'retired';

-- Per-node provenance: (actor, role, identity chain, time) — paper §12 `provenance[]`.
CREATE TABLE provenance (
    id      INTEGER PRIMARY KEY,
    handle  TEXT NOT NULL,
    seq     INTEGER NOT NULL,
    op      TEXT NOT NULL,
    role    TEXT NOT NULL,
    actor   TEXT NOT NULL,
    via_json TEXT NOT NULL,
    ts      TEXT NOT NULL
);
CREATE INDEX ix_provenance_handle ON provenance (handle);

-- Support operations, split evidential vs social (paper §10.12).
CREATE TABLE support_events (
    id          INTEGER PRIMARY KEY,
    claim       TEXT NOT NULL,
    seq         INTEGER NOT NULL,
    evidential  INTEGER NOT NULL,
    link        TEXT,
    actor       TEXT NOT NULL,
    via_json    TEXT NOT NULL
);
CREATE INDEX ix_support_claim ON support_events (claim);

-- Identity history of a claim across identity-function versions (paper §10.10).
CREATE TABLE canon_lineage (
    handle       TEXT NOT NULL,
    spl_version  TEXT NOT NULL,
    claim_id     TEXT NOT NULL,
    seq          INTEGER NOT NULL
);

-- BranchNode (Alexandria H.1.3): open dissent must have a lifecycle, never silently vanish.
CREATE TABLE branches (
    handle        TEXT PRIMARY KEY,           -- B-1
    claim_a       TEXT NOT NULL,
    claim_b       TEXT,
    trigger       TEXT NOT NULL,              -- link handle or 'fork'
    reason        TEXT NOT NULL,
    merge_policy  TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('OPEN','MERGED','DEPRECATED','ARCHIVED')),
    resolution    TEXT,
    created_seq   INTEGER NOT NULL,
    resolved_seq  INTEGER
);

-- Tasks (ADR-0004 §3): research logistics. State (open/claimed/done/…) is derived from
-- task_events and the journal time; nothing here is a status of knowledge.
CREATE TABLE tasks (
    handle        TEXT PRIMARY KEY,           -- W-1
    task_key      TEXT NOT NULL UNIQUE,
    task_type     TEXT NOT NULL,
    research_question TEXT NOT NULL,
    target_claim  TEXT,
    target_version TEXT,                      -- claim_id when the task was made
    input_hash    TEXT NOT NULL,
    input_json    TEXT NOT NULL,              -- the frozen task pack
    created_by    TEXT,                       -- NULL for derived tasks
    created_seq   INTEGER NOT NULL,
    created_ts    TEXT NOT NULL,
    eligible_agents_json   TEXT NOT NULL,
    eligible_families_json TEXT NOT NULL,
    excluded_json TEXT NOT NULL,
    priority      INTEGER NOT NULL,
    deadline      TEXT,
    dependencies_json TEXT NOT NULL,
    visibility    TEXT NOT NULL,
    origin        TEXT NOT NULL CHECK (origin IN ('derived', 'proposed')),
    cancelled_seq INTEGER,
    cancel_reason TEXT
);

CREATE TABLE task_events (
    id          INTEGER PRIMARY KEY,
    task        TEXT NOT NULL REFERENCES tasks (handle),
    kind        TEXT NOT NULL CHECK (kind IN ('claim', 'renew', 'release', 'submit')),
    agent       TEXT NOT NULL,
    seq         INTEGER NOT NULL,
    ts          TEXT NOT NULL,
    lease_until TEXT,
    result_ref  TEXT,
    result_hash TEXT,
    request_id  TEXT,
    reason      TEXT
);
CREATE INDEX ix_task_events_task ON task_events (task);

CREATE TABLE annotations (
    handle   TEXT PRIMARY KEY,                -- X-5
    target   TEXT NOT NULL,
    kind     TEXT NOT NULL,                   -- note (challenges are objections, ADR W10)
    text     TEXT NOT NULL,
    seq      INTEGER NOT NULL,
    actor    TEXT NOT NULL
);
CREATE INDEX ix_annotations_target ON annotations (target);

CREATE TABLE status_history (
    id      INTEGER PRIMARY KEY,
    handle  TEXT NOT NULL,
    field   TEXT NOT NULL,
    old     TEXT,
    new     TEXT NOT NULL,
    seq     INTEGER NOT NULL,
    reason  TEXT
);
CREATE INDEX ix_status_history_handle ON status_history (handle);

-- Rule sets (ADR-0001 §5.4): versioned validation parameters.
CREATE TABLE rulesets (
    version      TEXT PRIMARY KEY,
    params_json  TEXT NOT NULL,
    hash         TEXT NOT NULL,
    created_seq  INTEGER NOT NULL
);

-- ADR-0011 E5: documented rule changes (adopt_ruleset) and every claim's evaluation as it stood
-- just before the change; the new rule set governs all claims from that journal position on
CREATE TABLE ruleset_adoptions (
    seq       INTEGER PRIMARY KEY,
    version   TEXT NOT NULL,
    previous  TEXT,
    reason    TEXT NOT NULL
);

CREATE TABLE reevaluations (
    id           INTEGER PRIMARY KEY,
    seq          INTEGER NOT NULL,
    handle       TEXT NOT NULL,
    ruleset      TEXT,
    status       TEXT NOT NULL,
    flags        INTEGER NOT NULL,
    status_json  TEXT NOT NULL
);

-- Review rounds (ADR-0001 §3).
CREATE TABLE rounds (
    handle        TEXT PRIMARY KEY,           -- R-1
    claim         TEXT NOT NULL REFERENCES nodes (handle),
    phase         TEXT NOT NULL CHECK (phase IN ('blind', 'anti_delphi', 'closed', 'aborted')),
    ruleset       TEXT NOT NULL REFERENCES rulesets (version),
    packet_json   TEXT NOT NULL,
    packet_hash   TEXT NOT NULL,
    config_json   TEXT NOT NULL,              -- binding round configuration (ADR-0002 §2)
    blind_closed_seq INTEGER,                 -- seq at which the reviews were disclosed
    blind_complete INTEGER NOT NULL DEFAULT 0, -- regular disclosure: every planned review in
    premature_reason TEXT,                    -- documented premature disclosure
    aborted_reason TEXT,
    anti_delphi_held INTEGER NOT NULL DEFAULT 0,
    frozen_json   TEXT,                       -- derived state frozen at opening (ADR-0003 §2)
    auth          TEXT NOT NULL DEFAULT 'declared',   -- auth level of the opening op
    created_seq   INTEGER NOT NULL,
    opened_ts     TEXT,                       -- journal time of opening (overdue reports)
    closed_seq    INTEGER
);
CREATE INDEX ix_rounds_claim ON rounds (claim);

-- Reviews: immutable once registered (body_hash), never updated.
CREATE TABLE reviews (
    handle        TEXT PRIMARY KEY,           -- V-1
    round         TEXT NOT NULL REFERENCES rounds (handle),
    claim         TEXT NOT NULL,
    reviewer      TEXT NOT NULL REFERENCES identities (handle),
    reviewer_kind TEXT NOT NULL,
    family        TEXT NOT NULL,
    stage         TEXT NOT NULL CHECK (stage IN ('initial', 'revision')),
    revises       TEXT,
    verdict       TEXT NOT NULL,
    derivation_kind TEXT NOT NULL,
    derivation_from TEXT,
    derivation_level TEXT NOT NULL,           -- claimed | documented (intrinsic to the review)
    work_hash     TEXT,                       -- hash of the documented work product
    independence  TEXT NOT NULL,
    body_json     TEXT NOT NULL,
    body_hash     TEXT NOT NULL,
    seq           INTEGER NOT NULL
);
CREATE INDEX ix_reviews_round ON reviews (round, reviewer, seq);
CREATE INDEX ix_reviews_claim ON reviews (claim);

-- What a review relies on (sources / evidence; evidence also listed with its source).
CREATE TABLE review_basis (
    review  TEXT NOT NULL,
    handle  TEXT NOT NULL
);
CREATE INDEX ix_review_basis_handle ON review_basis (handle);

-- Sealed initial reviews (commit-reveal, ADR-0005 §3): only commitment + ciphertext until the
-- disclosure; the plaintext review enters `reviews` in the disclosing operation.
CREATE TABLE review_commitments (
    handle        TEXT PRIMARY KEY,           -- H-1
    round         TEXT NOT NULL REFERENCES rounds (handle),
    reviewer      TEXT NOT NULL REFERENCES identities (handle),
    commitment    TEXT NOT NULL,
    ciphertext    TEXT NOT NULL,
    actor         TEXT NOT NULL,              -- chain of the committing operation (replayed
    via_json      TEXT NOT NULL,              -- as the chain of the disclosed review)
    seq           INTEGER NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('sealed', 'revealed', 'failed')),
    failure       TEXT,                       -- why the reveal failed (never plaintext)
    review        TEXT,                       -- V-n once revealed
    status_seq    INTEGER
);
CREATE UNIQUE INDEX ix_commitments_round ON review_commitments (round, reviewer);

-- Problems that need a human (failed reveals, reported irregularities), ADR-0005 §4.
CREATE TABLE round_problems (
    handle      TEXT PRIMARY KEY,             -- P-1
    round       TEXT NOT NULL REFERENCES rounds (handle),
    kind        TEXT NOT NULL,
    text        TEXT NOT NULL,
    reported_by TEXT NOT NULL,
    seq         INTEGER NOT NULL
);
CREATE INDEX ix_problems_round ON round_problems (round);

CREATE TABLE objections (
    handle      TEXT PRIMARY KEY,             -- O-1
    claim       TEXT NOT NULL,
    round       TEXT,
    review      TEXT,
    stage       TEXT,                         -- initial | anti_delphi | free
    raised_by   TEXT NOT NULL,
    kind        TEXT NOT NULL,
    severity    TEXT NOT NULL,
    text        TEXT NOT NULL,
    dismissed   TEXT,                         -- administrative inadmissibility reason
    dismissed_seq INTEGER,
    seq         INTEGER NOT NULL,
    against     TEXT                          -- optional: the review (V-n) the objection targets
);
CREATE INDEX ix_objections_claim ON objections (claim);

CREATE TABLE objection_responses (
    id         INTEGER PRIMARY KEY,
    objection  TEXT NOT NULL,
    responder  TEXT NOT NULL,
    stance     TEXT NOT NULL,
    reason     TEXT NOT NULL,
    review     TEXT,
    seq        INTEGER NOT NULL
);
CREATE INDEX ix_responses_objection ON objection_responses (objection);

-- Assurance events that are not reviews: extraction checks, external confirmations.
CREATE TABLE assurance_events (
    id        INTEGER PRIMARY KEY,
    claim     TEXT NOT NULL,
    kind      TEXT NOT NULL,                  -- extraction_check | external_confirmation
    actor     TEXT NOT NULL,
    subject   TEXT,                           -- link handle / expert identity
    verdict   TEXT NOT NULL,
    data_json TEXT NOT NULL,
    seq       INTEGER NOT NULL
);
CREATE INDEX ix_assurance_claim ON assurance_events (claim);

CREATE TABLE source_amendments (
    id        INTEGER PRIMARY KEY,
    source    TEXT NOT NULL,
    kind      TEXT NOT NULL,
    affects_json TEXT NOT NULL,
    note      TEXT NOT NULL,
    seq       INTEGER NOT NULL,
    applied_seq INTEGER                   -- NULL while deferred by a frozen basis (ADR-0003 §2)
);
CREATE INDEX ix_amendments_source ON source_amendments (source);

CREATE TABLE releases (
    id        INTEGER PRIMARY KEY,
    claim     TEXT NOT NULL,
    level     TEXT NOT NULL,
    status_at_release TEXT NOT NULL,
    override_reason TEXT,
    actor     TEXT NOT NULL,
    auth      TEXT NOT NULL,
    seq       INTEGER NOT NULL
);

CREATE VIRTUAL TABLE nodes_fts USING fts5 (handle UNINDEXED, text);

-- ADR-0007: a planned initial review that failed for technical reasons (no answer, refused by the
-- provider). A record of logistics, never a review and never a verdict.
CREATE TABLE review_failures (
    round       TEXT NOT NULL,
    reviewer    TEXT NOT NULL,
    reason      TEXT NOT NULL,
    reported_by TEXT NOT NULL,
    seq         INTEGER NOT NULL,
    PRIMARY KEY (round, reviewer)
);

-- ADR-0009 E2: results of checks executed outside the engine (proof assistant, CAS/SMT,
-- enumeration, numerical, data). Only hashes and references are journaled; the engine never runs
-- code. Level, effect and suspension are derived (rules.check_states), never stored here.
CREATE TABLE checks (
    handle       TEXT PRIMARY KEY,            -- U-1
    claim        TEXT NOT NULL,
    method       TEXT NOT NULL,               -- M-n with a check_kind
    kind         TEXT NOT NULL,               -- vocab.RECORDED_CHECK_KINDS, copied from the method
    result       TEXT NOT NULL,               -- vocab.CHECK_RESULTS
    scope        TEXT NOT NULL,               -- vocab.CHECK_SCOPES
    author       TEXT NOT NULL,               -- last identity of the chain
    family       TEXT,
    method_sha   TEXT,                        -- artifact hash of the method at recording
    input_sha    TEXT,
    output_sha   TEXT,
    formalization_sha TEXT,
    reproduces   TEXT,                        -- U-n this run repeats (same method and input)
    data_json    TEXT NOT NULL,
    seq          INTEGER NOT NULL,
    gen          INTEGER NOT NULL DEFAULT 5   -- engine generation of the record (ADR-0010 E2)
);
CREATE INDEX ix_checks_claim ON checks (claim);
CREATE INDEX ix_checks_method ON checks (method);

-- Generation 9 (F-15b): withdrawals of nodes journaled by generation >= 9. A withdrawn source or
-- evidence no longer counts as support (query.lit_status, support_counts); a claim whose basis
-- it was is marked needs_rereview (rules._lost_foundation). Earlier withdrawals are not listed,
-- so historical journals replay unchanged.
CREATE TABLE withdrawals (
    handle TEXT PRIMARY KEY,
    seq    INTEGER NOT NULL,
    gen    INTEGER NOT NULL
);

-- ADR-0010 E1: checkability classifications. Planning metadata without epistemic effect: which
-- check routes suit a claim, with reasons and reach. The latest one per author counts.
CREATE TABLE classifications (
    handle     TEXT PRIMARY KEY,                -- Z-1
    claim      TEXT NOT NULL,
    author     TEXT NOT NULL,
    family     TEXT,
    routes_json TEXT NOT NULL,                  -- [{route, reach, reason, domain}]
    data_json  TEXT NOT NULL,                   -- features, formalization, unclear, ...
    seq        INTEGER NOT NULL
);
CREATE INDEX ix_classifications_claim ON classifications (claim);

-- Generation 13 (ADR-0016): provenance of a relation, versioned, and counter-checks of links.
-- kind 'submission' (with the link op; its chain participants count as involved) or 'amendment'
-- (amend_link_provenance; the recorder is not involved by recording). Involvement is the union
-- over all versions: a later version can add, never remove, an originator or contributor.
CREATE TABLE link_provenance (
    link              TEXT NOT NULL REFERENCES links (handle),
    version           INTEGER NOT NULL,
    seq               INTEGER NOT NULL,
    kind              TEXT NOT NULL CHECK (kind IN ('submission', 'amendment')),
    recorded_by       TEXT NOT NULL,
    operator          TEXT,
    participants_json TEXT NOT NULL,
    reason            TEXT,
    data_json         TEXT NOT NULL,
    PRIMARY KEY (link, version)
);

-- A counter-check of a link (review_link). Never a status, never an acceptance. ``independence``
-- is the value when recorded (independent / open / involved); readers re-derive the current one.
CREATE TABLE link_reviews (
    handle            TEXT PRIMARY KEY,           -- G-3
    link              TEXT NOT NULL REFERENCES links (handle),
    verdict           TEXT NOT NULL CHECK (verdict IN ('confirms', 'disputes')),
    reason            TEXT NOT NULL,
    reviewer          TEXT NOT NULL,
    participants_json TEXT NOT NULL,
    independence      TEXT NOT NULL CHECK (independence IN ('independent', 'open', 'involved')),
    assigned          INTEGER NOT NULL,
    seq               INTEGER NOT NULL,
    actor             TEXT,
    via_json          TEXT NOT NULL
);
CREATE INDEX ix_link_reviews_link ON link_reviews (link, seq);
