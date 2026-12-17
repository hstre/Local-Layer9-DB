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
    "incomplete_review",        # ADR-0007: a planned review failed technically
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

ROUND_PHASES = ("blind", "anti_delphi", "closed", "aborted")
REVIEW_STAGES = ("initial", "revision")
VERDICTS = ("support", "refute", "undecided", "insufficient_evidence")
DERIVATION_KINDS = ("own", "adopted", "none")
# ADR-0002 §2: enforced needs technical, attested access separation (not reachable today);
# declared = organisational assurance stated with the review; contaminated = prior information
# shown; unknown = nothing stated.
INDEPENDENCE = ("enforced", "declared", "contaminated", "unknown")
DROPOUT_RULES = ("abort", "premature_disclosure")

# Evidence levels (ADR-0002 §5): what the database may conclude about a check.
EVIDENCE_LEVELS = ("none", "claimed", "documented", "verified", "reproduced")
LEVEL_RANK = {lv: i for i, lv in enumerate(EVIDENCE_LEVELS)}
# Leveled assurance flags and the minimum level at which the bit is set. A self-declaration
# ("claimed") never sets a bit.
FLAG_MIN_LEVEL = {
    "INDEPENDENT_DERIVATION": "documented",
    "COMPUTATION_REPRODUCED": "reproduced",
    "BLIND_REVIEW_COMPLETED": "documented",
    "ANTI_DELPHI_COMPLETED": "documented",
    "HUMAN_REVIEWED": "documented",
    "EXTERNAL_EXPERT_CONFIRMED": "documented",
}
# Texts that are only a verdict, not a justification (ADR-0002 §1). This is a filter for bare
# assent tokens, NOT a quality check: a justification is judged by its documented work product
# and by the cross-examination of the other reviewers.
BARE_ASSENT = frozenset({
    "stimmt", "stimmt so", "ok", "okay", "korrekt", "richtig", "ja", "passt", "zustimmung",
    "einverstanden", "bestätigt", "gültig", "wie oben", "siehe oben", "s o", "dito",
    "keine einwände", "agree", "agreed", "correct", "true", "yes", "lgtm", "valid",
    "confirmed", "same", "ditto", "no objections", "fine", "support", "refute", "undecided",
    "insufficient evidence", "n a", "na", "none", "nichts", "x",
})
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
# ADR-0007: the logical meaning of an objection depends on its kind, never on its severity.
# Severity only says how much it matters; it cannot turn an information gap into a refutation.
OBJECTION_MEANING = {
    "counterexample": "refuting",        # the claim, as stated, fails in an admissible case
    "evidence_gap": "information",       # needed information is missing
    "logical_gap": "derivation",         # a derivation fails; the claim is judged separately
    "formal_error": "derivation",
    "shared_dependency": "procedural",   # independence / provenance problems
    "extraction": "procedural",
    "scope": "substantive",              # unresolved factual or scope dispute
    "external_rejection": "substantive",
    "other": "substantive",
}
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
    "VERDICT_OBJECTION_CONFLICT",   # ADR-0007: final verdicts and objection states disagree
    # ADR-0009 E5: a deterministic check verified the claim with general scope. The umbrella bit
    # plus one bit per kind, so that proof, symbolic verification and exhaustive enumeration stay
    # distinguishable for good. Neither a review, a jury nor a numerical check can set them.
    "FORMALLY_VERIFIED",
    "FORMAL_PROOF_CHECKED",
    "SYMBOLICALLY_VERIFIED",
    "EXHAUSTIVELY_ENUMERATED",
)
FLAG_BIT = {name: 1 << i for i, name in enumerate(FLAGS)}
CROSS_EXAMINATION_FIELDS = (
    "examined",                     # [{review: V-n, finding: holds|fails|unclear, note}]
    "weaknesses_sought",            # [text]
    "counterarguments_considered",  # [text]
    "common_failure_modes",         # [text]  shared sources of error considered
    "remaining_objections",         # [O-n | text]  may be empty
    "verdict_reason",               # text: why kept or changed
)
EXAMINATION_FINDINGS = ("holds", "fails", "unclear")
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

