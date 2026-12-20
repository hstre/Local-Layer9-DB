"""Canonical serialisation, hashing and the claim identity function.

Claim identity follows the Layer-9 paper §12: ``claim_id = SHA256(canonical_form)``,
deterministic *within an identity-function version*, not absolutely.

Two versions exist (ADR-0003 §1):

* ``spl-gw-1 + l9-claim-1`` (legacy): the SPL reference gateway's canonicalisation
  (``canonicalize_text`` / ``canonicalize_entities`` / ``hash_claim``) after NFC. It lowercases
  and drops parentheses and therefore merged scientifically different claims (finding F-4). It is
  kept to replay journal records written before ADR-0003 unchanged, and as the documented SPL
  mapping (``spl_compat_id``).
* ``l9-canon-2 + l9-claim-2`` (current): case-, symbol- and parenthesis-preserving; only
  typography is normalised. Every new journal record carries ``idv`` = the version it used.

Both are *syntactic*: different wordings of one proposition get different ids. Similar-looking
claims are found by ``similarity_key`` and reported as possible duplicates — never merged.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

SPL_VERSION = "spl-gw-1"
GENESIS_HASH = "0" * 64


def canonical_json(obj: Any) -> str:
    """Deterministic JSON: sorted keys, no whitespace, UTF-8 kept."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class DuplicateKeyError(ValueError):
    """A JSON object names a key twice. Only the key is reported, never a value."""


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for k, v in pairs:
        if k in seen:
            raise DuplicateKeyError(f"duplicate JSON key {k!r}: ambiguous, refused "
                                    "(the later value would silently replace the earlier)")
        seen[k] = v
    return seen


def loads_strict(text: str) -> Any:
    """``json.loads`` that refuses a key given twice in any object at any depth, also when the
    values are equal or the keys only coincide after decoding escapes (``"\\u0024e"`` = ``"$e"``).
    Same rule as the answer parser of ADR-0008 §5 (``research/prompts.py``, frozen there)."""
    return json.loads(text, object_pairs_hook=_no_duplicate_keys)


def sha256_hex(data: str | bytes) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


# ── legacy identity function: spl-gw-1 + l9-claim-1 (replay of old journal records only) ─────
#
# F-4 (ADR-0003): this function lowercases and drops parenthetical text. That merges claims that
# are scientifically different ("1 mW" / "1 MW", "x > 0" / "X > 0", "Paris (France)" /
# "Paris (Texas)"). It is kept *only* so that journal records written before ADR-0003 replay to
# exactly the state they produced, and as the SPL-gateway compatibility hash. New records use
# ``l9-claim-2``; the legacy form survives as a *similarity* key that may suggest a duplicate but
# never merges anything.


def canonicalize_text(text: str) -> str:
    """SPL ``canonicalize_text`` after NFC: lowercase, trim, collapse whitespace (legacy)."""
    text = unicodedata.normalize("NFC", text)
    return re.sub(r"\s+", " ", text.strip().lower())


def canonicalize_entity(entity: str) -> str:
    """SPL ``canonicalize_entities``: also drops parenthetical annotations (legacy)."""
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
    """Legacy (spl-gw-1) normalised proposition. Structured claims use the SPL ``hash_claim``
    layout ``subject|predicate|object|scope``, so their hash equals the SPL gateway's. This is
    the documented SPL mapping (``spl_compat_id``); it is not the Layer-9 identity any more."""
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


# ── l9-canon-2: case- and symbol-preserving canonicalisation (ADR-0003 §1) ────────────────────
#
# Only *typographic* variation is removed. Letters keep their case, parentheses and their content
# stay, units / chemical symbols / indices / operators stay as written. Rules, all of them listed:
#   1. Unicode NFC (canonical equivalence only; NOT NFKC — that would turn x² into x2, x₁ into x1).
#   2. A fixed table of typographic look-alikes (below): exotic spaces → space, zero-width
#      characters removed, U+2212 MINUS SIGN → '-', curly quotes → straight quotes, MICRO SIGN →
#      Greek mu (the same symbol in SI usage), typographic ligatures → letters.
#   3. Trim; runs of whitespace → one space.
#   4. No space next to the operators/brackets in _TIGHT ("x > 0" ≡ "x>0", "f (x)" ≡ "f(x)").
#      Hyphen-minus is deliberately NOT in _TIGHT: "a - b" vs "a -b" vs "a-b" stay apart (in prose
#      a hyphen is not an operator). When in doubt two separate claims are preferred.
# Everything else — including a trailing full stop — is significant.

_TYPO = {
    **dict.fromkeys(["\u00a0", "\u1680", "\u202f", "\u205f", "\u3000",
                     *(chr(c) for c in range(0x2000, 0x200B))], " "),
    **dict.fromkeys(["\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"], ""),
    "\u2212": "-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u00b5": "\u03bc",
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
}
_TYPO_TABLE = str.maketrans(_TYPO)
_TIGHT = r"=<>≤≥≠≈≡+×·*/^(),\[\]{};:|"
_TIGHT_RE = re.compile(rf"\s*([{_TIGHT}])\s*")

