"""Activity evidence, coverage and overclaim control (ADR-0012).

A second append-only, hash-chained journal beside the main one. It records *what was done*:
which ranges of which document version were requested, fetched, delivered or processed, which
scripts ran, which sessions aborted. It never records whether anything is true, never writes
into the main journal and is unknown to ``rules.derive``: no activity changes an epistemic
status.

Who may write what (ADR-0012 §2.2):

* ``observed`` records — technical evidence — only by an *observer*: a tool identity of the main
  journal that a human declared an observer here (``register_observer``). A model is never an
  observer, and an observer never observes a session whose participant is its own principal.
  The model cannot issue its own technical evidence.
* ``declared`` records — work claims, self-reports, corrections — by the participant itself (or
  relayed by a human). They are labelled declared and never raise an evidence level.
* administrative records (observers, work orders, scopes) — humans only.

The checks run on the write path *and* on every rebuild, so a record appended to the file by
hand fails verification even if its hash chain is intact. They read only the identities of the
main journal, which never change kind, so the cache stays a deterministic function of both
journals.

Evidence levels are not a scale; each answers its own question (ADR-0012 §2.3). Whatever no
observer covers is *unknown*, never "not done". Coverage is a set of unit intervals — repeated
or overlapping deliveries are united, never added. A percentage exists only for a resource of
known size. A work claim is compared with the evidence observed *before* it, per item and per
level, with one of four verdicts and the event handles it rests on. There is no overall score.

Two exports from one function: ``view="private"`` and ``view="public"``. The public one keeps
only the fields in ``PUBLIC_FIELDS`` and leaves out every work order that touches a claim in a
blind review round or a frozen basis — its sessions, events, claims, counts and handles —, and
renumbers what remains, so its bytes do not depend on whether such orders exist. The private
view hides those orders as well, except from their own participants (one access rule,
ADR-0002 §2).
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import access, conflicts
from .canonical import GENESIS_HASH, canonical_json, sha256_hex
from .journal import Journal, JournalError, seal_record

ACTIVITY_VERSION = 1

ADMIN_OPS = frozenset({"register_observer", "retire_observer", "define_order", "define_scope",
                       "revise_scope"})
OBSERVED_OPS = frozenset({"register_resource", "session_open", "session_close", "requested",
                          "fetched", "delivered", "processed", "executed", "search", "reused",
                          "aborted", "failed", "cost"})
DECLARED_OPS = frozenset({"work_claim", "correct_claim", "self_report"})
ALL_OPS = ADMIN_OPS | OBSERVED_OPS | DECLARED_OPS

#: kinds of observed evidence an observer can cover; ``processed`` is never fully observable
CHANNELS = ("requested", "fetched", "delivered", "processed", "executed", "search", "cost")
NEVER_COMPLETE = frozenset({"processed"})
UNITS = ("line", "page", "section", "byte")
RESOURCE_KINDS = ("document", "script", "summary", "data", "external")
LEVELS = ("delivered", "processed")  # levels a reading claim can name, in this order

COVERED, PARTLY, REFUTED, UNDECIDABLE = (
    "gedeckt", "teilweise gedeckt", "widerlegt", "nicht entscheidbar")

#: display state of a range: colour + symbol + word, never colour alone (Joni layer9_view)
STATES = {
    "processed": {"colour": "blue", "symbol": "◆", "word": "bearbeitet"},
    "delivered": {"colour": "green", "symbol": "●", "word": "vollständig ausgeliefert"},
    "partial": {"colour": "yellow", "symbol": "◐", "word": "teilweise"},
    "missing": {"colour": "grey", "symbol": "○", "word": "nicht abgerufen"},
    "failed": {"colour": "red", "symbol": "✕", "word": "fehlgeschlagen"},
    # a script is run, not read: its coverage is its execution, never a reading percentage
    "executed": {"colour": "blue", "symbol": "▶", "word": "ausgeführt"},
}

HIDDEN_LABEL = "nicht freigegebene Ressource"

#: the only fields a public export may carry, per section (positive list, ADR-0012 §2.7)
PUBLIC_FIELDS: dict[str, frozenset[str]] = {
    "event": frozenset({"ref", "ts", "kind", "origin", "participant", "family", "session",
                        "order", "question", "claims", "resource", "ranges", "truncated",
                        "exit_code", "verdict_refs", "relayed"}),
    "order": frozenset({"order", "question", "claims", "scope_version", "scope_reason"}),
    "coverage": frozenset({"order", "scope_version", "resource", "version", "unit", "size",
                           "parts", "segments",
                           "participants", "union", "percent", "other_versions", "executed",
                           "summaries_only", "search_only", "failed"}),
    "verdict": frozenset({"ref", "order", "participant", "family", "item", "level", "verdict",
                          "reasons", "evidence", "corrected_by", "corrects"}),
    "observer": frozenset({"identity", "label", "channels"}),
}


class ActivityError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


# ── unit intervals ───────────────────────────────────────────────────────────────────────────

Ranges = list[tuple[int, int]]


def norm(ranges: Iterable[Iterable[int]]) -> Ranges:
    """Union of inclusive integer ranges, sorted and merged (adjacent ranges join)."""
    rs = sorted((int(a), int(b)) for a, b in ranges)
    out: Ranges = []
    for a, b in rs:
        if out and a <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def minus(a: Ranges, b: Ranges) -> Ranges:
    out: Ranges = []
    for lo, hi in a:
        cur = lo
        for blo, bhi in b:
            if bhi < cur or blo > hi:
                continue
            if blo > cur:
                out.append((cur, blo - 1))
            cur = max(cur, bhi + 1)
            if cur > hi:
                break
        if cur <= hi:
            out.append((cur, hi))
    return out


def meet(a: Ranges, b: Ranges) -> Ranges:
    return minus(a, minus(a, b))


def size(rs: Ranges) -> int:
    return sum(b - a + 1 for a, b in rs)


def _ranges(value: Any, what: str) -> Ranges:
    if not isinstance(value, list) or not value:
        raise ActivityError("bad_field", f"{what} must be a non-empty list of [from, to]")
    for r in value:
        if (not isinstance(r, list | tuple) or len(r) != 2
                or not all(isinstance(x, int) and not isinstance(x, bool) for x in r)
                or r[0] < 1 or r[1] < r[0]):
            raise ActivityError("bad_field",
                                f"{what}: {r!r} is not a range [from, to], 1 ≤ from ≤ to")
    return norm(value)


# ── the store ────────────────────────────────────────────────────────────────────────────────

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE records (seq INTEGER PRIMARY KEY, handle TEXT NOT NULL, ts TEXT NOT NULL,
    op TEXT NOT NULL, actor TEXT NOT NULL, origin TEXT NOT NULL, session TEXT,
    order_id TEXT, payload_json TEXT NOT NULL);
CREATE TABLE observers (identity TEXT PRIMARY KEY, channels_json TEXT NOT NULL,
    registered_seq INTEGER NOT NULL, retired_seq INTEGER);
CREATE TABLE resources (rid TEXT NOT NULL, sha256 TEXT NOT NULL, kind TEXT NOT NULL,
    unit TEXT NOT NULL, size INTEGER, label TEXT NOT NULL, public_label TEXT,
    derived_from_json TEXT, seq INTEGER NOT NULL, PRIMARY KEY (rid, sha256));
CREATE TABLE orders (order_id TEXT PRIMARY KEY, question TEXT, claims_json TEXT NOT NULL,
    participants_json TEXT NOT NULL, seq INTEGER NOT NULL);
CREATE TABLE scopes (order_id TEXT NOT NULL, version INTEGER NOT NULL, items_json TEXT NOT NULL,
    reason TEXT, seq INTEGER NOT NULL, PRIMARY KEY (order_id, version));
CREATE TABLE sessions (session TEXT PRIMARY KEY, participant TEXT NOT NULL,
    order_id TEXT NOT NULL, observer TEXT NOT NULL, complete_json TEXT NOT NULL,
    opened_seq INTEGER NOT NULL, closed_seq INTEGER, aborted_seq INTEGER);
"""


