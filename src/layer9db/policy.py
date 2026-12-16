"""EPC — Epistemic Policy Core (Layer-9 paper §5.4), local rule set.

Deterministic rules only. The boundary that defines the system:

* An operation whose identity chain contains an LLM is a *proposal*: it may add claims, links,
  support, challenges, forks, refinements and notes — all of which land as ``proposed``.
* Governance operations (accept, reject, validate, seal, flag, deprecate, unlink, branch
  resolution, registering identities) require a chain of humans only. There is deliberately no
  path by which an LLM confirms, seals or merges anything.
"""

from __future__ import annotations

# Paper §10.13 Branch Containment Policy.
D_MAX = 7
DISPUTE_CLUSTER_MIN = 12

# Paper §10.18: high-impact claims need validation provenance from >= 2 model families to seal.
SEAL_MIN_MODEL_FAMILIES = 2

PROPOSAL_OPS = frozenset(
    {"claim", "create", "link", "support", "challenge", "fork", "refine", "annotate"}
)
GOVERNANCE_OPS = frozenset(
    {
        "register_identity",
        "accept",
        "reject",
        "deprecate",
        "unlink",
        "validate",
        "seal",
        "flag",
        "unflag",
        "resolve_branch",
    }
)
ALL_OPS = PROPOSAL_OPS | GOVERNANCE_OPS

BRANCH_MERGE_POLICIES = (
    "NEVER",
    "ON_NEW_EVIDENCE",
    "ON_SCOPE_CHANGE",
    "ON_RULE_EXTENSION",
    "HUMAN_REVIEW_ONLY",
)
BRANCH_RESOLUTIONS = ("MERGED", "DEPRECATED", "ARCHIVED")
