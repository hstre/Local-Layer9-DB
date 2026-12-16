"""Check that the reveal private key (from the environment) matches the committed public key.

Prints only "match", "mismatch" or "no key" — never any key material. Exit 1 on mismatch.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from layer9db import sealing  # noqa: E402


def main() -> int:
    try:
        priv = sealing.load_private_key_from_env()
    except sealing.SealError as exc:
        print(f"reveal key unusable: {exc}")
        return 1
    if priv is None:
        print("no key: sealed rounds will not be disclosed in this run")
        return 0
    pub = sealing.load_public_key(ROOT)
    if pub is None:
        print(f"mismatch: {sealing.PUBLIC_FILE} is missing")
        return 1
    ok = sealing.public_key_text(priv) == pub
    print("match" if ok else "mismatch: the secret does not belong to the committed public key")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
