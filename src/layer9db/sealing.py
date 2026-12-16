"""Commit-reveal for blind reviews (ADR-0005 §3).

A reviewer in a *sealed* round does not journal its review. It journals

* a **commitment** — SHA-256 over a canonical record that binds the claim version, the round,
  the reviewer, the round's packet hash, the review itself and a fresh 256-bit nonce, and
* a **ciphertext** — the review and the nonce, encrypted to the node's reveal public key with
  HPKE (RFC 9180; X25519, HKDF-SHA256, ChaCha20-Poly1305 via pyca/cryptography), padded to
  1 KiB buckets so the length says little about the content. The HPKE ``info`` binds the same
  context, so a ciphertext cannot be replayed into another round or attributed to another
  reviewer.

Only the reveal process holds the private key. At disclosure it decrypts in memory, checks every
commitment, and journals the plaintext reviews in one operation; the engine recomputes each
commitment and refuses any mismatch. Nothing here decides anything about the claim.

The engine needs only :func:`commitment` (hashing); the ``cryptography`` import is deferred so
that replaying a journal never requires the key or the library.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import secrets
from pathlib import Path
from typing import Any

from .canonical import canonical_json, sha256_hex

COMMIT_VERSION = "l9-commit-1"
PAD = 1024                      # plaintext bucket size (bytes)
HPKE_OVERHEAD = 32 + 16         # X25519 encapsulated key + Poly1305 tag
MAX_CIPHERTEXT = 64 * 1024      # a review larger than this is refused
PRIVATE_ENV = "L9_REVEAL_PRIVATE_KEY"
PUBLIC_ENV = "L9_REVEAL_PUBLIC_KEY"
PUBLIC_FILE = Path("config") / "reveal_public_key.txt"
_PRIV_TAG, _PUB_TAG = "l9-x25519-private:", "l9-x25519-public:"
COMMITMENT_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
NONCE_RE = re.compile(r"^[0-9a-f]{64}$")


class SealError(Exception):
    """A ciphertext could not be opened or does not match its commitment. Never carries
    plaintext: the message names only what failed."""


# ── binding ───────────────────────────────────────────────────────────────────────────────────

def context(claim_version: str, round_: str, reviewer: str, packet_hash: str) -> dict[str, str]:
    return {"v": COMMIT_VERSION, "claim_version": claim_version, "round": round_,
            "reviewer": reviewer, "packet_hash": packet_hash}


def info(ctx: dict[str, str]) -> bytes:
    """HPKE ``info``: the binding context (without the review)."""
    return canonical_json(ctx).encode()


def new_nonce() -> str:
    """256 bits from the operating system's CSPRNG (``secrets``), hex-encoded."""
    return secrets.token_hex(32)


def commitment(ctx: dict[str, str], review: dict[str, Any], nonce: str) -> str:
    if not isinstance(nonce, str) or not NONCE_RE.match(nonce):
        raise SealError("nonce must be 64 hex digits")
    return "sha256:" + sha256_hex(canonical_json({**ctx, "review": review, "nonce": nonce}))


# ── keys ──────────────────────────────────────────────────────────────────────────────────────

def _x25519():
    from cryptography.hazmat.primitives.asymmetric import x25519
    return x25519


def _hpke_suite():
    from cryptography.hazmat.primitives import hpke
    return hpke.Suite(hpke.KEM.X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.CHACHA20_POLY1305)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    text = text.strip()
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (binascii.Error, ValueError) as exc:
        raise SealError("not base64") from exc


def generate_keypair() -> tuple[str, str]:
    """(private, public) as text. The private text must go straight into a secret store."""
    from cryptography.hazmat.primitives import serialization as s
    x = _x25519()
    priv = x.X25519PrivateKey.generate()
    raw_priv = priv.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())
    raw_pub = priv.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    return _PRIV_TAG + _b64(raw_priv), _PUB_TAG + _b64(raw_pub)