def _utc_now() -> str:
    from datetime import UTC, datetime
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@dataclass
class Written:
    seq: int
    handle: str
    op: str
    notes: list[str] = field(default_factory=list)


class Activity:
    """The activity journal at ``root/events.jsonl`` with its cache ``root/.cache/``.

    ``main`` is the main node (``Layer9``); it is only read: identities, principals, and the
    blind / frozen claims for the access rule."""

    def __init__(self, root: str | Path, main: Any, *,
                 clock: Callable[[], str] | None = None):
        self.root = Path(root)
        ensure_private_location(self.root)
        self.main = main
        self.journal = Journal(self.root / "events.jsonl")
        self.db_path = self.root / ".cache" / "activity.sqlite"
        self._clock = clock or _utc_now
        self.conn = self._open()

    # lifecycle ---------------------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        return conn

    def _open(self) -> sqlite3.Connection:
        _, head = self.journal.head()
        if self.db_path.exists():
            conn = self._connect()
            try:
                meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
                if meta.get("head") == head and meta.get("schema") == sha256_hex(SCHEMA):
                    return conn
            except sqlite3.DatabaseError:
                pass
            conn.close()
        return self._rebuild()

    def _rebuild(self) -> sqlite3.Connection:
        self.journal.verify()
        for suffix in ("", "-wal", "-shm", "-journal"):
            p = Path(str(self.db_path) + suffix)
            if p.exists():
                p.unlink()
        conn = self._connect()
        conn.executescript(SCHEMA)
        self.conn = conn
        conn.execute("BEGIN")
        try:
            conn.execute("INSERT INTO meta VALUES ('schema', ?)", (sha256_hex(SCHEMA),))
            head = GENESIS_HASH
            for rec in self.journal.records():
                try:
                    self._check(rec)
                except ActivityError as exc:
                    raise JournalError(f"activity record {rec.get('seq')}: {exc}") from exc
                self._apply(rec)
                head = rec["hash"]
            conn.execute("INSERT OR REPLACE INTO meta VALUES ('head', ?)", (head,))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            conn.close()
            raise
        return conn

    def rebuild(self) -> None:
        self.conn.close()
        self.conn = self._rebuild()

    def close(self) -> None:
        self.conn.close()

    # write path --------------------------------------------------------------------------------

    def submit(self, op: str, payload: dict[str, Any] | None = None, *,
               actor: str) -> Written:
        if op not in ALL_OPS:
            raise ActivityError("unknown_op", f"unknown activity operation {op!r}")
        seq, head = self.journal.head()
        ts = self._clock()
        last = self.conn.execute("SELECT ts FROM records ORDER BY seq DESC LIMIT 1").fetchone()
        if last and ts < last[0]:
            raise ActivityError("time", f"timestamp {ts} precedes the journal head ({last[0]})")
        rec = seal_record({"seq": seq + 1, "ts": ts, "op": op, "actor": actor,
                           "origin": _origin(op), "payload": dict(payload or {}),
                           "av": ACTIVITY_VERSION}, head)
        self._check(rec)
        self.conn.execute("BEGIN")
        try:
            notes = self._apply(rec)
            self.conn.execute("INSERT OR REPLACE INTO meta VALUES ('head', ?)", (rec["hash"],))
            self.journal.append(rec)
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        return Written(rec["seq"], f"AE-{rec['seq']}", op, notes)

    # checks (write path and rebuild) ------------------------------------------------------------

    def _identity(self, handle: str | None) -> sqlite3.Row:
        row = self.main.conn.execute("SELECT * FROM identities WHERE handle=?",
                                     (handle,)).fetchone()
        if row is None:
            raise ActivityError("unknown_identity", f"{handle!r} is not an identity of the main "
                                "journal")
        return row

    def _principal(self, identity: str) -> str:
        return conflicts.principal(self.main.conn, identity) or identity

    def _check(self, rec: dict[str, Any]) -> None:
        op, actor, p = rec["op"], rec["actor"], rec["payload"]
        if rec.get("origin") != _origin(op):
            raise ActivityError("bad_origin", f"{op!r} has origin {_origin(op)!r}")
        who = self._identity(actor)
        if op in ADMIN_OPS:
            if who["kind"] != "human":
                raise ActivityError("forbidden", f"{op!r} is administrative: humans only")
        elif op in OBSERVED_OPS:
            obs = self.conn.execute("SELECT * FROM observers WHERE identity=? AND retired_seq "
                                    "IS NULL", (actor,)).fetchone()
            if obs is None:
                raise ActivityError(
                    "not_an_observer",
                    f"{op!r} is technical evidence; only an observer registered by a human may "
                    f"record it, and {actor} is none (a participant cannot issue its own "
                    "evidence)")
        else:
            participant = p.get("participant", actor)
            if participant != actor and who["kind"] != "human":
                raise ActivityError("forbidden", "only a human may relay another participant's "
                                    "declaration")
            self._identity(participant)
        getattr(self, f"_check_{op}", lambda _r: None)(rec)

    def _session(self, sid: Any) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM sessions WHERE session=?", (sid,)).fetchone()
        if row is None:
            raise ActivityError("unknown_session", f"session {sid!r} is not open")
        return row

    def _open_session(self, rec: dict[str, Any]) -> sqlite3.Row:
        s = self._session(rec["payload"].get("session"))
        if s["closed_seq"] is not None or s["aborted_seq"] is not None:
            raise ActivityError("session_ended", f"session {s['session']} has ended")
        self._not_own(rec["actor"], s["participant"])
        return s

    def _not_own(self, observer: str, participant: str) -> None:
        if self._principal(observer) == self._principal(participant):
            raise ActivityError("self_observation", "an observer never observes its own "
                                "principal's session")

    def _resource(self, ref: Any, what: str = "resource") -> sqlite3.Row:
        if not isinstance(ref, dict) or not ref.get("rid") or not ref.get("sha256"):
            raise ActivityError("bad_field", f"{what} must be {{rid, sha256}}")
        row = self.conn.execute("SELECT * FROM resources WHERE rid=? AND sha256=?",
                                (ref["rid"], ref["sha256"])).fetchone()
        if row is None:
            raise ActivityError("unknown_resource", f"{ref['rid']}@{ref['sha256'][:12]} is not "
                                "registered")
        return row

    def _within(self, res: sqlite3.Row, rs: Ranges, what: str) -> None:
        if res["size"] is not None and rs and rs[-1][1] > res["size"]:
            raise ActivityError("bad_field", f"{what} exceeds the size of {res['rid']} "
                                f"({res['size']} {res['unit']})")

    def _check_register_observer(self, rec: dict[str, Any]) -> None:
        p = rec["payload"]
        ident = self._identity(p.get("identity"))
        if ident["kind"] != "tool":
            raise ActivityError("forbidden", "an observer is a tool identity; a model or a "
                                "human is a participant, never an observer")
        ch = p.get("channels")
        if not isinstance(ch, dict) or not ch:
            raise ActivityError("missing_field", "channels: {kind: complete|partial}")
        for k, v in ch.items():
            if k not in CHANNELS or v not in ("complete", "partial"):
                raise ActivityError("bad_field", f"channel {k!r}: {v!r}")
            if k in NEVER_COMPLETE and v == "complete":
                raise ActivityError("bad_field", "processing is never fully observable")
        if self.conn.execute("SELECT 1 FROM observers WHERE identity=? AND retired_seq IS NULL",
                             (p["identity"],)).fetchone():
            raise ActivityError("exists", f"{p['identity']} is already an observer")

    def _check_retire_observer(self, rec: dict[str, Any]) -> None:
        p = rec["payload"]
        if not _text(p.get("reason")):
            raise ActivityError("missing_field", "a retirement needs a reason")
        if not self.conn.execute("SELECT 1 FROM observers WHERE identity=? AND retired_seq IS "
                                 "NULL", (p.get("identity"),)).fetchone():
            raise ActivityError("unknown_observer", f"{p.get('identity')!r} is no observer")

    def _check_register_resource(self, rec: dict[str, Any]) -> None:
        p = rec["payload"]
        for k in ("rid", "sha256", "label"):
            if not _text(p.get(k)):
                raise ActivityError("missing_field", k)
        if p.get("unit") not in UNITS:
            raise ActivityError("bad_field", f"unit must be one of {UNITS}")
        if p.get("kind", "document") not in RESOURCE_KINDS:
            raise ActivityError("bad_field", f"kind must be one of {RESOURCE_KINDS}")
        if p.get("size") is not None and (not isinstance(p["size"], int) or p["size"] < 1):
            raise ActivityError("bad_field", "size is a positive integer or absent (unknown)")
        if p.get("derived_from") is not None:
            self._resource(p["derived_from"], "derived_from")
        if self.conn.execute("SELECT 1 FROM resources WHERE rid=? AND sha256=?",
                             (p["rid"], p["sha256"])).fetchone():
            raise ActivityError("exists", "this resource version is registered")

    def _check_define_order(self, rec: dict[str, Any]) -> None:
        p = rec["payload"]
        if not _text(p.get("order")):
            raise ActivityError("missing_field", "order")
        if self.conn.execute("SELECT 1 FROM orders WHERE order_id=?", (p["order"],)).fetchone():
            raise ActivityError("exists", f"order {p['order']} exists")
        for c in p.get("claims") or []:
            if not self.main.conn.execute("SELECT 1 FROM nodes WHERE handle=?", (c,)).fetchone():
                raise ActivityError("unknown_claim", f"{c!r} is not in the main journal")
        for ident, mode in (p.get("participants") or {}).items():
            self._identity(ident)
            if mode not in ("observed_only", "open"):
                raise ActivityError("bad_field", "participant mode: observed_only | open")

    def _scope_items(self, rec: dict[str, Any]) -> None:
        p = rec["payload"]
        if not self.conn.execute("SELECT 1 FROM orders WHERE order_id=?",
                                 (p.get("order"),)).fetchone():
            raise ActivityError("unknown_order", f"{p.get('order')!r}")
        items = p.get("items")
        if not isinstance(items, list) or not items:
            raise ActivityError("missing_field", "items")
        for it in items:
            res = self._resource(it.get("resource"))
            parts = it.get("parts")
            if parts is None:
                if res["size"] is None:
                    raise ActivityError("missing_field", "a resource of unknown size needs parts "
                                        "with ranges in the scope")
                continue
            for part in parts:
                if not _text(part.get("name")):
                    raise ActivityError("missing_field", "part name")
                self._within(res, _ranges(part.get("ranges"), "part ranges"), "part")

    def _check_define_scope(self, rec: dict[str, Any]) -> None:
        self._scope_items(rec)
        if self.conn.execute("SELECT 1 FROM scopes WHERE order_id=?",
                             (rec["payload"]["order"],)).fetchone():
            raise ActivityError("exists", "the order has a scope; revise it with a reason")

    def _check_revise_scope(self, rec: dict[str, Any]) -> None:
        self._scope_items(rec)
        if not _text(rec["payload"].get("reason")):
            raise ActivityError("missing_field", "a scope change needs a reason")
        if not self.conn.execute("SELECT 1 FROM scopes WHERE order_id=?",
                                 (rec["payload"]["order"],)).fetchone():
            raise ActivityError("no_scope", "define the scope first")

    def _check_session_open(self, rec: dict[str, Any]) -> None:
        p = rec["payload"]
        if not _text(p.get("session")):
            raise ActivityError("missing_field", "session")
        if self.conn.execute("SELECT 1 FROM sessions WHERE session=?",
                             (p["session"],)).fetchone():
            raise ActivityError("exists", f"session {p['session']} exists")
        if not self.conn.execute("SELECT 1 FROM orders WHERE order_id=?",
                                 (p.get("order"),)).fetchone():
            raise ActivityError("unknown_order", f"{p.get('order')!r}")
        self._identity(p.get("participant"))
        self._not_own(rec["actor"], p["participant"])
        obs = json.loads(self.conn.execute("SELECT channels_json FROM observers WHERE identity=?",
                                           (rec["actor"],)).fetchone()[0])
        for k in p.get("complete", []):
            if obs.get(k) != "complete":
                raise ActivityError("bad_field", f"channel {k!r} is not one this observer "
                                    "covers completely")

    def _check_session_close(self, rec: dict[str, Any]) -> None:
        """Only the observer who opened a session ends it, stating how many observed events it
        recorded in it (``count``). The count is the technical monitoring of completeness: a
        session whose count differs from the journal never counts as completely observed."""
        s = self._open_session(rec)
        if rec["actor"] != s["observer"]:
            raise ActivityError("forbidden", "only the observer who opened the session ends it")
        n = rec["payload"].get("count")
        if not isinstance(n, int) or isinstance(n, bool) or n < 0:
            raise ActivityError("missing_field", "count: the number of observed events the "
                                "observer recorded in this session")

    _check_aborted = _check_session_close

    def _check_requested(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        res = self._resource(rec["payload"].get("resource"))
        if rec["payload"].get("ranges") is not None:
            self._within(res, _ranges(rec["payload"]["ranges"], "ranges"), "ranges")

    def _check_fetched(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        self._resource(rec["payload"].get("resource"))

    def _check_delivered(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        res = self._resource(rec["payload"].get("resource"))
        self._within(res, _ranges(rec["payload"].get("ranges"), "ranges"), "ranges")
        if not isinstance(rec["payload"].get("truncated", False), bool):
            raise ActivityError("bad_field", "truncated is true or false")

    def _check_processed(self, rec: dict[str, Any]) -> None:
        self._check_delivered(rec)
        if not _text(rec["payload"].get("output_sha256")):
            raise ActivityError("missing_field", "processing is evidenced only by an output "
                                "(output_sha256) that rests on exactly these ranges")

    def _check_executed(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        p = rec["payload"]
        self._resource(p.get("script"), "script")
        if not isinstance(p.get("exit_code"), int) or not _text(p.get("output_sha256")):
            raise ActivityError("missing_field", "exit_code and output_sha256")

    def _check_search(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        if not _text(rec["payload"].get("query_sha256")):
            raise ActivityError("missing_field", "query_sha256 (the query itself is private)")
        for hit in rec["payload"].get("hits") or []:
            self._resource(hit, "hit")

    def _check_reused(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        if not _text(rec["payload"].get("output_sha256")):
            raise ActivityError("missing_field", "output_sha256 of the reused result")

    def _check_failed(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        if not _text(rec["payload"].get("step")):
            raise ActivityError("missing_field", "step")
        if rec["payload"].get("resource") is not None:
            res = self._resource(rec["payload"]["resource"])
            if rec["payload"].get("ranges") is not None:
                self._within(res, _ranges(rec["payload"]["ranges"], "ranges"), "ranges")

    def _check_cost(self, rec: dict[str, Any]) -> None:
        self._open_session(rec)
        p = rec["payload"]
        if p.get("source") not in ("invoice", "api_response"):
            raise ActivityError("bad_field", "only actual costs: source invoice | api_response")
        if not isinstance(p.get("amount"), int | float) or not _text(p.get("currency")):
            raise ActivityError("missing_field", "amount and currency")

    def _check_work_claim(self, rec: dict[str, Any]) -> None:
        p = rec["payload"]
        if not self.conn.execute("SELECT 1 FROM orders WHERE order_id=?",
                                 (p.get("order"),)).fetchone():
            raise ActivityError("unknown_order", f"{p.get('order')!r}")
        items = p.get("items")
        if not isinstance(items, list) or not items:
            raise ActivityError("missing_field", "items")
        for it in items:
            kind = it.get("kind")
            if kind == "read":
                if it.get("level", "delivered") not in LEVELS:
                    raise ActivityError("bad_field", f"level must be one of {LEVELS}")
                if not isinstance(it.get("resource"), dict) or not it["resource"].get("rid"):
                    raise ActivityError("bad_field", "read: resource {rid[, sha256]}")
                if it.get("ranges") is not None:
                    _ranges(it["ranges"], "ranges")
            elif kind == "executed":
                if not isinstance(it.get("script"), dict) or not it["script"].get("sha256"):
                    raise ActivityError("bad_field", "executed: script {rid, sha256}")
            elif kind != "complete":
                raise ActivityError("bad_field", "item kind: read | executed | complete")

    def _check_correct_claim(self, rec: dict[str, Any]) -> None:
        of = rec["payload"].get("of")
        row = self.conn.execute("SELECT * FROM records WHERE handle=?", (of,)).fetchone()
        if row is None or row["op"] not in ("work_claim", "correct_claim"):
            raise ActivityError("bad_target", f"{of!r} is no work claim")
        participant = rec["payload"].get("participant", rec["actor"])
        if json.loads(row["payload_json"]).get("participant", row["actor"]) != participant:
            raise ActivityError("forbidden", "a correction concerns one's own claim")
        if not _text(rec["payload"].get("reason")):
            raise ActivityError("missing_field", "a correction needs a reason")
        rec2 = dict(rec, payload=dict(rec["payload"], order=row["order_id"]))
        self._check_work_claim(rec2)

    def _check_self_report(self, rec: dict[str, Any]) -> None:
        if not _text(rec["payload"].get("note")):
            raise ActivityError("missing_field", "note")

    # apply -------------------------------------------------------------------------------------

    def _apply(self, rec: dict[str, Any]) -> list[str]:
        op, p, seq = rec["op"], rec["payload"], rec["seq"]
        session = p.get("session")
        order = p.get("order")
        if op in OBSERVED_OPS and session and op != "session_open":
            order = self._session(session)["order_id"]
        if op == "correct_claim":
            order = self.conn.execute("SELECT order_id FROM records WHERE handle=?",
                                      (p["of"],)).fetchone()[0]
        self.conn.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?)",
                          (seq, f"AE-{seq}", rec["ts"], op, rec["actor"], rec["origin"], session,
                           order, canonical_json(p)))
        if op == "register_observer":
            self.conn.execute("INSERT OR REPLACE INTO observers VALUES (?,?,?,NULL)",
                              (p["identity"], canonical_json(p["channels"]), seq))
        elif op == "retire_observer":
            self.conn.execute("UPDATE observers SET retired_seq=? WHERE identity=?",
                              (seq, p["identity"]))
        elif op == "register_resource":
            self.conn.execute(
                "INSERT INTO resources VALUES (?,?,?,?,?,?,?,?,?)",
                (p["rid"], p["sha256"], p.get("kind", "document"), p["unit"], p.get("size"),
                 p["label"], p.get("public_label"),
                 canonical_json(p["derived_from"]) if p.get("derived_from") else None, seq))
        elif op == "define_order":
            self.conn.execute("INSERT INTO orders VALUES (?,?,?,?,?)",
                              (p["order"], p.get("question"), canonical_json(p.get("claims") or []),
                               canonical_json(p.get("participants") or {}), seq))
        elif op in ("define_scope", "revise_scope"):
            v = self.conn.execute("SELECT COALESCE(MAX(version), 0) FROM scopes WHERE order_id=?",
                                  (p["order"],)).fetchone()[0] + 1
            self.conn.execute("INSERT INTO scopes VALUES (?,?,?,?,?)",
                              (p["order"], v, canonical_json(p["items"]), p.get("reason"), seq))
        elif op == "session_open":
            self.conn.execute("INSERT INTO sessions VALUES (?,?,?,?,?,?,NULL,NULL)",
                              (session, p["participant"], p["order"], rec["actor"],
                               canonical_json(sorted(p.get("complete", []))), seq))
        elif op == "session_close":
            self.conn.execute("UPDATE sessions SET closed_seq=? WHERE session=?", (seq, session))
        elif op == "aborted":
            self.conn.execute("UPDATE sessions SET aborted_seq=? WHERE session=?", (seq, session))
        return []

    # reading -----------------------------------------------------------------------------------

    def records(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM records ORDER BY seq").fetchall()


#: the public repository this package lives in (src/layer9db → repository root)
PUBLIC_REPO = Path(__file__).resolve().parents[2]


def ensure_private_location(root: Path) -> None:
    """Productive activity data belongs in a private repository (decision on ADR-0012 §5,
    question 1), never in the public one this code ships in. A journal inside it is refused."""
    if not (PUBLIC_REPO / ".git").exists():
        return
    r = Path(root).resolve()
    if r == PUBLIC_REPO or PUBLIC_REPO in r.parents:
        raise ActivityError(
            "public_location",
            f"an activity journal may not live inside the public repository ({PUBLIC_REPO}); "
            "use the private activity repository (ADR-0012 §7)")


def _origin(op: str) -> str:
    if op in ADMIN_OPS:
        return "administrative"
    if op in OBSERVED_OPS:
        return "observed"
    return "declared"


def _text(v: Any) -> bool:
    return isinstance(v, str) and v.strip() != ""


# ── derived views ────────────────────────────────────────────────────────────────────────────

class _State:
    """Everything the views need, read once from both caches."""

    def __init__(self, act: Activity, *, public: bool = False,
                 keep: frozenset[int] | None = None):
        """``keep`` (sequence numbers) restricts everything to what a reader may see: records,
        and the sessions, orders and scopes whose defining record is visible."""
        self.act = act
        self.public = public
        c = act.conn
        self.recs = [dict(r) | {"p": json.loads(r["payload_json"])} for r in act.records()
                     if keep is None or r["seq"] in keep]
        self.by_handle = {r["handle"]: r for r in self.recs}
        self.sessions = {r["session"]: dict(r) for r in c.execute("SELECT * FROM sessions")
                         if keep is None or r["opened_seq"] in keep}
        self.orders = {r["order_id"]: dict(r) | {"claims": json.loads(r["claims_json"]),
                                                  "participants": json.loads(
                                                      r["participants_json"])}
                       for r in c.execute("SELECT * FROM orders")
                       if keep is None or r["seq"] in keep}
        self.scopes: dict[str, list[dict[str, Any]]] = {}
        for r in c.execute("SELECT * FROM scopes ORDER BY order_id, version"):
            if r["order_id"] not in self.orders:
                continue
            self.scopes.setdefault(r["order_id"], []).append(
                dict(r) | {"items": json.loads(r["items_json"])})
        self.resources = {(r["rid"], r["sha256"]): dict(r) for r in
                          c.execute("SELECT * FROM resources ORDER BY seq")}
        self.observers = [dict(r) | {"channels": json.loads(r["channels_json"])}
                          for r in c.execute("SELECT * FROM observers ORDER BY registered_seq")]
        self._ident: dict[str, sqlite3.Row | None] = {}

    def ident(self, h: str) -> sqlite3.Row | None:
        if h not in self._ident:
            self._ident[h] = self.act.main.conn.execute(
                "SELECT * FROM identities WHERE handle=?", (h,)).fetchone()
        return self._ident[h]

    def family(self, h: str) -> str | None:
        row = self.ident(h)
        if row is None:
            return None
        return "human" if row["kind"] == "human" else row["model_family"] or row["kind"]

    def principal(self, h: str) -> str:
        return self.act._principal(h)

    def scope_at(self, order: str, seq: int) -> dict[str, Any] | None:
        out = None
        for s in self.scopes.get(order, []):
            if s["seq"] < seq:
                out = s
        return out

    def label(self, rid: str, sha: str | None) -> str:
        """The resource's name — in the public view only a released ``public_label``."""
        res = self.resources.get((rid, sha)) if sha else next(
            (r for (k, _), r in self.resources.items() if k == rid), None)
        if self.public:
            return (res or {}).get("public_label") or HIDDEN_LABEL
        return res["label"] if res else rid

    def participant(self, r: dict[str, Any]) -> str:
        if r["session"] and r["session"] in self.sessions:
            return self.sessions[r["session"]]["participant"]
        return r["p"].get("participant", r["actor"])


def _required(res: dict[str, Any], item: dict[str, Any]) -> list[tuple[str, Ranges]]:
    if item.get("parts"):
        return [(pt["name"], norm(pt["ranges"])) for pt in item["parts"]]
    return [("gesamt", [(1, res["size"])])]


def _evidence(st: _State, order: str, principal: str, before: int, op: str,
              rid: str, sha: str) -> tuple[Ranges, list[str]]:
    rs: Ranges = []
    refs: list[str] = []
    for r in st.recs:
        if (r["seq"] < before and r["op"] == op and r["order_id"] == order
                and st.principal(st.participant(r)) == principal
                and r["p"]["resource"] == {"rid": rid, "sha256": sha}):
            rs = norm(rs + [tuple(x) for x in r["p"]["ranges"]])
            refs.append(r["handle"])
    return rs, refs


def _monitoring(st: _State, s: dict[str, Any], before: int) -> str | None:
    """Why session ``s`` is *not* verified as completely observed before ``before``, or None.

    Completeness is set by a human (observer channels, participant ``observed_only``) and
    monitored technically: the session must have been ended by its own observer before the
    claim, the observer must not have been retired before that, and the count the observer
    stated must equal the observed events journaled in the session."""
    end = s["closed_seq"] or s["aborted_seq"]
    if end is None or end >= before:
        return f"Sitzung {s['session']} war zur Zeit der Behauptung nicht beendet"
    obs = next((o for o in st.observers if o["identity"] == s["observer"]), None)
    if obs is None or (obs["retired_seq"] is not None and obs["retired_seq"] < end):
        return f"Beobachter der Sitzung {s['session']} vor ihrem Ende abgemeldet"
    term = next(r for r in st.recs if r["seq"] == end)
    got = sum(1 for r in st.recs if r["session"] == s["session"] and r["origin"] == "observed"
              and r["op"] not in ("session_open", "session_close", "aborted"))
    if term["p"].get("count") != got:
        return (f"Überwachung: Sitzung {s['session']} meldet {term['p'].get('count')} "
                f"Ereignisse, im Journal stehen {got}")
    return None


def _channel_complete(st: _State, order: str, principal: str, before: int,
                      channel: str) -> tuple[bool, list[str], list[str]]:
    """True if a human declared that the principal works on the order only in observed sessions,
    every one of them covers ``channel`` completely (set by a human at the observer's
    registration), and the technical monitoring of every one of them holds (``_monitoring``).
    Returns (complete, session handles, reasons it is not)."""
    o = st.orders[order]
    modes = {st.principal(i): m for i, m in o["participants"].items()}
    if modes.get(principal) != "observed_only" or channel in NEVER_COMPLETE:
        return False, [], []
    ss = [s for s in st.sessions.values() if s["order_id"] == order
          and s["opened_seq"] < before and st.principal(s["participant"]) == principal]
    if not ss:
        return False, [], []
    problems = [p for s in ss if (p := _monitoring(st, s, before))]
    problems += [f"Kanal {channel} in Sitzung {s['session']} nicht vollständig erfasst"
                 for s in ss if channel not in json.loads(s["complete_json"])]
    return not problems, [f"AE-{s['opened_seq']}" for s in ss], problems


def _judge(missing: Ranges, seen: Ranges, complete: bool) -> str:
    if not missing:
        return COVERED
    if complete:
        return REFUTED
    return PARTLY if seen else UNDECIDABLE


def _fmt(rs: Ranges) -> str:
    return ", ".join(f"{a}" if a == b else f"{a}–{b}" for a, b in rs) or "–"


def _read_items(st: _State, claim: dict[str, Any], item: dict[str, Any]) -> list[dict[str, Any]]:
    """Judge a reading claim against the version it names (F-23): a claim on version 1 is
    covered only by deliveries of version 1. Without a named version, the version in the scope
    of the claim's time is meant. A target that cannot be resolved — an unknown part, an
    unregistered version, an unknown size — never yields "covered" (F-24): an empty target set
    proves nothing. Ranges beyond the known size of the named version do not exist and refute
    the claim whatever the channel."""
    order, before = claim["order_id"], claim["seq"]
    principal = st.principal(st.participant(claim))
    scope = st.scope_at(order, before)
    rid = item["resource"]["rid"]
    in_scope = next((it for it in (scope or {}).get("items", [])
                     if it["resource"]["rid"] == rid), None)
    scope_sha = in_scope["resource"]["sha256"] if in_scope else None
    claimed_sha = item["resource"].get("sha256")
    sha = claimed_sha or scope_sha
    res = st.resources.get((rid, sha)) if sha else None
    same_version = scope_sha is not None and sha == scope_sha
    level = item.get("level", "delivered")
    out = []
    for lv in LEVELS[: LEVELS.index(level) + 1]:
        reasons: list[str] = []
        unresolved: list[str] = []
        nonexistent: Ranges = []
        target: Ranges = []
        if claimed_sha and scope_sha and claimed_sha != scope_sha:
            reasons.append("behauptete Version ist nicht die Version im Umfang; geprüft wird "
                           "gegen die behauptete Version")
        if res is None:
            unresolved.append("Version nicht registriert: kein Beobachter hat sie je erfasst"
                              if sha else "keine Version benannt und Ressource nicht im Umfang")
        elif item.get("ranges") is not None:
            target = norm(item["ranges"])
            if res["size"] is not None:
                nonexistent = minus(target, [(1, res["size"])])
        elif item.get("parts"):
            known = dict(_required(res, in_scope)) if (same_version and in_scope
                                                       and in_scope.get("parts")) else {}
            target = norm(r for name in item["parts"] if name in known for r in known[name])
            unresolved += [f"Teil „{name}“ ist für diese Version nicht definiert"
                           for name in item["parts"] if name not in known]
        elif same_version and in_scope is not None:
            target = norm(r for _, rr in _required(res, in_scope) for r in rr)
        elif res["size"] is not None:
            target = [(1, res["size"])]
        else:
            unresolved.append("Umfang unbekannt: Größe der Version unbekannt")
        seen, refs = _evidence(st, order, principal, before, lv, rid, sha) if sha else ([], [])
        complete, sess, unmonitored = _channel_complete(st, order, principal, before, lv)
        reasons += unmonitored
        missing = minus(target, seen)
        if nonexistent:
            verdict = REFUTED
            reasons.append(f"Bereiche existieren in dieser Version nicht ({res['size']} "
                           f"{res['unit']}): {_fmt(nonexistent)}")
        elif unresolved or not target:
            reasons += unresolved or ["leere Prüfmenge: nichts benannt, das geprüft werden kann"]
            if complete and not seen:
                verdict = REFUTED
                reasons.append("von dieser Version wurde nichts ausgeliefert, Kanal vollständig "
                               "erfasst (" + ", ".join(sess) + ")")
            else:
                verdict = PARTLY if meet(target, seen) else UNDECIDABLE
                reasons.append("ein nicht bestimmbarer Teil kann nie gedeckt sein")
        else:
            verdict = _judge(missing, meet(target, seen), complete)
        other = [r["handle"] for r in st.recs if r["seq"] < before and r["op"] == lv
                 and r["order_id"] == order and st.principal(st.participant(r)) == principal
                 and r["p"]["resource"]["rid"] == rid and r["p"]["resource"]["sha256"] != sha]
        if other:
            reasons.append("ausgeliefert wurde eine andere Version: " + ", ".join(other)
                           + " (zählt nicht für die behauptete)")
        if missing and target and not unresolved:
            reasons.append(f"fehlend ({res['unit']}): {_fmt(missing)}")
            if same_version and in_scope and in_scope.get("parts"):
                gaps = [name for name, rr in _required(res, in_scope) if meet(rr, missing)]
                reasons.append("betroffene Teile: " + ", ".join(gaps))
        if verdict != REFUTED and lv in NEVER_COMPLETE and (missing or unresolved):
            reasons.append("Bearbeitung ist nie vollständig beobachtbar: ohne Ergebnis-Nachweis "
                           "nicht entscheidbar")
        elif verdict in (PARTLY, UNDECIDABLE) and not complete:
            reasons.append("Kanal nicht vollständig erfasst: Fehlen ist kein Beleg für "
                           "Unterlassung")
        elif verdict == REFUTED and missing and complete and not nonexistent:
            reasons.append("Kanal vollständig erfasst (" + ", ".join(sess) + ")")
        trunc = [r["handle"] for r in st.recs if r["handle"] in refs and r["p"].get("truncated")]
        if trunc:
            reasons.append("gekürzte Auslieferung: " + ", ".join(trunc))
        assert verdict != COVERED or (target and not missing and not unresolved)
        out.append({"level": lv, "verdict": verdict, "evidence": refs, "reasons": reasons})
    return out


def _executed_item(st: _State, claim: dict[str, Any], item: dict[str, Any]) -> list[dict]:
    order, before = claim["order_id"], claim["seq"]
    principal = st.principal(st.participant(claim))
    sha = item["script"]["sha256"]
    mine = [r for r in st.recs if r["seq"] < before and r["op"] == "executed"
            and r["order_id"] == order and st.principal(st.participant(r)) == principal
            and r["p"]["script"]["sha256"] == sha]
    want = item.get("output_sha256")
    match = [r for r in mine if want is None or r["p"]["output_sha256"] == want]
    complete, sess, unmonitored = _channel_complete(st, order, principal, before, "executed")
    reasons: list[str] = [] if match else list(unmonitored)
    reused = [r["handle"] for r in st.recs if r["seq"] < before and r["op"] == "reused"
              and r["order_id"] == order and st.principal(st.participant(r)) == principal
              and (want is None or r["p"]["output_sha256"] == want)]
    if reused:
        reasons.append("beobachtet: übernommenes Ergebnis statt Ausführung (" + ", ".join(reused)
                       + ")")
    if want and not match:
        others = [r["handle"] for r in st.recs if r["seq"] < before and r["op"] == "executed"
                  and r["p"]["output_sha256"] == want
                  and st.principal(st.participant(r)) != principal]
        if others:
            reasons.append("gemeldete Ausgabe gleicht einer Ausführung anderer ("
                           + ", ".join(others) + "); Hinweis, kein Urteil")
    if mine and not match:
        reasons.append("ausgeführt, aber mit anderer Ausgabe: "
                       + ", ".join(r["handle"] for r in mine))
    if match:
        verdict = COVERED
    elif complete:
        verdict = REFUTED
        reasons.append("Kanal vollständig erfasst (" + ", ".join(sess) + ")")
    else:
        verdict = PARTLY if mine else UNDECIDABLE
        reasons.append("Ausführungskanal nicht vollständig erfasst")
    return [{"level": "executed", "verdict": verdict,
             "evidence": [r["handle"] for r in (match or mine)] + reused, "reasons": reasons}]


def _complete_item(st: _State, claim: dict[str, Any]) -> list[dict[str, Any]]:
    scope = st.scope_at(claim["order_id"], claim["seq"])
    if scope is None:
        return [{"level": "delivered", "verdict": UNDECIDABLE, "evidence": [],
                 "reasons": ["kein Umfang festgelegt: Vollständigkeit ist nicht prüfbar"]}]
    parts = [_read_items(st, claim, {"kind": "read", "resource": it["resource"]})[0]
             for it in scope["items"]]
    order_rank = {COVERED: 0, PARTLY: 1, UNDECIDABLE: 2, REFUTED: 3}
    worst = max(parts, key=lambda x: order_rank[x["verdict"]])["verdict"]
    if worst == UNDECIDABLE and any(x["verdict"] in (COVERED, PARTLY) for x in parts):
        worst = PARTLY
    reasons = [f"Umfang Version {scope['version']}"]
    for it, x in zip(scope["items"], parts, strict=True):
        if x["verdict"] != COVERED:
            reasons.append(f"{st.label(it['resource']['rid'], it['resource']['sha256'])}"
                           f": {x['verdict']} — " + "; ".join(x["reasons"]))
    principal = st.principal(st.participant(claim))
    for s in st.sessions.values():
        if (s["order_id"] == claim["order_id"] and s["aborted_seq"] is not None
                and s["aborted_seq"] < claim["seq"]
                and st.principal(s["participant"]) == principal):
            reasons.append(f"Sitzung {s['session']} abgebrochen (AE-{s['aborted_seq']})")
    ev = sorted({h for x in parts for h in x["evidence"]}, key=lambda h: int(h[3:]))
    return [{"level": "delivered", "verdict": worst, "evidence": ev, "reasons": reasons}]


def verdicts(act: Activity, st: _State | None = None) -> list[dict[str, Any]]:
    """Every work claim and correction, judged item by item against the evidence observed
    before it. Corrections keep the original: both are judged and both stay."""
    st = st or _State(act)
    corrected: dict[str, list[str]] = {}
    for r in st.recs:
        if r["op"] == "correct_claim":
            corrected.setdefault(r["p"]["of"], []).append(r["handle"])
    out = []
    for r in st.recs:
        if r["op"] not in ("work_claim", "correct_claim"):
            continue
        for i, item in enumerate(r["p"]["items"]):
            if item["kind"] == "read":
                res = _read_items(st, r, item)
            elif item["kind"] == "executed":
                res = _executed_item(st, r, item)
            else:
                res = _complete_item(st, r)
            for x in res:
                out.append({
                    "ref": r["handle"], "seq": r["seq"], "order": r["order_id"],
                    "participant": st.participant(r), "family": st.family(st.participant(r)),
                    "item": i, "item_text": _describe(st, item), "level": x["level"],
                    "verdict": x["verdict"], "reasons": x["reasons"],
                    "evidence": x["evidence"], "corrected_by": corrected.get(r["handle"], []),
                    "corrects": r["p"].get("of"), "origin": "declared",
                })
    return out


def _describe(st: _State, item: dict[str, Any]) -> str:
    if item["kind"] == "read":
        what = st.label(item["resource"]["rid"], item["resource"].get("sha256"))
        rng = _fmt(norm(item["ranges"])) if item.get("ranges") else (
            "Teile " + ", ".join(item["parts"]) if item.get("parts") else "vollständig")
        lv = {"delivered": "gelesen (höchstens: ausgeliefert)", "processed": "bearbeitet"}
        return f"{what}: {rng} {lv[item.get('level', 'delivered')]}"
    if item["kind"] == "executed":
        what = st.label(item["script"].get("rid", ""), item["script"]["sha256"])
        return f"Skript {what} ausgeführt"
    return "Auftrag vollständig erledigt"


def coverage(act: Activity, st: _State | None = None) -> list[dict[str, Any]]:
    """Coverage of every scope item of every order (latest scope version), per participant and
    united, as interval sets; a percentage only for a resource of known size."""
    st = st or _State(act)
    out = []
    for order, versions in sorted(st.scopes.items()):
        scope = versions[-1]
        for it in scope["items"]:
            rid, sha = it["resource"]["rid"], it["resource"]["sha256"]
            res = st.resources[(rid, sha)]
            required = _required(res, it)
            req_all = norm(r for _, rr in required for r in rr)
            per: dict[str, dict[str, Ranges]] = {}
            failed: Ranges = []
            other: list[dict[str, Any]] = []
            summaries: list[str] = []
            search_only: list[str] = []
            for r in st.recs:
                if r["order_id"] != order:
                    continue
                who = st.participant(r)
                p = r["p"]
                if r["op"] in ("delivered", "processed") and p["resource"]["rid"] == rid:
                    if p["resource"]["sha256"] == sha:
                        d = per.setdefault(who, {"delivered": [], "processed": []})
                        d[r["op"]] = norm(d[r["op"]] + [tuple(x) for x in p["ranges"]])
                    else:
                        other.append({"participant": who, "ref": r["handle"],
                                      "version": p["resource"]["sha256"][:12],
                                      "ranges": norm(p["ranges"])})
                elif r["op"] == "delivered":
                    src = st.resources.get((p["resource"]["rid"], p["resource"]["sha256"]))
                    if src and src["derived_from_json"] and json.loads(
                            src["derived_from_json"]) == {"rid": rid, "sha256": sha}:
                        summaries.append(r["handle"])
                elif r["op"] == "failed" and (p.get("resource") or {}).get("rid") == rid:
                    failed = norm(failed + [tuple(x) for x in (p.get("ranges") or req_all)])
                elif r["op"] == "search" and any(h["rid"] == rid for h in p.get("hits") or []):
                    search_only.append(r["handle"])
            union_d = norm(r for d in per.values() for r in d["delivered"])
            union_p = norm(r for d in per.values() for r in d["processed"])
            runs = [r["handle"] for r in st.recs if r["order_id"] == order
                    and r["op"] == "executed" and r["p"]["script"] == {"rid": rid, "sha256": sha}]
            if res["kind"] == "script":
                out.append({
                    "order": order, "scope_version": scope["version"], "resource": rid,
                    "version": sha, "label": res["label"], "public_label": res["public_label"],
                    "unit": res["unit"], "size": res["size"], "executed": runs,
                    "parts": [{"name": "Skript", "ranges": req_all,
                               "state": "executed" if runs else "missing",
                               "display": STATES["executed" if runs else "missing"],
                               "covered": [], "missing": []}],
                    "segments": [{"from": req_all[0][0], "to": req_all[-1][1],
                                  "state": "executed" if runs else "missing",
                                  "display": STATES["executed" if runs else "missing"]}],
                    "participants": {}, "union": [], "percent": None,
                    "other_versions": other, "summaries_only": [], "search_only": [],
                    "failed": failed,
                })
                continue
            parts = []
            for name, rr in required:
                got = meet(rr, union_d)
                state = ("processed" if not minus(rr, union_p) else
                         "delivered" if not minus(rr, got) else
                         "partial" if got else
                         "failed" if meet(rr, failed) else "missing")
                parts.append({"name": name, "ranges": rr, "state": state,
                              "display": STATES[state], "covered": got,
                              "missing": minus(rr, got)})
            out.append({
                "order": order, "scope_version": scope["version"], "resource": rid,
                "version": sha, "label": res["label"], "public_label": res["public_label"],
                "unit": res["unit"], "size": res["size"], "parts": parts,
                "segments": _segments(req_all, union_d, union_p, failed),
                "participants": {who: {"delivered": d["delivered"], "processed": d["processed"],
                                       "family": st.family(who)}
                                 for who, d in sorted(per.items())},
                "union": meet(req_all, union_d),
                "percent": (round(100 * size(meet(req_all, union_d)) / size(req_all), 1)
                            if res["size"] is not None else None),
                "other_versions": other, "summaries_only": summaries,
                "search_only": search_only, "failed": failed,
            })
    return out


def _segments(req: Ranges, d: Ranges, p: Ranges, f: Ranges) -> list[dict[str, Any]]:
    cuts = sorted({a for a, _ in req + d + p + f} | {b + 1 for _, b in req + d + p + f})
    segs: list[dict[str, Any]] = []
    for lo, nxt in zip(cuts, cuts[1:], strict=False):
        rng = [(lo, nxt - 1)]
        if not meet(rng, req):
            continue
        state = ("processed" if meet(rng, p) else "delivered" if meet(rng, d)
                 else "failed" if meet(rng, f) else "missing")
        if segs and segs[-1]["state"] == state and segs[-1]["to"] == lo - 1:
            segs[-1]["to"] = nxt - 1
        else:
            segs.append({"from": lo, "to": nxt - 1, "state": state, "display": STATES[state]})
    return segs


def _event_text(st: _State, r: dict[str, Any]) -> dict[str, Any]:
    p = r["p"]
    ev: dict[str, Any] = {"ref": r["handle"], "seq": r["seq"], "ts": r["ts"], "kind": r["op"],
                          "origin": r["origin"], "actor": r["actor"],
                          "session": r["session"], "order": r["order_id"]}
    who = (st.participant(r) if r["origin"] == "declared" or r["session"] else None)
    ev["participant"] = who
    ev["family"] = st.family(who) if who else None
    o = st.orders.get(r["order_id"] or "")
    ev["question"] = o["question"] if o else None
    ev["claims"] = o["claims"] if o else []
    res = p.get("resource") or p.get("script")
    if isinstance(res, dict) and res.get("rid"):
        ev["resource"] = st.label(res["rid"], res.get("sha256"))
    if p.get("ranges"):
        ev["ranges"] = norm(p["ranges"])
    for k in ("truncated", "exit_code", "output_sha256", "step", "error", "reason", "amount",
              "currency", "query_sha256", "note"):
        if k in p:
            ev[k] = p[k]
    if r["op"] in ("work_claim", "correct_claim"):
        ev["items"] = [_describe(st, it) for it in p["items"]]
        ev["relayed"] = p.get("participant", r["actor"]) != r["actor"]
    return ev


#: kinds the public view never shows, not even as a count
PRIVATE_OPS = frozenset({"cost", "search", "self_report"})


def _visible(act: Activity, *, public: bool, reader: str | None
             ) -> tuple[frozenset[int], set[str]]:
    """The records a reader may see (ADR-0012 §2.7, one access rule as ADR-0002 §2/ADR-0003 §2).

    * Public: only records of a work order (resource and observer registrations carry no order
      and would reveal timing, so they are left out), never ``PRIVATE_OPS``, never an order on a
      claim or basis node under blind review.
    * Private: an order on a blind / frozen claim is visible to its own participants only, and
      each of them sees only their *own* records in it plus the order's definition and scope —
      never another participant's sessions, deliveries or claims (F-22), and not even who the
      other participants are. The administrator is no exception.
    """
    st = _State(act)
    conn = act.main.conn
    blind = set(access.blind_claims(conn)) | set(access.frozen_basis(conn))
    blind_orders = {oid for oid, o in st.orders.items() if blind & set(o["claims"])}
    me = st.principal(reader) if reader else None

    def member(oid: str) -> bool:
        o = st.orders[oid]
        return me is not None and (
            any(st.principal(i) == me for i in o["participants"])
            or any(s["order_id"] == oid and st.principal(s["participant"]) == me
                   for s in st.sessions.values()))

    keep = set()
    for r in st.recs:
        oid = r["order_id"]
        if public and (oid is None or r["op"] in PRIVATE_OPS):
            continue
        if oid in blind_orders:
            if public or not member(oid):
                continue
            if r["origin"] != "administrative" and st.principal(st.participant(r)) != me:
                continue
        keep.add(r["seq"])
    return frozenset(keep), blind_orders


def export(act: Activity, *, view: str = "private", reader: str | None = None) -> dict[str, Any]:
    """The data of the dashboard's activity sections. Everything is computed from the records
    the reader may see (``_visible``), so no verdict, coverage, hint or count can rest on a hidden
    one. ``public`` keeps only ``PUBLIC_FIELDS`` and renumbers what remains (no journal handles
    (AE-n), sequence numbers or counts that could reveal hidden activity)."""
    if view not in ("private", "public"):
        raise ValueError("view is private or public")
    public = view == "public"
    keep, blind_orders = _visible(act, public=public, reader=None if public else reader)
    st = _State(act, public=public, keep=keep)
    if blind_orders & set(st.orders):
        me = st.principal(reader) if reader else None
        for oid in blind_orders & set(st.orders):
            st.orders[oid]["participants"] = {
                i: m for i, m in st.orders[oid]["participants"].items()
                if st.principal(i) == me}
    recs = st.recs
    # F-26: every view numbers only what it shows (P-n). Journal handles (AE-n) would reveal by
    # their gaps how many hidden records lie between two visible ones — to the public, to a
    # blind participant and to the administrator alike.
    ref = {r["handle"]: f"P-{i}" for i, r in enumerate(recs, 1)}

    def remap(hs: list[str]) -> list[str]:
        return [ref[h] for h in hs if h in ref]

    events = [_event_text(st, r) for r in recs]
    vs = verdicts(act, st)
    cov = coverage(act, st)
    orders = []
    for oid in sorted(st.orders):
        o = st.orders[oid]
        cur = (st.scopes.get(oid) or [None])[-1]
        orders.append({"order": oid, "question": o["question"], "claims": o["claims"],
                       "participants": o["participants"],
                       "scope_version": cur["version"] if cur else None,
                       "scope_reason": cur["reason"] if cur else None,
                       "scope_history": [{"version": s["version"], "reason": s["reason"],
                                          "ref": ref.get(f"AE-{s['seq']}")}
                                         for s in st.scopes.get(oid, [])]})
    for v in vs:
        v["ref"] = ref.get(v["ref"], v["ref"])
        v.pop("seq", None)  # F-26
        v["evidence"] = remap(v["evidence"])
        v["corrected_by"] = remap(v["corrected_by"])
        v["corrects"] = ref.get(v["corrects"]) if v["corrects"] else None
        v["reasons"] = [_remap_text(t, ref) for t in v["reasons"]]
        v["item"] = v.pop("item_text") if public else f"{v['item']}: {v.pop('item_text')}"
    for e in events:
        e["ref"] = ref[e["ref"]]
        del e["seq"]        # F-26: a journal sequence number has the same gaps as its handle
        e["verdict_refs"] = sorted({v["ref"] for v in vs
                                    if e["ref"] in v["evidence"] or e["ref"] == v["ref"]})
    for c in cov:
        for o in c["other_versions"]:
            o["ref"] = ref.get(o["ref"])
        if "executed" in c:
            c["executed"] = remap(c["executed"])
        c["summaries_only"] = remap(c["summaries_only"])
        c["search_only"] = remap(c["search_only"])
        if public:
            c["resource"] = c["public_label"] or HIDDEN_LABEL
            c["version"] = c["version"][:12] if c["public_label"] else None
    observers = [{"identity": o["identity"],
                  "label": (st.ident(o["identity"]) or {"label": o["identity"]})["label"],
                  "channels": o["channels"], "retired": o["retired_seq"] is not None}
                 for o in st.observers]
    data = {"view": view, "events": events, "orders": orders, "coverage": cov,
            "verdicts": vs, "observers": observers,
            "counts": _counts(vs), "states": STATES,
            "verdict_names": [COVERED, PARTLY, REFUTED, UNDECIDABLE],
            "last_event_ts": events[-1]["ts"] if events else None}
    if public:
        data = _allow(data)
    # fail closed: no journal handle may reach any view, whichever field a future change adds
    leaked = sorted(set(re.findall(r"\bAE-\d+\b", canonical_json(data))))
    if leaked:
        raise ActivityError("journal_handle_in_view",
                            f"{len(leaked)} journal handle(s) would reach the {view} view")
    return data


def view_refs(act: Activity, *, view: str = "private",
              reader: str | None = None) -> dict[str, str]:
    """The numbering of one view (journal handle → P-n), for whoever already holds the
    journal (tools, tests). Built from the visible records only, so it names nothing hidden."""
    keep, _ = _visible(act, public=view == "public", reader=None if view == "public" else reader)
    st = _State(act, public=view == "public", keep=keep)
    return {r["handle"]: f"P-{i}" for i, r in enumerate(st.recs, 1)}


def _remap_text(text: str, ref: dict[str, str]) -> str:
    return re.sub(r"\bAE-\d+\b", lambda m: ref.get(m.group(0), "(nicht sichtbar)"), text)


def _counts(vs: list[dict[str, Any]]) -> dict[str, int]:
    """Counts of verdicts per kind — counts, never a rate or a score."""
    out = {COVERED: 0, PARTLY: 0, REFUTED: 0, UNDECIDABLE: 0}
    for v in vs:
        out[v["verdict"]] += 1
    return out


def _allow(data: dict[str, Any]) -> dict[str, Any]:
    pick = PUBLIC_FIELDS
    return {
        "view": "public",
        "events": [{k: v for k, v in e.items() if k in pick["event"]} for e in data["events"]],
        "orders": [{k: v for k, v in o.items() if k in pick["order"]} for o in data["orders"]],
        "coverage": [{k: v for k, v in c.items() if k in pick["coverage"]}
                     for c in data["coverage"]],
        "verdicts": [{k: v for k, v in x.items() if k in pick["verdict"]}
                     for x in data["verdicts"]],
        "observers": [{k: v for k, v in o.items() if k in pick["observer"]}
                      for o in data["observers"]],
        "counts": data["counts"], "states": data["states"],
        "verdict_names": data["verdict_names"], "last_event_ts": data["last_event_ts"],
    }
