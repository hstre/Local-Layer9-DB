"""MIVP 2.1 hash layers for actor identity (Layer-9 paper §5.5, §10.8).

Only the hash *layout* of MIVP §3 is implemented here:

    PH  = SHA256(0x02 || "MIVP-POLICY-V1"  || 0x00 || canonical_policy_json)
    RH  = SHA256(0x03 || "MIVP-RUNTIME-V1" || 0x00 || canonical_runtime_json)
    CIH = SHA256(0x04 || "MIVP-CIH-V1"     || 0x00 || MH || PH || RH)

A real Model Hash (Appendix A, Merkle root over weight files) is only computable for models
whose weights we hold. For hosted chat models we can only build a **declared** identity: the
MH is a placeholder derived from the *declared* model name. Such an identity proves nothing
about which model actually answered — it records the configuration we were told we used, so
that configuration changes become visible and the seal diversity rule (paper §10.18) can be
applied at the level of declared model families. ``verification`` says which case applies.
"""

from __future__ import annotations

import hashlib
from typing import Any

from .canonical import canonical_json

VERIFICATION_LEVELS = ("unverified", "declared", "soft", "strong")
IDENTITY_KINDS = ("human", "llm", "tool")


def _h(*parts: bytes) -> bytes:
    return hashlib.sha256(b"".join(parts)).digest()


def policy_hash(policy: dict[str, Any]) -> str:
    return _h(b"\x02", b"MIVP-POLICY-V1", b"\x00", canonical_json(policy).encode()).hex()


def runtime_hash(runtime: dict[str, Any]) -> str:
    return _h(b"\x03", b"MIVP-RUNTIME-V1", b"\x00", canonical_json(runtime).encode()).hex()


def composite_instance_hash(mh: str, ph: str, rh: str) -> str:
    return _h(b"\x04", b"MIVP-CIH-V1", b"\x00", bytes.fromhex(mh), bytes.fromhex(ph),
              bytes.fromhex(rh)).hex()


def declared_model_hash(model_name: str) -> str:
    """Placeholder MH for a hosted model: NOT a Merkle root over weights."""
    return _h(b"\x01", b"L9-DECLARED-MODEL-V1", b"\x00", model_name.encode()).hex()


def declared_identity(
    model_name: str,
    *,
    policy: dict[str, Any] | None = None,
    runtime: dict[str, Any] | None = None,
) -> dict[str, str]:
    """MH/PH/RH/CIH for a hosted model whose identity is only declared, never attested."""
    mh = declared_model_hash(model_name)
    ph = policy_hash(policy or {})
    rh = runtime_hash(runtime or {})
    return {"mh": mh, "ph": ph, "rh": rh, "cih": composite_instance_hash(mh, ph, rh),
            "verification": "declared"}