CANON_VERSION = "l9-canon-2"


def identity_text(text: str) -> str:
    """l9-canon-2 text canonicalisation: removes typography, never meaning (see rules above)."""
    text = unicodedata.normalize("NFC", text).translate(_TYPO_TABLE)
    text = re.sub(r"\s+", " ", text.strip())
    return _TIGHT_RE.sub(r"\1", text)


def _identity_value(value: Any) -> Any:
    if isinstance(value, str):
        return identity_text(value)
    if isinstance(value, dict):
        return {k: _identity_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_identity_value(v) for v in value]
    return value


def identity_scope(scope: Any) -> str:
    if not scope:
        return ""
    if isinstance(scope, str):
        return identity_text(scope)
    return canonical_json(_identity_value(scope))


def similarity_text(text: str) -> str:
    """Deliberately coarse key for *suggesting* possible duplicates: the legacy lowercasing plus
    dropped parentheses and operator spacing. Never used for identity or merging."""
    t = identity_text(re.sub(r"\s*\(.*?\)", "", text))
    return t.lower()


# ── identity function versions ─────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class IdentityFunction:
    """One version of the claim identity function. A journal record carries the version it was
    written under (``idv``); records without it are pre-ADR-0003 and replay under l9-claim-1."""

    version: str
    canon_version: str
    text: Callable[[str], str]
    entity: Callable[[str], str]
    scope: Callable[[Any], str]
    key_tag: str  # appended to dedupe-key prefixes, so keys of different versions never collide

    @property
    def lineage(self) -> str:
        return f"{self.canon_version}+{self.version}"

    def key(self, ntype: str, text: str) -> str:
        return f"{ntype}{self.key_tag}:{self.text(text)}"

    def proposition_form(self, statement: str, *, subject: str | None = None,
                         predicate: str | None = None, obj: str | None = None) -> str:
        """The bare proposition, without scope or premises."""
        return self.canonical_form(statement, subject=subject, predicate=predicate, obj=obj)

    def canonical_form(self, statement: str, *, subject: str | None = None,
                       predicate: str | None = None, obj: str | None = None,
                       scope: Any = None) -> str:
        scope_c = self.scope(scope)
        if subject and predicate and obj:
            return "|".join((self.entity(subject), self.text(predicate), self.entity(obj),
                             scope_c))
        return f"text:{self.text(statement)}|{scope_c}"

    def claim_identity(self, proposition_id: str, *, scope: Any, assumptions: Any,
                       definitions: Any, conditions: Any) -> str:
        """The claim *under its premises*: proposition + scope + assumptions + definitions +
        model/approximation conditions. Order of assumptions and definitions is irrelevant and
        duplicates collapse (sorted sets of canonical texts)."""
        return canonical_json({
            "v": self.version,
            "proposition": proposition_id,
            "scope": self.scope(scope),
            "assumptions": sorted(set(assumptions)),
            "definitions": sorted(set(definitions)),
            "conditions": _identity_value(conditions or {}) if self.version != "l9-claim-1"
            else (conditions or {}),
        })


LEGACY_IDENTITY = IdentityFunction(
    version="l9-claim-1", canon_version=SPL_VERSION, text=canonicalize_text,
    entity=canonicalize_entity, scope=lambda s: canonicalize_text(_scope_text(s)), key_tag="",
)
IDENTITY = IdentityFunction(
    version="l9-claim-2", canon_version=CANON_VERSION, text=identity_text, entity=identity_text,
    scope=identity_scope, key_tag="@2",
)
IDENTITY_VERSION = IDENTITY.version
IDENTITY_FUNCTIONS = {f.version: f for f in (LEGACY_IDENTITY, IDENTITY)}


def identity_function(version: str | None) -> IdentityFunction:
    """The identity function a journal record was written under (absent → legacy)."""
    if version is None:
        return LEGACY_IDENTITY
    try:
        return IDENTITY_FUNCTIONS[version]
    except KeyError:
        raise ValueError(f"unknown identity function version {version!r}") from None


def proposition_form(statement: str, *, subject: str | None = None,
                     predicate: str | None = None, obj: str | None = None) -> str:
    """Current-version proposition form."""
    return IDENTITY.proposition_form(statement, subject=subject, predicate=predicate, obj=obj)


def similarity_key(statement: str, *, subject: str | None = None, predicate: str | None = None,
                   obj: str | None = None) -> str:
    """Hash of the coarse similarity form (version-independent). Equal keys ⇒ *possible*
    duplicate, shown as a hint; identity is decided by ``claim_id`` alone."""
    if subject and predicate and obj:
        form = "|".join(similarity_text(x) for x in (subject, predicate, obj))
    else:
        form = "text:" + similarity_text(statement)
    return "sim:" + sha256_hex(form)[:32]


def spl_compat_id(statement: str, *, subject: str | None = None, predicate: str | None = None,
                  obj: str | None = None, scope: Any = None) -> str:
    """The SPL gateway's ``hash_claim`` id (spl-gw-1) — the documented mapping to SPL."""
    return claim_id(canonical_form(statement, subject=subject, predicate=predicate, obj=obj,
                                   scope=scope))
