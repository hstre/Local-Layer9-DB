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

# ── States (Layer-9 paper §12, two separate axes) ────────────────────────────────────────────

STATES = ("proposed", "active", "deprecated", "superseded")
POLICY_STATES = ("pending", "validated", "flagged", "contested", "sealed")

# Mapping to Alexandria protocol status classes (Section X.8).
ALEXANDRIA_STATUS = {
    "pending": "UNVALIDATED",
    "validated": "VALIDATED",
    "sealed": "SEALED",
    "flagged": "FORMAL_ERROR",
    "contested": "STABLE_AMBIGUITY",
}

LINK_STATES = ("proposed", "active", "retired")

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
    "USES_METHOD": (_CLAIM | frozenset({"question"}), frozenset({"method"})),
    "DEPENDS_ON": (_CLAIM, frozenset({"assumption"})),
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
    }
)
