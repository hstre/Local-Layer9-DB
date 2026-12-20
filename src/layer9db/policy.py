"""EPC — Epistemic Policy Core (Layer-9 paper §5.4), local rule set.

Deterministic rules only. The boundary that defines the system:

* An operation whose identity chain contains an LLM is a *proposal*: it may add claims, links,
  support, challenges, forks, refinements and notes — all of which land as ``proposed``.
* Review operations (submit_review, objections, extraction checks, attempts) are open to every
  identity. They never set a status: ``rules.derive`` computes it (ADR-0001 W1). Who reviewed is
  taken from the identity chain, never from the payload.
* Governance operations (accept, reject, deprecate, unlink, branch resolution, review-round
  administration, release, source amendments, rule sets, external confirmations, registering
  identities) require a chain of humans only. No operation sets ``validated``.
"""

from __future__ import annotations

# Paper §10.13 Branch Containment Policy.
D_MAX = 7
DISPUTE_CLUSTER_MIN = 12

PROPOSAL_OPS = frozenset(
    {
        "claim", "create", "link", "support", "challenge", "fork", "refine", "annotate",
        # scientific review (ADR-0001 §2): any identity may review; the status is derived
        "submit_review", "raise_objection", "respond_objection", "check_extraction",
        "record_attempt",
        # checks executed outside the engine and their independent examination (ADR-0009)
        "record_check", "check_formalization", "check_witness",
        # checkability and method fitness (ADR-0010): planning, not review of the claim
        "classify_check", "examine_method",
        # research logistics (ADR-0004 §3): open to every identity; results are ordinary ops
        "task_create", "task_claim", "task_renew", "task_release", "task_submit",
        # commit-reveal (ADR-0005 §3): a sealed initial review
        "commit_review",
        # ADR-0016 (generation 13): provenance of a relation and its counter-check
        "amend_link_provenance", "review_link",
    }
)
# Regular procedure steps that may run without a human (ADR-0005 §4): a human-only chain, or a
# tool identity a human registered with ``automation: true`` acting alone. They only carry out
# transitions whose conditions the engine checks itself; exceptions stay governance.
AUTOMATION_OPS = frozenset({"auto_advance", "disclose_round", "report_review_failure"})
GOVERNANCE_OPS = frozenset(
    {
        "register_identity", "accept", "reject", "deprecate", "unlink", "resolve_branch",
        # administrative authority (ADR-0001 §2): never a review, never sets a status
        "open_review", "advance_review", "abort_review", "release", "amend_source", "set_ruleset",
        # ADR-0011 E5: a documented rule change for every claim (generation 10)
        "adopt_ruleset",
        "dismiss_objection", "record_external_confirmation", "task_cancel",
    }
)
ALL_OPS = PROPOSAL_OPS | GOVERNANCE_OPS | AUTOMATION_OPS

BRANCH_MERGE_POLICIES = (
    "NEVER",
    "ON_NEW_EVIDENCE",
    "ON_SCOPE_CHANGE",
    "ON_RULE_EXTENSION",
    "HUMAN_REVIEW_ONLY",
)
BRANCH_RESOLUTIONS = ("MERGED", "DEPRECATED", "ARCHIVED")