def public_key(text: str):
    text = text.strip()
    if not text.startswith(_PUB_TAG):
        raise SealError(f"a reveal public key starts with {_PUB_TAG!r}")
    raw = _unb64(text[len(_PUB_TAG):])
    if len(raw) != 32:
        raise SealError("a reveal public key has 32 bytes")
    return _x25519().X25519PublicKey.from_public_bytes(raw)


def private_key(text: str):
    text = text.strip()
    if not text.startswith(_PRIV_TAG):
        # never echo the value
        raise SealError(f"the reveal private key does not start with {_PRIV_TAG!r}")
    raw = _unb64(text[len(_PRIV_TAG):])
    if len(raw) != 32:
        raise SealError("the reveal private key has the wrong length")
    return _x25519().X25519PrivateKey.from_private_bytes(raw)


def public_key_text(priv) -> str:
    from cryptography.hazmat.primitives import serialization as s
    return _PUB_TAG + _b64(priv.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw))


def load_public_key(root: str | Path = ".") -> str | None:
    """Public key text: ``$L9_REVEAL_PUBLIC_KEY``, else ``config/reveal_public_key.txt``."""
    if os.environ.get(PUBLIC_ENV):
        return os.environ[PUBLIC_ENV].strip()
    f = Path(root) / PUBLIC_FILE
    return f.read_text().strip() if f.exists() else None


def load_private_key_from_env():
    """The private key, from the environment only (a CI secret or the local keychain via env).
    Returns ``None`` if absent. Never written anywhere by this code."""
    text = os.environ.get(PRIVATE_ENV)
    return private_key(text) if text else None


# ── seal / open ──────────────────────────────────────────────────────────────────────────────

def _pad(data: bytes) -> bytes:
    body = len(data).to_bytes(4, "big") + data
    return body + b"\0" * (-len(body) % PAD)


def _unpad(data: bytes) -> bytes:
    if len(data) < 4 or len(data) % PAD:
        raise SealError("bad padding")
    n = int.from_bytes(data[:4], "big")
    if n > len(data) - 4 or any(data[4 + n:]):
        raise SealError("bad padding")
    return data[4:4 + n]


def seal(public_key_text_: str, ctx: dict[str, str], review: dict[str, Any],
         nonce: str | None = None) -> dict[str, str]:
    """What a reviewer journals: ``{commitment, ciphertext}``. The plaintext stays in memory."""
    nonce = nonce or new_nonce()
    plain = _pad(canonical_json({"review": review, "nonce": nonce}).encode())
    ct = _hpke_suite().encrypt(plain, public_key(public_key_text_), info=info(ctx))
    return {"commitment": commitment(ctx, review, nonce), "ciphertext": _b64(ct)}


def ciphertext_shape_ok(text: Any) -> bool:
    """Engine-side plausibility (no key needed): base64, padded bucket size, size limit."""
    if not isinstance(text, str) or not text:
        return False
    try:
        raw = _unb64(text)
    except SealError:
        return False
    body = len(raw) - HPKE_OVERHEAD
    return body > 0 and body % PAD == 0 and len(raw) <= MAX_CIPHERTEXT


def open_sealed(priv, ctx: dict[str, str], ciphertext: str,
                expected_commitment: str) -> tuple[dict[str, Any], str]:
    """Decrypt and verify. Raises :class:`SealError` on any failure — a missing, truncated,
    altered or misattributed ciphertext can never yield a review."""
    from cryptography.exceptions import InvalidTag
    if not ciphertext_shape_ok(ciphertext):
        raise SealError("ciphertext missing or malformed")
    try:
        plain = _hpke_suite().decrypt(_unb64(ciphertext), priv, info=info(ctx))
    except (InvalidTag, ValueError) as exc:
        raise SealError("decryption failed (wrong key, wrong context or altered ciphertext)") \
            from exc
    try:
        obj = json.loads(_unpad(plain))
        review, nonce = obj["review"], obj["nonce"]
    except (ValueError, KeyError, TypeError) as exc:
        raise SealError("decrypted content is not a sealed review") from exc
    if not isinstance(review, dict):
        raise SealError("decrypted content is not a sealed review")
    if commitment(ctx, review, nonce) != expected_commitment:
        raise SealError("commitment mismatch")
    return review, nonce
