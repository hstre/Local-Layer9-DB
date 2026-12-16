"""Closed vocabularies: categories, modalities, states, predicates, link relations.

Sources: Alexandria Protocol v2.2 (Annex A, F, H) and the Layer-9 working paper (§12).
Everything here is a rule, not a heuristic: an unknown value is rejected, never guessed.
"""

from __future__ import annotations

# ── Claim epistemics (Alexandria III.3, Annex A) ─────────────────────────────────────────────

CATEGORIES = ("EMPIRICAL", "NORMATIVE", "MODEL", "SPECULATIVE")
MODALITIES = ("hypothesis", "suggestion", "evidence", "established")
EVIDENCE_MODALITIES = frozenset({"evidence", "established"})

# Causal scale, weakest → strongest (Annex F.2).
CAUSAL_SCALE = (
    "MENTIONS",
    "RELATES_TO",
    "CORRELATES_WITH",
    "PARTIALLY_SUPPORTS",
    "SUPPORTS",
    "STRONGLY_SUPPORTS",
    "CONTRIBUTES_TO",
    "CAUSES",
)
# Predicates a claim may use for subject→object (causal scale + ontological + math-friendly).
PREDICATES = frozenset(CAUSAL_SCALE) | frozenset(
    {"INSTANCE_OF", "SUBCLASS_OF", "PART_OF", "IMPLIES", "EQUIVALENT_TO", "SPECIAL_CASE_OF"}
)

# H.2.4: uncertainty is mandatory iff EMPIRICAL ∧ modality ∈ {evidence, established}
# ∧ predicate ∈ these six.
UNCERTAINTY_PREDICATES = frozenset(
    {
        "CORRELATES_WITH",
        "PARTIALLY_SUPPORTS",
        "SUPPORTS",
        "STRONGLY_SUPPORTS",
        "CONTRIBUTES_TO",
        "CAUSES",
    }
)

# H.2.2 admissibility matrix: forbidden (category, predicate) pairs.
# Mirrors Alexandria-Protokoll/relations.py.
FORBIDDEN_PREDICATES: dict[str, frozenset[str]] = {
    "NORMATIVE": frozenset({"CAUSES", "CONTRIBUTES_TO", "STRONGLY_SUPPORTS", "CORRELATES_WITH"}),
    "SPECULATIVE": frozenset({"CAUSES", "STRONGLY_SUPPORTS"}),
}

# ── States: four separate axes (ADR-0001 §2) ────────────────────────────────────────────────

# Lifecycle (Layer-9 paper §12), administrative.
STATES = ("proposed", "active", "deprecated", "superseded")

# Epistemic status: DERIVED by the rule set, never set by anyone (ADR-0001 §5.2).
EPISTEMIC_STATUSES = (
    "unchecked",
    "in_review",
    "provisionally_supported",
    "cross_model_checked",
    "validated",
    "contested",
    "refuted",
    "superseded",
    "open_insufficient_evidence",
    "needs_rereview",
    "withdrawn",
)

# Mapping to Alexandria protocol status classes (ADR-0001 §5.3). SEALED is never issued.
ALEXANDRIA_STATUS = {
    "validated": "VALIDATED",
    "contested": "STABLE_AMBIGUITY",
    "refuted": "DEPRECATED",
    "superseded": "DEPRECATED",
    "withdrawn": "DEPRECATED",
}  # everything else → UNVALIDATED

RELEASE_STATES = ("none", "internal", "publication")

LINK_STATES = ("proposed", "active", "retired")

# ── Review procedure (ADR-0001 §3–§5) ────────────────────────────────────────────────────────

ROUND_PHASES = ("blind", "anti_delphi", "closed")
REVIEW_STAGES = ("initial", "revision")
VERDICTS = ("support", "refute", "undecided", "insufficient_evidence")
DERIVATION_KINDS = ("own", "adopted", "none")
INDEPENDENCE = ("enforced", "declared", "contaminated")
OBJECTION_KINDS = (
    "counterexample",
    "logical_gap",
    "evidence_gap",
    "scope",
    "formal_error",
    "extraction",
    "shared_dependency",
    "external_rejection",
    "other",
)
SEVERITIES = ("minor", "major", "critical")
STANCES = ("rebut", "concede", "withdraw")

# Assurance flags (bit positions are permanent; append only).
FLAGS = (
    "LLM_REVIEWED",
    "MULTI_FAMILY_REVIEWED",
    "BLIND_REVIEW_COMPLETED",
    "ANTI_DELPHI_COMPLETED",
    "INDEPENDENT_DERIVATION",
    "COMPUTATION_REPRODUCED",
    "HUMAN_REVIEWED",
    "PEER_REVIEWED_SOURCE",
    "EXTERNAL_EXPERT_CONFIRMED",
    "EXPERIMENTALLY_SUPPORTED",
    "OPEN_OBJECTION",
    "SHARED_DEPENDENCY",
    "EXTRACTION_VERIFIED",
)
FLAG_BIT = {name: 1 << i for i, name in enumerate(FLAGS)}
# "procedure completed" vs "result" (ADR-0001 §5.1): procedure flags say nothing about the verdict.
PROCEDURE_FLAGS = frozenset(
    {
        "LLM_REVIEWED",
        "MULTI_FAMILY_REVIEWED",
        "BLIND_REVIEW_COMPLETED",
        "ANTI_DELPHI_COMPLETED",
        "HUMAN_REVIEWED",
        "EXTRACTION_VERIFIED",
    }
)

