"""Append-only, hash-chained operation journal (the source of truth).

One operation per line, canonical JSON. Each record carries ``prev`` (the previous record's hash)
and ``hash = SHA256(prev + canonical(record without hash))``. Altering any past line breaks every
later hash. Each record hashes only itself — there is no whole-state hash per event, so writing
and replaying are O(n), not O(n²) (the failure mode of Joni's JSON store).
"""

from __future__ import annotations

import json
import os
from collections import deque
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .canonical import GENESIS_HASH, canonical_json, sha256_hex

JOURNAL_VERSION = 1


class JournalError(Exception):
    """The journal is unreadable or its hash chain does not verify."""


def record_hash(record: dict[str, Any]) -> str:
    core = {k: v for k, v in record.items() if k != "hash"}
    return sha256_hex(record["prev"] + canonical_json(core))


def seal_record(record: dict[str, Any], prev: str) -> dict[str, Any]:
    record = dict(record)
    record["v"] = JOURNAL_VERSION
    record["prev"] = prev
    record.pop("hash", None)
    record["hash"] = record_hash(record)
    return record


class Journal:
    def __init__(self, path: Path):
        self.path = Path(path)

    def exists(self) -> bool:
        return self.path.exists() and self.path.stat().st_size > 0

    def records(self) -> Iterator[dict[str, Any]]:
        if not self.path.exists():
            return
        with self.path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    raise JournalError(f"line {lineno}: not valid JSON ({exc})") from exc

    def verify(self) -> tuple[int, str]:
        """Check every link of the chain. Returns (count, head_hash)."""
        prev = GENESIS_HASH
        n = 0
        for n, rec in enumerate(self.records(), start=1):
            if rec.get("seq") != n:
                raise JournalError(f"record {n}: seq is {rec.get('seq')!r}, expected {n}")
            if rec.get("prev") != prev:
                raise JournalError(f"record {n}: prev hash does not match record {n - 1}")
            if record_hash(rec) != rec.get("hash"):
                raise JournalError(f"record {n}: content does not match its hash (tampered?)")
            prev = rec["hash"]
        return n, prev

    def head(self) -> tuple[int, str]:
        """(seq, hash) of the last record without full verification."""
        tail = deque(self.records(), maxlen=1)
        if not tail:
            return 0, GENESIS_HASH
        return tail[0]["seq"], tail[0]["hash"]

    def append(self, record: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = canonical_json(record) + "\n"
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())