# ── verification procedures (ADR-0009) ─────────────────────────────────────────────────────
# The eight kinds of check. There is no total order: strength depends on the claim's category
# and on the scope a result reaches.
CHECK_KINDS = (
    "formal_proof",      # proof assistant (Lean, Coq, Isabelle, …)
    "symbolic",          # computer algebra, SMT
    "enumeration",       # complete enumeration of a finite domain
    "numerical",         # numerical reproduction of concrete values
    "empirical_data",    # check or re-analysis against data
    "source_check",      # existence and faithful rendering of a source
    "expert_review",     # independent expert judgement
    "anti_delphi",       # blind reviews, then cross-examination
)
# Kinds whose results are recorded with ``record_check`` (executed outside the engine). Source
# checks, expert judgements and anti-Delphi rounds keep their existing operations.
RECORDED_CHECK_KINDS = ("formal_proof", "symbolic", "enumeration", "numerical", "empirical_data")
# Kinds that can verify a claim in general (FORMALLY_VERIFIED) and their kind-specific bit.
FORMAL_CHECK_FLAG = {
    "formal_proof": "FORMAL_PROOF_CHECKED",
    "symbolic": "SYMBOLICALLY_VERIFIED",
    "enumeration": "EXHAUSTIVELY_ENUMERATED",
}
CHECK_SCOPES = ("general", "bounded", "instance", "sample", "provenance", "judgement")
# The scopes a result of each kind may claim, widest first. A numerical check is never general
# (ADR-0009 rule 2); an enumeration is general only over a declared finite domain.
KIND_SCOPES = {
    "formal_proof": ("general",),
    "symbolic": ("general", "bounded"),
    "enumeration": ("general", "bounded"),
    "numerical": ("bounded", "instance"),
    "empirical_data": ("sample",),
    "source_check": ("provenance",),
    "expert_review": ("judgement",),
    "anti_delphi": ("judgement",),
}
CHECK_RESULTS = (
    "holds",             # the check confirms the claim within its scope
    "witness_against",   # a concrete input that violates the claim
    "rejected",          # the proof / derivation was rejected: never refutes the claim
    "undecided",         # time limit, SMT unknown, formally undecidable
    "error",             # technical failure: no result
)
WITNESS_FINDINGS = ("confirms", "disputes")

# ADR-0010 E1: check routes a classification may propose for a claim. Each route maps to a check
# kind (ADR-0009) and the widest reach it may claim; the reach of a route never exceeds what its
# kind can reach. A numerical sample is never general; an analytic counterexample only refutes.
ROUTES = (
    "formal_proof", "symbolic_derivation", "finite_enumeration", "numerical_reproduction",
    "numerical_sample", "analytic_counterexample", "empirical_test", "source_check",
    "expert_review", "anti_delphi",
)
ROUTE_KIND = {
    "formal_proof": "formal_proof",
    "symbolic_derivation": "symbolic",
    "finite_enumeration": "enumeration",
    "numerical_reproduction": "numerical",
    "numerical_sample": "numerical",
    "analytic_counterexample": "symbolic",
    "empirical_test": "empirical_data",
    "source_check": "source_check",
    "expert_review": "expert_review",
    "anti_delphi": "anti_delphi",
}
ROUTE_REACH = {
    "formal_proof": ("general",),
    "symbolic_derivation": ("general", "bounded"),
    "finite_enumeration": ("general", "bounded"),
    "numerical_reproduction": ("instance",),
    "numerical_sample": ("bounded", "instance"),
    "analytic_counterexample": ("bounded", "instance"),
    "empirical_test": ("sample",),
    "source_check": ("provenance",),
    "expert_review": ("judgement",),
    "anti_delphi": ("judgement",),
}
JUDGEMENT_ROUTES = frozenset({"expert_review", "anti_delphi"})
# Routes whose check needs a formal statement of the claim first.
FORMAL_ROUTES = frozenset({"formal_proof", "symbolic_derivation", "finite_enumeration",
                           "analytic_counterexample"})
# Routes carried out with a recorded method (record_check); the others keep their operations.
METHOD_ROUTES = frozenset(r for r, k in ROUTE_KIND.items() if k in RECORDED_CHECK_KINDS)
METHOD_VERDICTS = ("fit", "unfit")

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
CHECK_PREFIX = "U"   # ADR-0009: a recorded check ("Untersuchung"); P, K, C are taken
CLASSIFICATION_PREFIX = "Z"   # ADR-0010: a checkability classification ("Zuordnung")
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
    # ADR-0009 E6: a claim about a method (its correctness for a class of claims)
    "CONCERNS_METHOD": (_CLAIM, frozenset({"method"})),
    # ADR-0009 E1: a new version of a method (methods are immutable)
    "SUPERSEDES": (frozenset({"method"}), frozenset({"method"})),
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
        "similarity_key",
        "idv",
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
        # task logistics are derived from the journal (ADR-0004 §3)
        "assigned_to",
        "created_by",
        "attempts",
        "result_reference",
        "origin",
        # check provenance and effect are derived (ADR-0009)
        "check_level",
        "suspended",
        "effective",
    }
)