# Model families (ADR-0001 §4). Free-form families are allowed; these are the known ones.
KNOWN_FAMILIES = ("openai", "anthropic", "google")

PUBLICATION_STATUSES = ("peer_reviewed", "preprint", "published", "retracted", "unknown")
EVIDENCE_KINDS = ("textual", "experimental", "computational", "observational")
AMENDMENT_KINDS = ("erratum", "correction", "retraction", "new_version")
ATTEMPT_RESULTS = ("success", "failure", "partial", "inconclusive")

# ── Node types and spaces (Joni layer9_v2 §3) ────────────────────────────────────────────────

NODE_PREFIX = {
    "claim": "C",
    "assumption": "A",
    "source": "S",
    "evidence": "E",
    "concept": "K",
    "entity": "N",
    "question": "Q",
    "method": "M",
    "attempt": "T",
    "branch": "B",
}
PREFIX_TYPE = {v: k for k, v in NODE_PREFIX.items()}
LINK_PREFIX = "L"
IDENTITY_PREFIX = "I"

SPACE = {
    "question": "question",
    "method": "method",
}  # everything else lives in "content"

SOURCE_KINDS = ("paper", "book", "preprint", "dataset", "web", "talk", "chat", "note")
# Sources that are NOT literature: they never count towards lit_status (Doktores rule:
# our own output is a candidate, not a source of truth).
NON_LITERATURE_KINDS = frozenset({"chat", "note"})

# ── Link relations and their endpoint types ──────────────────────────────────────────────────

_CLAIM = frozenset({"claim"})
_LIT = frozenset({"source", "evidence"})
_ONTO = frozenset({"concept", "entity"})

RELATIONS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # claim ↔ claim (Annex F.3)
    "CONTRADICTS": (_CLAIM, _CLAIM),
    "PARTIALLY_CONTRADICTS": (_CLAIM, _CLAIM),
    "REFINES": (_CLAIM, _CLAIM),
    "GENERALIZES": (_CLAIM, _CLAIM),
    "DERIVED_FROM": (_CLAIM, _CLAIM),
    "REPLACES": (_CLAIM, _CLAIM),
    "EXTENDS": (_CLAIM, _CLAIM),
    # claim ↔ literature (Annex F.4)
    "HAS_EVIDENCE": (_CLAIM, frozenset({"evidence"})),
    "SUPPORTED_BY": (_CLAIM, _LIT),
    "MENTIONED_IN": (_CLAIM | _ONTO, frozenset({"source"})),
    "CONTRADICTED_BY": (_CLAIM, _LIT),
    "REPLICATED_BY": (_CLAIM, frozenset({"source"})),
    # cross-space
    "ANSWERS": (_CLAIM, frozenset({"question"})),
    "MOTIVATES": (_CLAIM, frozenset({"question"})),
    "TESTS": (frozenset({"method"}), _CLAIM | frozenset({"question"})),
    "BLOCKS": (frozenset({"question"}), frozenset({"question"})),
    "USES_METHOD": (_CLAIM | frozenset({"question", "attempt"}), frozenset({"method"})),
    "DEPENDS_ON": (_CLAIM, frozenset({"assumption"})),
    "ATTEMPTS": (frozenset({"attempt"}), _CLAIM | frozenset({"question"})),
    "ABOUT": (_CLAIM | frozenset({"question"}), _ONTO),
    # ontological (Annex F.5)
    "INSTANCE_OF": (frozenset({"entity"}), frozenset({"concept"})),
    "SUBCLASS_OF": (frozenset({"concept"}), frozenset({"concept"})),
    "PART_OF": (_ONTO, _ONTO),
    "RELATED_TO": (
        _ONTO | frozenset({"question", "method"}),
        _ONTO | frozenset({"question", "method"}),
    ),
}

CONFLICT_RELATIONS = frozenset({"CONTRADICTS", "CONTRADICTED_BY"})
EVIDENTIAL_RELATIONS = frozenset({"HAS_EVIDENCE", "SUPPORTED_BY", "REPLICATED_BY"})

# Fields an operation payload may never set: they are derived or governed (Joni LAYER9.md:
# "a model may write status: confirmed — that field is stripped and audited, never adopted").
CONTROLLED_FIELDS = frozenset(
    {
        "state",
        "policy_state",
        "epistemic_status",
        "flags",
        "release_state",
        "status",
        "lit_status",
        "support_evidential",
        "support_social",
        "provenance",
        "claim_id",
        "handle",
        "canonical_form",
        "spl_version",
        "canonicalization_lineage",
        "branch_parent",
        "branch_depth",
        "created_at",
        "validated",
        "sealed",
        # review provenance can never be self-declared (ADR-0001 §5.1, test case 10)
        "reviewer",
        "reviewer_kind",
        "human_reviewed",
        "external_expert",
        "independence",
        "body_hash",
    }
)
