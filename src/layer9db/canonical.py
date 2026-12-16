"""Canonical serialisation, hashing and the claim identity function.

Claim identity follows the Layer-9 paper §12: ``claim_id = SHA256(canonical_form)``,
deterministic *within an identity-function version* (``spl_version``), not absolutely.

``spl-gw-1`` is the canonicalisation of the SPL reference gateway
(``Alexandria-Semantic-Projection-Layer/spl_gateway.py``: ``canonicalize_text`` /
``canonicalize_entities`` / ``hash_claim``), preceded by Unicode NFC normalisation.
It is *syntactic*: two different wordings of the same proposition get different ids.
Semantic normalisation (the SPL NLP backend) is not integrated yet; when it is, it becomes a new
``spl_version`` and the old ids stay valid via ``canonicalization_lineage``.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any

SPL_VERSION = "spl-gw-1"
GENESIS_HASH = "0" * 64


def canonical_json(obj: Any) -> str:
    """Deterministic JSON: sorted keys, no whitespace, UTF-8 kept."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data: str | bytes) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def canonicalize_text(text: str) -> str:
    """SPL ``canonicalize_text`` after NFC: lowercase, trim, collapse whitespace."""
    text = unicodedata.normalize("NFC", text)
    return re.sub(r"\s+", " ", text.strip().lower())


def canonicalize_entity(entity: str) -> str:
    """SPL ``canonicalize_entities``: also drops parenthetical annotations."""
    return canonicalize_text(re.sub(r"\s*\(.*?\)", "", entity))


def _scope_text(scope: Any) -> str:
    if not scope:
        return ""
    if isinstance(scope, str):
        return scope
    return canonical_json(scope)


def canonical_form(
    statement: str,
    *,
    subject: str | None = None,
    predicate: str | None = None,
    obj: str | None = None,
    scope: Any = None,
) -> str:
    """The normalised proposition that is hashed into ``claim_id``.

    Structured claims (subject, predicate, object all given) use the SPL ``hash_claim`` layout
    ``subject|predicate|object|scope``, so their ids match the SPL gateway. Free-text claims use
    ``text:<statement>|<scope>``.
    """
    scope_c = canonicalize_text(_scope_text(scope))
    if subject and predicate and obj:
        return "|".join(
            (
                canonicalize_entity(subject),
                canonicalize_text(predicate),
                canonicalize_entity(obj),
                scope_c,
            )
        )
    return f"text:{canonicalize_text(statement)}|{scope_c}"


def claim_id(form: str) -> str:
    return "sha256:" + sha256_hex(form)
