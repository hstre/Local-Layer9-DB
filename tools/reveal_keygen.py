"""Generate the reveal key pair for sealed review rounds (ADR-0005 §3).

Run this ONLY in a private, short-lived environment you control (a GitHub Codespace of this
repository that you delete afterwards, or later your own Mac). Never in a CI log, never in a
chat.

    python tools/reveal_keygen.py

What it does:

1. generates an X25519 key pair in memory (pyca/cryptography, OS randomness);
2. writes the PUBLIC key to config/reveal_public_key.txt (safe to commit and to share);
3. stores the PRIVATE key, if possible without ever displaying it, with
   ``gh secret set L9_REVEAL_PRIVATE_KEY --env l9-reveal`` (input via stdin). If that is not
   possible, it shows the private key ONCE, so you can paste it into the secret form yourself;
   it is never written to a file.

Options: ``--show`` skips the ``gh`` attempt and shows the private key for manual copying.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from layer9db import sealing  # noqa: E402

SECRET = sealing.PRIVATE_ENV
ENVIRONMENT = "l9-reveal"


def _gh_set(priv: str) -> bool:
    if shutil.which("gh") is None:
        return False
    try:
        r = subprocess.run(["gh", "secret", "set", SECRET, "--env", ENVIRONMENT],
                           input=priv, text=True, capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--show", action="store_true",
                    help="show the private key once instead of trying gh secret set")
    args = ap.parse_args(argv)
    target = ROOT / sealing.PUBLIC_FILE
    if target.exists():
        print(f"{target.relative_to(ROOT)} exists already. Delete it first if you really want a "
              "new key pair (sealed rounds still open under the old key could no longer be "
              "disclosed).", file=sys.stderr)
        return 1
    priv, pub = sealing.generate_keypair()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(pub + "\n")
    print(f"public key written to {target.relative_to(ROOT)}:\n  {pub}\n")
    if not args.show and _gh_set(priv):
        print(f"private key stored as secret {SECRET} in environment {ENVIRONMENT} "
              "(never displayed).")
    else:
        if not args.show:
            print("gh secret set was not possible here (no gh, or no permission).")
        print("\nPRIVATE KEY — copy it into the secret form now, then clear this terminal.")
        print(f"Secret name: {SECRET}   Environment: {ENVIRONMENT}")
        print("Never paste it into a chat, an issue, a commit or a file.\n")
        print(priv)
        print()
    del priv
    print("Next: commit config/reveal_public_key.txt, then delete this Codespace.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
