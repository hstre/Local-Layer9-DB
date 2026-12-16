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
    created_seq   INTEGER NOT NULL
);

-- Every epistemic object: claims, assumptions, sources, evidence, concepts, entities,
-- questions, methods, branches. Claim-specific columns are NULL for other types.
CREATE TABLE nodes (
    handle          TEXT PRIMARY KEY,         -- C-42, A-3, S-13 …
    type            TEXT NOT NULL,
    space           TEXT NOT NULL CHECK (space IN ('content', 'question', 'method')),
    state           TEXT NOT NULL CHECK (state IN ('proposed','active','deprecated','superseded')),
    policy_state    TEXT CHECK (policy_state IN ('pending','validated','flagged','contested','sealed')),
    text            TEXT NOT NULL,            -- statement / title / label
    claim_id        TEXT UNIQUE,
    canonical_form  TEXT,
    spl_version     TEXT,
    dedupe_key      TEXT UNIQUE,              -- e.g. doi for sources, canonical text for assumptions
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
CREATE INDEX ix_nodes_type_state ON nodes (type, state, policy_state);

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

CREATE TABLE annotations (
    handle   TEXT PRIMARY KEY,                -- X-5
    target   TEXT NOT NULL,
    kind     TEXT NOT NULL,                   -- note | challenge
    text     TEXT NOT NULL,
    open     INTEGER NOT NULL DEFAULT 0,
    answers  TEXT,                            -- the challenge this note answers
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

CREATE VIRTUAL TABLE nodes_fts USING fts5 (handle UNINDEXED, text);
