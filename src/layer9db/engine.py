"""The write path: every change is an operation → validated → journalled → materialised.

``Layer9.submit(op, payload, actor=..., via=...)`` is the only way to change state.
The same ``_apply`` code runs for live writes and for rebuilding the SQLite cache from the
journal, so the materialised state is a deterministic function of the journal.
"""

from __future__ import annotations

import heapq
import json
import re
import sqlite3
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path
from typing import Any

from . import access, conflicts, linkprov, mivp, packets, policy, rules, sealing, tasks, vocab
from .canonical import (
    GENESIS_HASH,
    IDENTITY_VERSION,
    IdentityFunction,
    canonical_json,
    canonicalize_text,
    claim_id,
    identity_function,
    sha256_hex,
    similarity_key,
)
from .journal import Journal, JournalError, seal_record

# Engine generation stamped on every new journal record. Validation behaviour that would refuse
# or reshape operations differently is gated on it, so records written by an older engine replay
# to exactly the state they produced (records without ``gen`` are generation 2 = ADR-0002).
ENGINE_GENERATION = 13  # 5: ADR-0009 (methods with check kind, recorded checks)
                        # 6: ADR-0010 (classifications, method examination, method fields)
                        # 7: F-11/F-12 (a task result must match method, check, question)
                        # 8: F-14, review-round and source-check tasks (an offer is not taken)
                        # 9: F-15b, withdrawn sources and evidence no longer count as support
                        # 10: ADR-0011, one principal per fingerprint, prior exposure of checks,
                        #     adopt_ruleset (deterministic validation route)
                        # 11: F-19/F-20, INDEPENDENT_DERIVATION packs name the artifacts to
                        #     avoid; task keys are rebuilt in the pack form of their generation
                        # 12: ADR-0013, doubt (incl. contested) inherited along the whole
                        #     DERIVED_FROM branch; recompute without a silent stop
                        # 13: ADR-0016, provenance of a relation in the journal; originators,
                        #     contributors and submitters cannot confirm a link independently


class OpError(Exception):
    """An operation was refused. Nothing was written."""

    def __init__(self, code: str, message: str):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message


@dataclass
class Result:
    seq: int
    hash: str
    op: str
    handles: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    stripped: list[str] = field(default_factory=list)

    @property
    def handle(self) -> str | None:
        return self.handles[0] if self.handles else None


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@dataclass
class _Ctx:
    rec: dict[str, Any]
    human_only: bool
    chain: list[sqlite3.Row] = field(default_factory=list)
    handles: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    touched: set[str] = field(default_factory=set)
    # links created or activated by this record: their ends count as touched, but only the
    # branch below the link's source changed its structure (see _recompute_branch)
    links: set[str] = field(default_factory=set)
    reveal: bool = False        # a sealed review being disclosed by disclose_round

    @property
    def author(self) -> sqlite3.Row | None:
        """Who authored the content: the last identity in the chain (the LLM when a human relays
        an LLM's text, the human when acting alone)."""
        return self.chain[-1] if self.chain else None

    @property
    def seq(self) -> int:
        return self.rec["seq"]

    @property
    def payload(self) -> dict[str, Any]:
        return self.rec["payload"]

    @property
    def idf(self) -> IdentityFunction:
        """The identity function this record was written under (ADR-0003 §1): ``idv`` on the
        record; records written before ADR-0003 have none and replay under l9-claim-1."""
        return identity_function(self.rec.get("idv"))

    @property
    def gen(self) -> int:
        return int(self.rec.get("gen", 2))

    @property
    def new_state(self) -> str:
        """Human-only chains write active objects; anything LLM/tool-mediated is a proposal."""
        return "active" if self.human_only else "proposed"


def _schema_sql() -> str:
    return resources.files("layer9db").joinpath("schema.sql").read_text(encoding="utf-8")


def _schema_fingerprint() -> str:
    """Schema + default rule set: a change to either invalidates an existing cache."""
    return sha256_hex(_schema_sql() + canonical_json(rules.DEFAULT_PARAMS))[:16]


def _require(p: dict[str, Any], key: str, kind: type = str) -> Any:
    val = p.get(key)
    if val is None or (isinstance(val, str) and not val.strip()):
        raise OpError("missing_field", f"field {key!r} is required")
    if not isinstance(val, kind):
        raise OpError("bad_field", f"field {key!r} must be {kind.__name__}")
    return val


class Layer9:
    """A local Layer-9 node rooted at a directory holding ``journal/ops.jsonl``."""

    # tests only: settle every claim below an affected claim (the reference form, ADR-0013)
    _eager_branch = False

    def __init__(self, root: str | Path, *, clock: Callable[[], str] | None = None,
                 variants: Iterable[str] = ()):
        """``variants`` (F-21) is for a read-only reconstruction only: it names engine states
        that wrote a generation another state also wrote, indistinguishably in the journal
        (``rules.HISTORICAL_VARIANTS``). Such an instance keeps its own cache and refuses
        every write."""
        self.root = Path(root)
        self.journal = Journal(self.root / "journal" / "ops.jsonl")
        self._variants = frozenset(variants)
        unknown = self._variants - set(rules.HISTORICAL_VARIANTS)
        if unknown:
            raise ValueError(f"unknown engine state(s): {', '.join(sorted(unknown))}")
        self.db_path = self.root / ".cache" / (
            "layer9.sqlite" if not self._variants
            else "layer9-as-" + "-".join(sorted(self._variants)) + ".sqlite")
        self._clock = clock or utc_now
        self.conn = self._open()

    # ── lifecycle ────────────────────────────────────────────────────────────────────────────

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _open(self) -> sqlite3.Connection:
        j_seq, j_head = self.journal.head()
        if self.db_path.exists():
            conn = self._connect()
            try:
                meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
                # the cache is reused only if it matches the journal head AND the schema/rules
                # it was built with; otherwise it is rebuilt from the journal
                if meta.get("head") == j_head and meta.get("schema") == _schema_fingerprint():
                    return conn
            except sqlite3.DatabaseError:
                pass
            conn.close()
        return self._rebuild()

    def _rebuild(self) -> sqlite3.Connection:
        """Verify the journal and materialise it from scratch into a fresh cache."""
        self.journal.verify()
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(self.db_path) + suffix)
            if p.exists():
                p.unlink()
        conn = self._connect()
        conn.executescript(_schema_sql())
        self.conn = conn
        conn.execute("BEGIN")
        conn.execute("INSERT INTO meta VALUES ('schema', ?)", (_schema_fingerprint(),))
        conn.execute(
            "INSERT INTO rulesets VALUES (?, ?, ?, 0)",
            (rules.DEFAULT_RULESET_VERSION, canonical_json(rules.DEFAULT_PARAMS),
             rules.ruleset_hash(rules.DEFAULT_PARAMS)),
        )
        try:
            for rec in self.journal.records():
                self._apply(rec)
            seq, head = self.journal.head()
            self._set_meta(seq, head)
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

    def verify(self) -> tuple[int, str]:
        """Verify the journal hash chain and that the cache matches its head."""
        n, head = self.journal.verify()
        row = self.conn.execute("SELECT value FROM meta WHERE key='head'").fetchone()
        cached = row["value"] if row else GENESIS_HASH
        if cached != head:
            raise JournalError("cache head differs from journal head; run rebuild")
        return n, head

    def _set_meta(self, seq: int, head: str) -> None:
        self.conn.execute("INSERT OR REPLACE INTO meta VALUES ('head', ?)", (head,))
        self.conn.execute("INSERT OR REPLACE INTO meta VALUES ('seq', ?)", (str(seq),))

    def _meta(self, key: str, default: str) -> str:
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    # ── the write path ───────────────────────────────────────────────────────────────────────

    def submit(
        self,
        op: str,
        payload: dict[str, Any] | None = None,
        *,
        actor: str | None,
        via: Iterable[str] = (),
        session: str | None = None,
        auth: dict[str, Any] | None = None,
    ) -> Result:
        """Validate, journal and materialise one operation.

        ``auth`` records how the acting identity was authenticated (ADR-0001 W8). Without a
        cryptographic proof it is ``declared``; ``verified`` needs the signed GitHub Action path
        (Variante A), which is not implemented yet and is therefore refused rather than faked.
        """
        if self._variants:
            raise OpError("read_only", "a reconstruction of a historical engine state "
                          f"({', '.join(sorted(self._variants))}) never writes (F-21)")
        if op not in policy.ALL_OPS:
            raise OpError("unknown_op", f"unknown operation {op!r}")
        payload = dict(payload or {})
        stripped: list[str] = []
        if op in policy.PROPOSAL_OPS:
            for key in sorted(vocab.CONTROLLED_FIELDS & payload.keys()):
                stripped.append(key)
                del payload[key]

        seq = int(self._meta("seq", "0"))
        head = self._meta("head", GENESIS_HASH)
        ts = self._clock()
        last_ts = self._meta("ts", "")
        if ts < last_ts:
            raise OpError("time", f"timestamp {ts} precedes the journal head ({last_ts})")

        auth = dict(auth or {"level": "declared"})
        if auth.get("level") != "declared":
            raise OpError("unsupported", "only auth level 'declared' exists until the signed "
                          "GitHub Action (Variante A) is implemented")
        rec = {
            "seq": seq + 1,
            "ts": ts,
            "op": op,
            "actor": actor,
            "via": list(via),
            "session": session,
            "auth": auth,
            "payload": payload,
            "stripped": stripped,
            "idv": IDENTITY_VERSION,
            "gen": ENGINE_GENERATION,
        }
        rec = seal_record(rec, head)

        self.conn.execute("BEGIN")
        try:
            result = self._apply(rec)
            self._set_meta(rec["seq"], rec["hash"])
            self.journal.append(rec)
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        return result

    def _apply(self, rec: dict[str, Any]) -> Result:
        ctx = self._context(rec)
        handler = getattr(self, f"_op_{rec['op']}", None)
        if handler is None:
            raise OpError("unknown_op", f"unknown operation {rec['op']!r}")
        handler(ctx)
        self._embargo_note(ctx)
        self._recompute(ctx)
        self.conn.execute("INSERT OR REPLACE INTO meta VALUES ('ts', ?)", (rec["ts"],))
        if rec.get("stripped"):
            ctx.notes.append(
                "controlled fields stripped (only governance may set them): "
                + ", ".join(rec["stripped"])
            )
        return Result(rec["seq"], rec["hash"], rec["op"], ctx.handles, ctx.notes,
                      list(rec.get("stripped", [])))

    def _context(self, rec: dict[str, Any]) -> _Ctx:
        op = rec["op"]
        actor = rec.get("actor")
        via = rec.get("via") or []
        n_ident = self.conn.execute("SELECT COUNT(*) FROM identities").fetchone()[0]
        if actor is None:
            if not (op == "register_identity" and n_ident == 0 and not via):
                raise OpError("no_actor", "every operation needs an actor identity (I-n)")
            return _Ctx(rec, human_only=True)
        chain: list[sqlite3.Row] = []
        for h in [actor, *via]:
            row = self.conn.execute("SELECT * FROM identities WHERE handle=?", (h,)).fetchone()
            if row is None:
                raise OpError("unknown_identity", f"identity {h!r} is not registered")
            chain.append(row)
        kinds = [r["kind"] for r in chain]
        if kinds[0] == "llm":
            raise OpError("bad_chain", "an LLM cannot be the acting identity; put it in `via`")
        human_only = all(k == "human" for k in kinds)
        if op in policy.GOVERNANCE_OPS and not human_only:
            raise OpError(
                "forbidden",
                f"{op!r} is a governance operation; it needs a human-only identity chain "
                "(LLMs and tools may only propose)",
            )
        if op in policy.AUTOMATION_OPS and not human_only and not (
                len(chain) == 1 and chain[0]["kind"] == "tool"
                and json.loads(chain[0]["data_json"] or "{}").get("automation")):
            raise OpError(
                "forbidden",
                f"{op!r} is a regular procedure step; it needs a human-only chain or a tool "
                "identity registered by a human with automation: true, acting alone",
            )
        return _Ctx(rec, human_only=human_only, chain=chain)

    # ── frozen information state (ADR-0003 §2) ───────────────────────────────────────────────

    def _embargo_note(self, ctx: _Ctx) -> None:
        """Tell the submitter that what they recorded is embargoed (only they see the note)."""
        basis = access.frozen_basis(self.conn)
        if not basis:
            return
        hit: set[str] = set()
        for h in self._all_touched(ctx):
            if h.startswith(vocab.LINK_PREFIX + "-"):
                row = self.conn.execute("SELECT src, dst FROM links WHERE handle=?",
                                        (h,)).fetchone()
                hit |= {x for x in (row["src"], row["dst"]) if x in basis} if row else set()
            elif h in basis:
                hit.add(h)
        op = ctx.rec["op"]
        if op == "task_submit" and isinstance(ctx.payload.get("result"), dict):
            op = ctx.payload["result"].get("op")
        if op in ("advance_review", "abort_review", "open_review", "submit_review",
                  "commit_review", "disclose_round", "auto_advance"):
            return
        hit = {h for h in hit if ctx.seq > basis[h]}
        if hit:
            ctx.notes.append(
                "recorded, but embargoed: " + ", ".join(sorted(hit)) + " belong(s) to the frozen "
                "basis of a review round in its blind phase; this contribution becomes visible "
                "and effective at disclosure (ADR-0003 §2). If it changes the basis "
                "substantially, the administration may abort the round and reopen it with a new "
                "packet.")

    def _basis_lock(self, ctx: _Ctx, handles: Iterable[str], what: str) -> None:
        """Administrative changes to a frozen basis are refused: abort the round first."""
        if ctx.gen < 3:
            return
        basis = access.frozen_basis(self.conn)
        locked = sorted(h for h in handles if h in basis)
        if locked:
            rounds = [r[0] for r in self.conn.execute(
                "SELECT handle FROM rounds WHERE phase='blind' AND blind_closed_seq IS NULL "
                "ORDER BY created_seq")]
            raise OpError("basis_frozen", f"{what} would change the frozen basis "
                          f"({', '.join(locked)}) of a round in its blind phase "
                          f"({', '.join(rounds)}); abort the round with a documented reason "
                          "(abort_review) and reopen it with a new packet, or wait for "
                          "disclosure")

    def _end_of_freeze(self, ctx: _Ctx) -> None:
        """A blind phase ended (disclosure or abort): apply deferred source amendments whose
        source is no longer frozen, and re-derive every claim (embargoed links may touch any)."""
        basis = access.frozen_basis(self.conn)
        for a in self.conn.execute(
            "SELECT * FROM source_amendments WHERE applied_seq IS NULL ORDER BY seq, id"
        ).fetchall():
            if a["source"] not in basis:
                self._effect_amendment(ctx, a["id"])
        ctx.touched |= {r[0] for r in self.conn.execute(
            "SELECT handle FROM nodes WHERE type='claim'")}

    # ── low-level helpers ────────────────────────────────────────────────────────────────────

    def _next(self, prefix: str) -> str:
        row = self.conn.execute("SELECT n FROM counters WHERE prefix=?", (prefix,)).fetchone()
        n = (row["n"] if row else 0) + 1
        self.conn.execute("INSERT OR REPLACE INTO counters VALUES (?, ?)", (prefix, n))
        return f"{prefix}-{n}"

    def _node(self, handle: Any, *types: str) -> sqlite3.Row:
        if not isinstance(handle, str):
            raise OpError("bad_field", f"expected a handle, got {handle!r}")
        row = self.conn.execute("SELECT * FROM nodes WHERE handle=?", (handle,)).fetchone()
        if row is None:
            raise OpError("unknown_handle", f"{handle!r} does not exist")
        if types and row["type"] not in types:
            raise OpError("wrong_type", f"{handle} is a {row['type']}, expected {'/'.join(types)}")
        return row

    def _link_row(self, handle: str) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM links WHERE handle=?", (handle,)).fetchone()
        if row is None:
            raise OpError("unknown_handle", f"{handle!r} does not exist")
        return row

    def _prov(self, ctx: _Ctx, handle: str, role: str) -> None:
        rec = ctx.rec
        self.conn.execute(
            "INSERT INTO provenance (handle, seq, op, role, actor, via_json, ts) "
            "VALUES (?,?,?,?,?,?,?)",
            (handle, ctx.seq, rec["op"], role, rec.get("actor") or "-",
             json.dumps(rec.get("via") or []), rec["ts"]),
        )
        ctx.touched.add(handle)

    def _set(self, ctx: _Ctx, handle: str, fld: str, new: str, reason: str | None = None) -> None:
        table = "links" if handle.startswith(vocab.LINK_PREFIX + "-") else "nodes"
        old = self.conn.execute(f"SELECT {fld} FROM {table} WHERE handle=?", (handle,)).fetchone()
        old_v = old[0] if old else None
        if old_v == new:
            return
        self.conn.execute(
            f"UPDATE {table} SET {fld}=?, updated_seq=? WHERE handle=?", (new, ctx.seq, handle)
        )
        self.conn.execute(
            "INSERT INTO status_history (handle, field, old, new, seq, reason) "
            "VALUES (?,?,?,?,?,?)",
            (handle, fld, old_v, new, ctx.seq, reason),
        )
        if table == "nodes" and fld == "state" and new == "deprecated" and ctx.gen >= 9:
            # F-15b: from generation 9 a withdrawn node stops counting as support
            self.conn.execute("INSERT OR IGNORE INTO withdrawals (handle, seq, gen) VALUES "
                              "(?,?,?)", (handle, ctx.seq, ctx.gen))
        ctx.touched.add(handle)

    # ── derived status (ADR-0001 §5) ─────────────────────────────────────────────────────────

    def _claims_affected_by(self, handle: str) -> set[str]:
        """Claims whose derived status may depend on ``handle``."""
        c = self.conn
        if handle.startswith(("R-", "V-", "O-", vocab.CHECK_PREFIX + "-")):
            table = {"R": "rounds", "V": "reviews", "O": "objections",
                     vocab.CHECK_PREFIX: "checks"}[handle.split("-")[0]]
            row = c.execute(f"SELECT claim FROM {table} WHERE handle=?", (handle,)).fetchone()
            if row is None:
                return set()
            if row[0].startswith(vocab.NODE_PREFIX["method"] + "-"):
                # an objection against a method (ADR-0009): every claim with a check using it
                return self._claims_affected_by(row[0])
            return {row[0]}
        if handle.startswith(vocab.LINK_PREFIX + "-"):
            row = c.execute("SELECT src, dst FROM links WHERE handle=?", (handle,)).fetchone()
            out: set[str] = set()
            for h in (row["src"], row["dst"]) if row else ():
                out |= self._claims_affected_by(h)
            return out
        row = c.execute("SELECT type FROM nodes WHERE handle=?", (handle,)).fetchone()
        if row is None:
            return set()
        t = row["type"]
        if t == "claim":
            return {handle}
        if t == "assumption":
            return {r[0] for r in c.execute(
                "SELECT src FROM links WHERE dst=? AND rel='DEPENDS_ON'", (handle,))}
        if t == "method":
            # ADR-0009 rule 6: every result that depends on the method, and claims about it
            return {r[0] for r in c.execute(
                "SELECT claim FROM checks WHERE method=?", (handle,))} | {r[0] for r in c.execute(
                    "SELECT src FROM links WHERE dst=? AND rel='CONCERNS_METHOD'", (handle,))}
        if t in ("source", "evidence"):
            related = {handle}
            if t == "source":
                related |= {r[0] for r in c.execute(
                    "SELECT handle FROM nodes WHERE type='evidence' "
                    "AND json_extract(data_json, '$.source')=?", (handle,))}
            out = set()
            for h in related:
                out |= {r[0] for r in c.execute(
                    "SELECT l.src FROM links l JOIN nodes n ON n.handle=l.src "
                    "WHERE l.dst=? AND n.type='claim'", (h,))}
                out |= {r[0] for r in c.execute(
                    "SELECT r.claim FROM review_basis b JOIN reviews r ON r.handle=b.review "
                    "WHERE b.handle=?", (h,))}
            return out
        return set()

    def _recompute(self, ctx: _Ctx) -> None:
        """Re-derive status + flags for every affected claim, then for claims DERIVED_FROM a
        claim whose status changed. Deterministic: sorted work list, bounded iterations."""
        if ctx.gen >= rules.BRANCH_GEN:
            self._recompute_branch(ctx)
            return
        queue: list[str] = []
        for h in sorted(self._all_touched(ctx)):
            queue += sorted(self._claims_affected_by(h))
        seen_changes = 0
        limit = 50 * (len(queue) + 1)
        while queue and seen_changes < limit:
            claim = queue.pop(0)
            node = self.conn.execute(
                "SELECT epistemic_status, flags, status_json FROM nodes WHERE handle=?", (claim,)
            ).fetchone()
            d = rules.derive(self.conn, claim, gen=ctx.gen, variants=self._variants)
            if node["flags"] != d.flags or node["status_json"] != d.as_json():
                self.conn.execute(
                    "UPDATE nodes SET flags=?, status_json=? WHERE handle=?",
                    (d.flags, d.as_json(), claim),
                )
            if node["epistemic_status"] != d.status:
                seen_changes += 1
                self.conn.execute(
                    "UPDATE nodes SET epistemic_status=?, updated_seq=? WHERE handle=?",
                    (d.status, ctx.seq, claim),
                )
                self.conn.execute(
                    "INSERT INTO status_history (handle, field, old, new, seq, reason) "
                    "VALUES (?, 'epistemic_status', ?, ?, ?, ?)",
                    (claim, node["epistemic_status"], d.status, ctx.seq,
                     "; ".join(d.reasons) or None),
                )
                queue += sorted(
                    r[0] for r in self.conn.execute(
                        "SELECT src FROM links WHERE dst=? AND rel='DERIVED_FROM' "
                        "AND state='active'", (claim,))
                )
                # ADR-0009 rule 6: the status of a claim about a method decides whether checks
                # with that method count; their claims are re-derived
                queue += sorted({
                    r[0] for r in self.conn.execute(
                        "SELECT DISTINCT k.claim FROM links l JOIN checks k ON k.method=l.dst "
                        "WHERE l.src=? AND l.rel='CONCERNS_METHOD'", (claim,))
                } - {claim})

    def _descendants(self, claims: list[str]) -> list[str]:
        """Every claim below ``claims`` along active DERIVED_FROM, sorted (cycle-safe)."""
        seen: set[str] = set()
        stack = list(claims)
        while stack:
            n = stack.pop()
            for (src,) in self.conn.execute(
                    "SELECT src FROM links WHERE dst=? AND rel='DERIVED_FROM' AND state='active'",
                    (n,)):
                if src not in seen:
                    seen.add(src)
                    stack.append(src)
        return sorted(seen)

    def _recompute_branch(self, ctx: _Ctx) -> None:
        """Generation 12 (ADR-0013). A claim's status rests on its own status and on the own
        statuses and links of its whole derivation branch. So every affected claim and every
        claim below it is re-derived; a claim whose own status changes puts the claims below
        it back on the list. Own statuses do not depend on the branch, so this ends; if it does
        not (a cycle through the status of method claims, ADR-0009 rule 6) the operation is
        refused instead of leaving stale statuses behind.

        The first record of generation 12 in a journal re-evaluates every claim once; their
        evaluation just before is kept in ``reevaluations``."""
        if self.conn.execute("SELECT 1 FROM meta WHERE key='branch_gen'").fetchone() is None:
            claims = self.conn.execute(
                "SELECT handle, epistemic_status, flags, status_json FROM nodes "
                "WHERE type='claim' AND epistemic_status IS NOT NULL ORDER BY created_seq"
            ).fetchall()      # a claim created by this very record has no evaluation yet
            adopted = self.conn.execute("SELECT version FROM ruleset_adoptions ORDER BY seq "
                                        "DESC LIMIT 1").fetchone()
            for c in claims:
                self.conn.execute(
                    "INSERT INTO reevaluations (seq, handle, ruleset, status, flags, "
                    "status_json) VALUES (?,?,?,?,?,?)",
                    (ctx.seq, c["handle"], adopted[0] if adopted else None,
                     c["epistemic_status"], c["flags"], c["status_json"] or ""))
                ctx.touched.add(c["handle"])
            self.conn.execute("INSERT INTO meta VALUES ('branch_gen', ?)",
                              (str(rules.BRANCH_GEN),))
            if claims:
                ctx.notes.append(
                    f"generation {rules.BRANCH_GEN} (ADR-0013): every claim re-evaluated once "
                    f"({len(claims)}); doubt is now inherited along the whole derivation "
                    "branch; the previous evaluation is kept")
        start = sorted({c for h in self._all_touched(ctx) for c in self._claims_affected_by(h)})
        if self._eager_branch:
            self._settle_eager(ctx, start)
        else:
            self._settle(ctx, start)

    def _all_touched(self, ctx: _Ctx) -> set[str]:
        """Every handle the record touched: a link counts with both its ends, as it always has
        (the old ``touched |= {src, dst}``)."""
        out = set(ctx.touched)
        for h in ctx.links:
            row = self.conn.execute("SELECT src, dst FROM links WHERE handle=?", (h,)).fetchone()
            out |= {row["src"], row["dst"]}
        return out

    def _rederive(self, ctx: _Ctx, claim: str) -> tuple[list[str], int]:
        """Re-derive one claim and store the result. Returns the claims to put back on the list
        and the number of changes (own status, status) it made."""
        node = self.conn.execute(
            "SELECT epistemic_status, flags, status_json FROM nodes WHERE handle=?", (claim,)
        ).fetchone()
        old_own = rules.own_status(self.conn, claim) if node["status_json"] else None
        d = rules.derive(self.conn, claim, gen=ctx.gen, variants=self._variants)
        if node["flags"] != d.flags or node["status_json"] != d.as_json():
            self.conn.execute(
                "UPDATE nodes SET flags=?, status_json=? WHERE handle=?",
                (d.flags, d.as_json(), claim),
            )
        nxt: list[str] = []
        changes = 0
        if old_own != d.own_status:
            changes += 1
            nxt += self._descendants([claim])
        if node["epistemic_status"] != d.status:
            changes += 1
            self.conn.execute(
                "UPDATE nodes SET epistemic_status=?, updated_seq=? WHERE handle=?",
                (d.status, ctx.seq, claim),
            )
            self.conn.execute(
                "INSERT INTO status_history (handle, field, old, new, seq, reason) "
                "VALUES (?, 'epistemic_status', ?, ?, ?, ?)",
                (claim, node["epistemic_status"], d.status, ctx.seq,
                 "; ".join(d.reasons) or None),
            )
            # ADR-0009 rule 6: the status of a claim about a method decides whether checks
            # with that method count; their claims are re-derived
            nxt += sorted({
                r[0] for r in self.conn.execute(
                    "SELECT DISTINCT k.claim FROM links l JOIN checks k ON k.method=l.dst "
                    "WHERE l.src=? AND l.rel='CONCERNS_METHOD'", (claim,))
            } - {claim})
        return nxt, changes

    def _propagation_limit(self) -> int:
        n = self.conn.execute("SELECT COUNT(*) FROM nodes WHERE type='claim'").fetchone()[0]
        return 50 * (n + 1)

    @staticmethod
    def _refuse_propagation(changes: int) -> None:
        raise OpError(
            "propagation_limit",
            f"status propagation did not settle after {changes} changes; refused rather "
            "than leaving stale statuses (ADR-0013)")

    def _settle_eager(self, ctx: _Ctx, start: list[str]) -> None:
        """The reference form: every claim below an affected claim is re-derived. Kept to test
        :meth:`_settle` against (``Layer9._eager_branch``); not used otherwise."""
        queue = [*start, *[c for c in self._descendants(start) if c not in start]]
        queued = set(queue)
        limit = self._propagation_limit()
        changes = 0
        while queue:
            claim = queue.pop(0)
            queued.discard(claim)
            nxt, n = self._rederive(ctx, claim)
            changes += n
            if changes > limit:
                self._refuse_propagation(changes)
            for c in nxt:
                if c not in queued:
                    queue.append(c)
                    queued.add(c)

    def _settle(self, ctx: _Ctx, start: list[str]) -> None:
        """The same evaluation as :meth:`_settle_eager`, in the same order, without re-deriving
        the claims below whose inputs did not change.

        A claim's derived state rests on its own inputs and on the branch above it: the active,
        visible DERIVED_FROM links there and the own statuses of the nodes there
        (:func:`rules.branch_doubt`). The reference form re-derives everything below an affected
        claim. For a claim below that the record did not touch, that is a no-op unless the
        structure above it changed or an ancestor's own status changed before it came up. So
        only these are re-derived at their place in the reference order:
        - everything below a claim the record touched other than through a link (any change);
        - everything below the *source* of a DERIVED_FROM link the record created or activated
          (only that branch contains the link; the target's branch is unchanged);
        - everything below a claim whose own status changed (as before).
        A link handle the record changed otherwise (retired, ``_set``) is treated the same way.
        The work list keeps the reference order exactly: start claims, then the claims below
        them in sorted order, then everything put back after its place had passed, first in
        first out. The result, ``status_history`` included, is the same; only the no-ops are
        left out (a hub with n derived claims no longer costs n derivations per new link)."""
        start_set = set(start)
        roots: set[str] = set()
        for h in sorted(ctx.touched):
            if h.startswith(vocab.LINK_PREFIX + "-"):
                roots |= self._structural_roots(h)
            else:
                roots |= self._claims_affected_by(h)
        for h in sorted(ctx.links):
            roots |= self._structural_roots(h)
        heap = sorted(set(self._descendants(sorted(roots))) - start_set) if roots else []
        queued = set(start) | set(heap)
        tail: set[str] | None = None        # the reference tail, computed when first needed
        fifo: deque[str] = deque()
        pending = deque(start)
        pointer: str | None = None          # last claim taken from the tail
        phase = 1
        limit = self._propagation_limit()
        changes = 0

        def in_tail(c: str) -> bool:
            nonlocal tail
            if tail is None:
                tail = set(self._descendants(start)) - start_set
            return c in tail

        while pending or heap or fifo:
            if pending:
                claim, phase = pending.popleft(), 1
            elif heap:
                claim, phase = heapq.heappop(heap), 2
                pointer = claim
            else:
                claim, phase = fifo.popleft(), 3
            queued.discard(claim)
            nxt, n = self._rederive(ctx, claim)
            changes += n
            if changes > limit:
                self._refuse_propagation(changes)
            for c in nxt:
                if c in queued:
                    continue
                queued.add(c)
                # in the reference a claim of the tail whose place has not passed is still
                # queued there; anything else goes to the end
                ahead = phase == 1 or (phase == 2 and pointer is not None and c > pointer)
                if ahead and c not in start_set and in_tail(c):
                    heapq.heappush(heap, c)
                else:
                    fifo.append(c)

    def _structural_roots(self, link: str) -> set[str]:
        """Where a link changes the derivation structure: below its source if it is a
        DERIVED_FROM link from a claim; nowhere for any other relation. A DERIVED_FROM link from
        a node that is not a claim is treated as touching both ends (the reference form)."""
        row = self.conn.execute("SELECT src, rel, dst FROM links WHERE handle=?",
                                (link,)).fetchone()
        if row is None:
            return set()
        if row["rel"] != "DERIVED_FROM":
            return set()
        if self._claims_affected_by(row["src"]) == {row["src"]}:
            return {row["src"]}
        return self._claims_affected_by(row["src"]) | self._claims_affected_by(row["dst"])

    def _insert_node(self, ctx: _Ctx, ntype: str, text: str, **cols: Any) -> str:
        handle = self._next(vocab.NODE_PREFIX[ntype])
        cols = {k: v for k, v in cols.items() if v is not None}
        cols.setdefault("state", ctx.new_state)
        cols.setdefault("data_json", "{}")
        names = ["handle", "type", "space", "text", "created_seq", "updated_seq", *cols]
        values = [handle, ntype, vocab.SPACE.get(ntype, "content"), text, ctx.seq, ctx.seq,
                  *cols.values()]
        self.conn.execute(
            f"INSERT INTO nodes ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
            values,
        )
        self.conn.execute("INSERT INTO nodes_fts (handle, text) VALUES (?, ?)", (handle, text))
        return handle

    # ── claims ───────────────────────────────────────────────────────────────────────────────

    def _check_claim_fields(self, p: dict[str, Any]) -> dict[str, Any]:
        statement = _require(p, "statement")
        category = _require(p, "category")
        modality = _require(p, "modality")
        if category not in vocab.CATEGORIES:
            raise OpError("bad_field", f"category must be one of {vocab.CATEGORIES}")
        if modality not in vocab.MODALITIES:
            raise OpError("bad_field", f"modality must be one of {vocab.MODALITIES}")
        predicate = p.get("predicate")
        if predicate is not None:
            if predicate not in vocab.PREDICATES:
                raise OpError("bad_field", f"unknown predicate {predicate!r}")
            if predicate in vocab.FORBIDDEN_PREDICATES.get(category, frozenset()):
                raise OpError(
                    "formal_error",
                    f"{category}/{predicate} is not admissible (Alexandria H.2.2 / Annex F.1: "
                    "category purity). Split the claim into separate claims.",
                )
        unc = p.get("uncertainty")
        if unc is not None:
            if not isinstance(unc, dict) or not set(unc) <= {"sigma", "ci", "n", "type"}:
                raise OpError("bad_field", "uncertainty must be {sigma, ci, n, type}")
            if unc.get("sigma") is None and unc.get("ci") is None:
                raise OpError("bad_field", "uncertainty needs at least sigma or ci")
        if (
            category == "EMPIRICAL"
            and modality in vocab.EVIDENCE_MODALITIES
            and predicate in vocab.UNCERTAINTY_PREDICATES
            and unc is None
        ):
            raise OpError(
                "uncertainty_required",
                f"EMPIRICAL/{modality}/{predicate} must carry uncertainty {{sigma, ci, n, type}} "
                "(Alexandria H.2.4)",
            )
        impact = p.get("impact", "normal")
        if impact not in ("low", "normal", "high"):
            raise OpError("bad_field", "impact must be low | normal | high")
        scope = p.get("scope")
        if scope is not None and not isinstance(scope, dict | str):
            raise OpError("bad_field", "scope must be an object or a string")
        assumptions = p.get("assumptions") or []
        if not isinstance(assumptions, list):
            raise OpError("bad_field", "assumptions must be a list")
        definitions = p.get("definitions") or []
        if not isinstance(definitions, list):
            raise OpError("bad_field", "definitions must be a list of concept/entity handles")
        conditions = p.get("conditions")
        if conditions is not None and not isinstance(conditions, dict):
            raise OpError("bad_field", "conditions must be an object (model, approximation, …)")
        return {
            "statement": statement.strip(),
            "category": category,
            "modality": modality,
            "predicate": predicate,
            "subject": p.get("subject"),
            "object": p.get("object"),
            "scope": scope,
            "uncertainty": unc,
            "domain_context": p.get("domain_context"),
            "half_life": p.get("half_life"),
            "impact": impact,
            "genesis": bool(p.get("genesis", False)),
            "assumptions": assumptions,
            "definitions": definitions,
            "conditions": conditions or {},
        }

    def _assumption_keys(self, ctx: _Ctx, items: list[Any]) -> list[str]:
        """Canonical texts of the assumptions, before any node is created (identity input).
        Existing assumptions are re-canonicalised from their text under the record's identity
        function, so a legacy (lowercased) dedupe key never leaks into a new identity."""
        fn = ctx.idf
        keys = []
        for item in items:
            if isinstance(item, dict) and "new" in item:
                if not isinstance(item["new"], str) or not item["new"].strip():
                    raise OpError("bad_field", "a new assumption needs text")
                keys.append(fn.text(item["new"]))
            else:
                n = self._node(item, "assumption")
                keys.append(n["dedupe_key"].split(":", 1)[1] if fn.key_tag == ""
                            else fn.text(n["text"]))
        return keys

    def _definition_keys(self, ctx: _Ctx, items: list[Any]) -> list[str]:
        fn = ctx.idf
        keys = []
        for item in items:
            n = self._node(item, "concept", "entity")
            head = n["dedupe_key"] if fn.key_tag == "" else fn.key(n["type"], n["text"])
            keys.append(head + "|" + fn.text(
                str(json.loads(n["data_json"]).get("definition") or "")))
        return keys

    def _resolve_assumptions(self, ctx: _Ctx, items: list[Any]) -> list[str]:
        handles: list[str] = []
        for item in items:
            if isinstance(item, dict) and "new" in item:
                h = self._create_assumption(ctx, {"statement": item["new"]})
            else:
                h = self._node(item, "assumption")["handle"]
            if h not in handles:
                handles.append(h)
        return handles

    def _create_claim(
        self, ctx: _Ctx, p: dict[str, Any], *, role: str, branch_parent: str | None = None
    ) -> tuple[str, bool]:
        f = self._check_claim_fields(p)
        pos = len(ctx.handles)
        # two-level identity (ADR-0002 §3): the proposition, and the claim under its premises,
        # under the identity function the record was written with (ADR-0003 §1)
        fn = ctx.idf
        prop = fn.proposition_form(f["statement"], subject=f["subject"],
                                   predicate=f["predicate"], obj=f["object"])
        prop_id = claim_id(prop)
        form = fn.canonical_form(
            f["statement"], subject=f["subject"], predicate=f["predicate"], obj=f["object"],
            scope=f["scope"],
        )
        identity = fn.claim_identity(
            prop_id, scope=f["scope"], assumptions=self._assumption_keys(ctx, f["assumptions"]),
            definitions=self._definition_keys(ctx, f["definitions"]), conditions=f["conditions"],
        )
        sim = similarity_key(f["statement"], subject=f["subject"], predicate=f["predicate"],
                             obj=f["object"])
        cid = claim_id(identity)
        existing = self.conn.execute(
            "SELECT handle, category FROM nodes WHERE claim_id=?", (cid,)
        ).fetchone()
        if existing is not None:
            if role != "claim":
                raise OpError(
                    "duplicate",
                    f"this proposition already exists as {existing['handle']}; a {role} must "
                    "differ from every existing claim",
                )
            if existing["category"] != f["category"]:
                raise OpError(
                    "category_mismatch",
                    f"same proposition as {existing['handle']} but category "
                    f"{f['category']} ≠ {existing['category']} (Alexandria B.9). A proposition "
                    "has one category; contest it or state a different proposition.",
                )
            # Independent co-assertion of the same claim under the same premises (paper §7.2)
            self._prov(ctx, existing["handle"], "co-assert")
            self._support_event(ctx, existing["handle"], evidential=False, link=None)
            ctx.notes.append(f"co-assertion: the same claim under the same premises already "
                             f"exists as {existing['handle']}")
            return existing["handle"], False
        siblings = [r[0] for r in self.conn.execute(
            "SELECT handle FROM nodes WHERE proposition_id=? ORDER BY created_seq", (prop_id,))]
        if siblings:
            ctx.notes.append("same proposition under different premises/scope/conditions as "
                             + ", ".join(siblings) + "; registered as a separate claim, no "
                             "review result is carried over")
        lookalikes = [r[0] for r in self.conn.execute(
            "SELECT handle FROM nodes WHERE similarity_key=? AND type='claim' AND "
            "proposition_id!=? ORDER BY created_seq", (sim, prop_id))]
        if lookalikes:
            ctx.notes.append(
                "possible duplicate of " + ", ".join(lookalikes) + " (differs only in case, "
                "parentheses or spacing); NOT merged — identity is case- and symbol-sensitive "
                "(ADR-0003). If it really is the same claim, withdraw one and link them.")
        depth = 0
        if branch_parent is not None:
            depth = self._node(branch_parent)["branch_depth"] + 1
        assumptions = self._resolve_assumptions(ctx, f["assumptions"])
        handle = self._insert_node(
            ctx,
            "claim",
            f["statement"],
            release_state="none",
            claim_id=cid,
            proposition_id=prop_id,
            identity_json=identity,
            canonical_form=form,
            spl_version=fn.canon_version,
            similarity_key=sim,
            category=f["category"],
            modality=f["modality"],
            predicate=f["predicate"],
            subject=f["subject"],
            object=f["object"],
            scope_json=canonical_json(f["scope"]) if f["scope"] is not None else None,
            uncertainty_json=canonical_json(f["uncertainty"]) if f["uncertainty"] else None,
            domain_context=f["domain_context"],
            half_life=f["half_life"],
            impact=f["impact"],
            genesis=int(f["genesis"]),
            branch_parent=branch_parent,
            branch_depth=depth,
        )
        self.conn.execute(
            "INSERT INTO canon_lineage VALUES (?,?,?,?)",
            (handle, fn.lineage, cid, ctx.seq),
        )
        self._prov(ctx, handle, role)
        ctx.handles.insert(pos, handle)
        for a in assumptions:
            self._new_link(ctx, handle, "DEPENDS_ON", a, premise=True)
        for d in f["definitions"]:
            self._new_link(ctx, handle, "ABOUT", self._node(d)["handle"], {"definition": True})
        if not assumptions:
            ctx.notes.append(f"{handle} has no assumptions: it cannot be validated until it has "
                             "at least one (Alexandria: assumptions[] are mandatory)")
        return handle, True

    def _op_claim(self, ctx: _Ctx) -> None:
        handle, created = self._create_claim(ctx, ctx.payload, role="claim")
        if not created:
            ctx.handles.append(handle)

    def _op_fork(self, ctx: _Ctx) -> None:
        p = ctx.payload
        parent = self._node(_require(p, "target"), "claim")
        reason = _require(p, "reason")
        if parent["branch_depth"] + 1 > policy.D_MAX:
            raise OpError(
                "BRANCH_DEPTH_EXCEEDED",
                f"{parent['handle']} is at depth {parent['branch_depth']} (D_max={policy.D_MAX});"
                " challenge the parent branch or request adjudication instead (paper §10.13)",
            )
        merge_policy = p.get("merge_policy", "HUMAN_REVIEW_ONLY")
        if merge_policy not in policy.BRANCH_MERGE_POLICIES:
            raise OpError("bad_field",
                          f"merge_policy must be one of {policy.BRANCH_MERGE_POLICIES}")
        child, _ = self._create_claim(ctx, p, role="fork", branch_parent=parent["handle"])
        self._prov(ctx, parent["handle"], "forked")
        b = self._open_branch(ctx, parent["handle"], child, "fork", reason, merge_policy)
        ctx.handles.append(b)
        root = parent["handle"]
        while (pr := self._node(root)["branch_parent"]) is not None:
            root = pr
        n = self.conn.execute(
            "SELECT COUNT(*) FROM nodes WHERE type='claim' AND branch_parent IS NOT NULL "
            "AND handle IN (WITH RECURSIVE t(h) AS (SELECT ? UNION "
            "SELECT n.handle FROM nodes n JOIN t ON n.branch_parent=t.h) SELECT h FROM t)",
            (root,),
        ).fetchone()[0]
        if n > policy.DISPUTE_CLUSTER_MIN:
            ctx.notes.append(f"{root} now has {n} branches (> {policy.DISPUTE_CLUSTER_MIN}): "
                             "dispute-cluster threshold reached (paper §10.13)")

    def _op_refine(self, ctx: _Ctx) -> None:
        target = self._node(_require(ctx.payload, "target"), "claim")
        child, _ = self._create_claim(ctx, ctx.payload, role="refine")
        self._new_link(ctx, child, "REFINES", target["handle"])

    # ── other node types ─────────────────────────────────────────────────────────────────────

    _TEXT_FIELD = {
        "assumption": "statement",
        "source": "title",
        "concept": "label",
        "entity": "label",
        "question": "text",
        "method": "title",
    }

    def _note_lookalikes(self, ctx: _Ctx, ntype: str, sim: str) -> None:
        rows = [r[0] for r in self.conn.execute(
            "SELECT handle FROM nodes WHERE similarity_key=? AND type=? ORDER BY created_seq",
            (sim, ntype))]
        if rows:
            ctx.notes.append(f"possible duplicate {ntype}: " + ", ".join(rows) + " (differs only "
                             "in case, parentheses or spacing); NOT merged (ADR-0003)")

    def _create_assumption(self, ctx: _Ctx, p: dict[str, Any]) -> str:
        statement = _require(p, "statement").strip()
        key = ctx.idf.key("assumption", statement)
        row = self.conn.execute("SELECT handle FROM nodes WHERE dedupe_key=?", (key,)).fetchone()
        if row is not None:
            ctx.notes.append(f"assumption already exists as {row['handle']}")
            if ctx.rec["op"] == "create":
                ctx.handles.append(row["handle"])
            return row["handle"]
        sim = similarity_key(statement)
        self._note_lookalikes(ctx, "assumption", sim)
        data = {k: v for k, v in p.items() if k not in ("type", "statement", "genesis")}
        h = self._insert_node(ctx, "assumption", statement, dedupe_key=key, similarity_key=sim,
                              genesis=int(bool(p.get("genesis"))), data_json=canonical_json(data))
        self._prov(ctx, h, "create")
        ctx.handles.append(h)
        return h

    def _op_create(self, ctx: _Ctx) -> None:
        p = ctx.payload
        ntype = _require(p, "type")
        if ntype == "claim":
            raise OpError("bad_field", "use the 'claim' operation for claims")
        if ntype not in vocab.NODE_PREFIX or ntype == "branch":
            raise OpError("bad_field", f"unknown node type {ntype!r}")
        if ntype == "assumption":
            self._create_assumption(ctx, p)
            return

        dedupe = None
        if ntype == "evidence":
            src = self._node(_require(p, "source"), "source")
            text = p.get("quote") or p.get("locator")
            if not text:
                raise OpError("missing_field", "evidence needs a 'quote' or a 'locator'")
            ek = p.get("evidence_kind", "textual")
            if ek not in vocab.EVIDENCE_KINDS:
                raise OpError("bad_field", f"evidence_kind must be one of {vocab.EVIDENCE_KINDS}")
            p = {**p, "source": src["handle"], "evidence_kind": ek}
        else:
            text = _require(p, self._TEXT_FIELD[ntype])
        if ntype == "source":
            kind = _require(p, "kind")
            if kind not in vocab.SOURCE_KINDS:
                raise OpError("bad_field", f"source kind must be one of {vocab.SOURCE_KINDS}")
            ps = p.get("publication_status", "unknown")
            if ps not in vocab.PUBLICATION_STATUSES:
                raise OpError("bad_field",
                              f"publication_status must be one of {vocab.PUBLICATION_STATUSES}")
            p = {**p, "publication_status": ps}
            if p.get("doi"):
                dedupe = "doi:" + str(p["doi"]).strip().lower()
            elif p.get("arxiv"):
                dedupe = "arxiv:" + str(p["arxiv"]).strip().lower()
        elif ntype in ("concept", "entity"):
            dedupe = ctx.idf.key(ntype, text)
        elif ntype == "method" and ctx.gen >= 5 and p.get("check_kind") is not None:
            p = self._check_method_fields(ctx, p)
        if dedupe is not None:
            row = self.conn.execute(
                "SELECT handle FROM nodes WHERE dedupe_key=?", (dedupe,)
            ).fetchone()
            if row is not None:
                ctx.notes.append(f"{ntype} already exists as {row['handle']}")
                ctx.handles.append(row["handle"])
                return
        sim = None
        if ntype in ("concept", "entity") or (ntype == "method" and ctx.gen >= 5):
            # ADR-0009 rule 6: similar methods are pointed out before a new one is used; never
            # merged (ADR-0003)
            sim = similarity_key(str(text))
            self._note_lookalikes(ctx, ntype, sim)
        if ntype == "source":
            self._note_same_source_file(ctx, p)
        art = p.get("artifact") if ntype == "method" else None
        if isinstance(art, dict) and art.get("sha256"):
            same = [r[0] for r in self.conn.execute(
                "SELECT handle FROM nodes WHERE type='method' AND "
                "json_extract(data_json, '$.artifact.sha256')=? ORDER BY created_seq",
                (art["sha256"],))]
            if same:
                # F-19: recorded, never refused; the derivation rules treat both as one path
                ctx.notes.append("the artifact is already the artifact of " + ", ".join(same)
                                 + ": runs of either show reproducibility, not an independent "
                                 "derivation")
        data = {k: v for k, v in p.items() if k not in ("type", self._TEXT_FIELD.get(ntype))}
        h = self._insert_node(ctx, ntype, str(text).strip(), dedupe_key=dedupe,
                              similarity_key=sim, data_json=canonical_json(data))
        self._prov(ctx, h, "create")
        ctx.handles.append(h)

    def _note_same_source_file(self, ctx: _Ctx, p: dict[str, Any]) -> None:
        """A source without DOI or arXiv id is never deduplicated. If another source names the
        same file hash or URL, say so: possibly the same document (ADR-0015 E1). A hint only,
        returned to the submitter and never stored. Nothing is merged: two records are
        preferable to a wrong merge (ADR-0003), and the same URL may serve another version."""
        for fld, what in (("sha256", "file hash"), ("url", "URL")):
            val = p.get(fld)
            if not isinstance(val, str) or not val.strip():
                continue
            val = val.strip().lower() if fld == "sha256" else val.strip()
            same = [r[0] for r in self.conn.execute(
                "SELECT handle FROM nodes WHERE type='source' AND "
                f"{'lower(' if fld == 'sha256' else '('}trim(json_extract(data_json, '$.{fld}')))"
                "=? ORDER BY created_seq", (val,))]
            if same:
                ctx.notes.append(
                    f"possible duplicate source: the same {what} is recorded on "
                    + ", ".join(same) + " (NOT merged; link them or deprecate one by hand if "
                    "they are the same document)")

    def _check_method_fields(self, ctx: _Ctx, p: dict[str, Any]) -> dict[str, Any]:
        """ADR-0009 E1 / rule 5: a method meant for checks states its kind, preconditions,
        limits of validity and the widest scope it can reach; code-based kinds name their
        artifact by hash. Methods are immutable: a change is a new method (SUPERSEDES)."""
        kind = p.get("check_kind")
        if kind not in vocab.CHECK_KINDS:
            raise OpError("bad_field", f"check_kind must be one of {vocab.CHECK_KINDS}")
        out = dict(p)
        for key in ("preconditions", "limits"):
            val = p.get(key)
            if not isinstance(val, list) or not val:
                raise OpError("missing_field", f"a check method needs {key} (non-empty list): "
                              "assumptions and limits of validity are documented (ADR-0009 "
                              "rule 5)")
            out[key] = [_justification(v, f"{key} entry") for v in val]
        scope = p.get("scope")
        if scope not in vocab.KIND_SCOPES[kind]:
            raise OpError("bad_field", f"scope of a {kind} method must be one of "
                          f"{vocab.KIND_SCOPES[kind]}")
        art = p.get("artifact")
        if art is not None:
            sha = _ref(art, "artifact")
            for r in self.conn.execute(
                "SELECT handle FROM nodes WHERE type='method' "
                "AND json_extract(data_json, '$.artifact.sha256')=? ORDER BY created_seq", (sha,)
            ):
                ctx.notes.append(f"a method with the same artifact exists as {r[0]}; reuse it "
                                 "unless this is deliberate (not merged)")
        elif kind in ("formal_proof", "symbolic", "enumeration", "numerical"):
            ctx.notes.append("no artifact {ref, sha256}: checks with this method stay at most "
                             "claimed")
        if ctx.gen >= 6:
            out = self._check_method_description(p, out, kind)
        return out

    @staticmethod
    def _check_method_description(p: dict[str, Any], out: dict[str, Any], kind: str
                                  ) -> dict[str, Any]:
        """ADR-0010 E2: optional inventory fields of a check method, validated when present."""
        for key in ("principle", "inputs", "outputs"):
            if p.get(key) is not None:
                out[key] = _justification(p.get(key), key)
        routes = p.get("routes")
        if routes is not None:
            if not isinstance(routes, list) or not routes:
                raise OpError("bad_field", "routes must be a non-empty list")
            for rt in routes:
                if rt not in vocab.ROUTES:
                    raise OpError("bad_field", f"route {rt!r} is not one of {vocab.ROUTES}")
                if vocab.ROUTE_KIND[rt] != kind:
                    raise OpError("bad_field", f"route {rt} belongs to the check kind "
                                  f"{vocab.ROUTE_KIND[rt]}, not {kind}")
        # where the method's artifact lives ("origin" is a controlled field of the task layer)
        loc = p.get("location")
        if loc is not None and (not isinstance(loc, dict) or not all(
                isinstance(loc.get(k), str) and loc[k].strip()
                for k in ("repo", "commit", "path"))):
            raise OpError("bad_field", "location must be {repo, commit, path}")
        return out

    # ── links ────────────────────────────────────────────────────────────────────────────────

    def _claim_assumptions(self, handle: str) -> set[str]:
        return {
            r["dst"]
            for r in self.conn.execute(
                "SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON' AND state!='retired'",
                (handle,),
            )
        }

    def _new_link(
        self, ctx: _Ctx, src: str, rel: str, dst: str, data: dict[str, Any] | None = None,
        *, premise: bool = False,
    ) -> str:
        if rel not in vocab.RELATIONS:
            raise OpError("bad_field", f"unknown relation {rel!r}")
        if rel == "DEPENDS_ON" and not premise:
            raise OpError(
                "premise_change",
                "the assumptions of a claim are part of its identity (ADR-0002 §3); state the "
                "claim with the new premises as a new version (refine/fork). Earlier review "
                "results are not carried over.",
            )
        if src == dst:
            raise OpError("bad_link", "a node cannot link to itself")
        s, d = self._node(src), self._node(dst)
        src_types, dst_types = vocab.RELATIONS[rel]
        if s["type"] not in src_types or d["type"] not in dst_types:
            raise OpError(
                "bad_link",
                f"{rel} goes from {'/'.join(sorted(src_types))} to {'/'.join(sorted(dst_types))};"
                f" got {s['type']} → {d['type']}",
            )
        for n in (s, d):
            if n["state"] in ("deprecated", "superseded"):
                raise OpError("inactive_endpoint", f"{n['handle']} is {n['state']}")
        if rel == "SUPERSEDES":
            ks = json.loads(s["data_json"] or "{}").get("check_kind")
            kd = json.loads(d["data_json"] or "{}").get("check_kind")
            if ks != kd:
                raise OpError("bad_link", f"a new version keeps the check kind ({kd} → {ks}); "
                              "a different kind is a different method")
        if rel == "CONTRADICTS":
            if (s["scope_json"] or "") != (d["scope_json"] or ""):
                raise OpError(
                    "assumption_mismatch",
                    f"{src} and {dst} have different scope; CONTRADICTS requires the same scope "
                    "(Annex F.3). Use PARTIALLY_CONTRADICTS or align the scopes.",
                )
            a_s, a_d = self._claim_assumptions(src), self._claim_assumptions(dst)
            if a_s and a_d and not (a_s & a_d):
                raise OpError(
                    "assumption_mismatch",
                    f"{src} and {dst} share no assumption; that is an assumption mismatch, not a "
                    "contradiction (Annex F.3 / B.8). Use PARTIALLY_CONTRADICTS.",
                )
        live = self.conn.execute(
            "SELECT handle FROM links WHERE src=? AND rel=? AND dst=? AND state!='retired'",
            (src, rel, dst),
        ).fetchone()
        if live is not None:
            ctx.notes.append(f"link already exists as {live['handle']}")
            return live["handle"]
        if rel == "HAS_EVIDENCE":
            # who extracted the claim from the passage: set by the engine, never by the payload
            data = {**(data or {}), "extracted_by": ctx.author["handle"] if ctx.author else None}
        state = "active" if (ctx.human_only and s["state"] == "active"
                             and d["state"] == "active") else "proposed"
        if ctx.human_only and state == "proposed" and rel != "DEPENDS_ON":
            ctx.notes.append(f"{src} {rel} {dst} is proposed because an endpoint is not active")
        h = self._next(vocab.LINK_PREFIX)
        self.conn.execute(
            "INSERT INTO links (handle, src, rel, dst, state, data_json, created_seq, updated_seq)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (h, src, rel, dst, state, canonical_json(data or {}), ctx.seq, ctx.seq),
        )
        self._prov(ctx, h, "link")
        ctx.links.add(h)
        ctx.handles.append(h)
        if state == "active":
            self._on_link_active(ctx, h)
        return h

    def _on_link_active(self, ctx: _Ctx, link: str) -> None:
        row = self._link_row(link)
        rel, src, dst = row["rel"], row["src"], row["dst"]
        ctx.links.add(link)
        if rel == "CONTRADICTS":
            reason = json.loads(row["data_json"]).get("reason") or "CONTRADICTS"
            ctx.handles.append(
                self._open_branch(ctx, src, dst, link, reason, "HUMAN_REVIEW_ONLY")
            )
        elif rel == "REPLACES":
            self._set(ctx, dst, "state", "superseded", f"replaced by {src} ({link})")

    def _open_branch(
        self, ctx: _Ctx, a: str, b: str | None, trigger: str, reason: str, merge_policy: str
    ) -> str:
        h = self._next("B")
        self.conn.execute(
            "INSERT INTO branches (handle, claim_a, claim_b, trigger, reason, merge_policy, "
            "status, created_seq) VALUES (?,?,?,?,?,?, 'OPEN', ?)",
            (h, a, b, trigger, reason, merge_policy, ctx.seq),
        )
        return h

    def _op_link(self, ctx: _Ctx) -> None:
        p = ctx.payload
        data = {k: v for k, v in p.items() if k not in ("src", "rel", "dst")}
        if ctx.gen >= rules.BRANCH_GEN and "derivation" in data and (
                p.get("rel") != "DERIVED_FROM" or not isinstance(data["derivation"], str)
                or not data["derivation"].strip()):
            raise OpError("bad_field", "derivation names an alternative derivation route of a "
                          "DERIVED_FROM link: a non-empty text (ADR-0013)")
        prov = None
        if ctx.gen >= linkprov.GEN and linkprov.FIELD in data:
            prov = self._normalize_provenance(data.pop(linkprov.FIELD))
        h = self._new_link(ctx, _require(p, "src"), _require(p, "rel"), _require(p, "dst"),
                           data)
        if prov is not None:
            self._record_provenance(ctx, h, prov, "submission", None)

    # ── ADR-0016: provenance of a relation and its counter-check (generation 13) ────────────

    def _normalize_provenance(self, raw: Any) -> dict[str, Any]:
        try:
            norm = linkprov.normalize(raw)
        except linkprov.ProvenanceError as exc:
            raise OpError(exc.code, exc.message) from exc
        for h in sorted(linkprov.named_identities(norm)):
            if self.conn.execute("SELECT 1 FROM identities WHERE handle=?", (h,)
                                 ).fetchone() is None:
                raise OpError("unknown_identity", f"{linkprov.FIELD} names {h!r}, which is "
                              "not registered")
        return norm

    def _record_provenance(self, ctx: _Ctx, link: str, norm: dict[str, Any], kind: str,
                           reason: str | None) -> None:
        author = ctx.author["handle"] if ctx.author else "-"
        sub = (norm.get("submitter") or {}).get("identity")
        if sub is not None and not conflicts.same_principal(self.conn, sub, author):
            raise OpError("conflicting_provenance",
                          f"submitter {sub} contradicts the identity chain (content by {author}); "
                          "the submitter is taken from the chain, never from the payload")
        operator = (ctx.chain[0]["handle"] if len(ctx.chain) > 1
                    and ctx.chain[0]["kind"] == "human" else None)
        n = self.conn.execute("SELECT COALESCE(MAX(version), 0) FROM link_provenance "
                              "WHERE link=?", (link,)).fetchone()[0]
        self.conn.execute(
            "INSERT INTO link_provenance (link, version, seq, kind, recorded_by, operator, "
            "participants_json, reason, data_json) VALUES (?,?,?,?,?,?,?,?,?)",
            (link, n + 1, ctx.seq, kind, author, operator,
             json.dumps(linkprov.chain_participants(ctx.chain)), reason, canonical_json(norm)),
        )
        cr = (norm.get("counterreviewer") or {}).get("identity")
        if cr is not None:
            inv = linkprov.involved(self.conn, link)
            p = conflicts.principal(self.conn, cr)
            if p in inv:
                raise OpError("not_independent",
                              f"counterreviewer {cr} cannot check {link} independently: "
                              + "; ".join(inv[p]))
        self._link_embargo_note(ctx, link)

    def _link_embargo_note(self, ctx: _Ctx, link: str) -> None:
        row = self._link_row(link)
        basis = access.frozen_basis(self.conn)
        hit = sorted(x for x in (row["src"], row["dst"]) if x in basis and ctx.seq > basis[x])
        if hit:
            ctx.notes.append("recorded, but embargoed: " + ", ".join(hit) + " belong(s) to the "
                             "frozen basis of a review round in its blind phase (ADR-0003 §2)")

    def _op_amend_link_provenance(self, ctx: _Ctx) -> None:
        if ctx.gen < linkprov.GEN:
            raise OpError("unsupported", "amend_link_provenance exists from generation 13")
        p = ctx.payload
        link = _require(p, "target")
        if not link.startswith(vocab.LINK_PREFIX + "-"):
            raise OpError("bad_field", "target must be a link (L-n)")
        self._link_row(link)
        reason = _justification(p.get("reason"), "reason")
        norm = self._normalize_provenance(p.get(linkprov.FIELD))
        self._record_provenance(ctx, link, norm, "amendment", reason)

    def _op_review_link(self, ctx: _Ctx) -> None:
        if ctx.gen < linkprov.GEN:
            raise OpError("unsupported", "review_link exists from generation 13")
        p = ctx.payload
        link = _require(p, "target")
        if not link.startswith(vocab.LINK_PREFIX + "-"):
            raise OpError("bad_field", "target must be a link (L-n)")
        row = self._link_row(link)
        if row["state"] == "retired":
            raise OpError("bad_state", f"{link} is retired")
        verdict = _require(p, "verdict")
        if verdict not in linkprov.VERDICTS:
            raise OpError("bad_field", f"verdict must be one of {linkprov.VERDICTS}")
        reason = _justification(p.get("reason"), "reason")
        parts = linkprov.chain_participants(ctx.chain)
        if not parts:
            raise OpError("no_actor", "a review needs an identity")
        inv = linkprov.involved(self.conn, link)
        hit = {h: inv[pr] for h in parts if (pr := conflicts.principal(self.conn, h)) in inv}
        if hit and verdict == "confirms":
            raise OpError("not_independent", "no self-confirmation (ADR-0016): " + "; ".join(
                f"{h} — {', '.join(r)}" for h, r in sorted(hit.items())))
        ind = linkprov.independence(self.conn, link, parts)
        author = ctx.author["handle"]
        cr = linkprov.counterreviewer(self.conn, link)
        g = self._next(linkprov.REVIEW_PREFIX)
        self.conn.execute(
            "INSERT INTO link_reviews (handle, link, verdict, reason, reviewer, participants_json,"
            " independence, assigned, seq, actor, via_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (g, link, verdict, reason, author, json.dumps(parts), ind,
             int(cr is not None and conflicts.same_principal(self.conn, cr, author)), ctx.seq,
             ctx.rec.get("actor") or "-", json.dumps(ctx.rec.get("via") or [])),
        )
        ctx.handles.append(g)
        if ind != "independent":
            ctx.notes.append(f"{g} recorded; independence {ind}"
                             + (" (origin of the link not documented)" if ind == "open" else ""))
        self._link_embargo_note(ctx, link)

    # ── Synapse roles ────────────────────────────────────────────────────────────────────────

    def _support_event(self, ctx: _Ctx, claim: str, *, evidential: bool, link: str | None) -> None:
        self.conn.execute(
            "INSERT INTO support_events (claim, seq, evidential, link, actor, via_json) "
            "VALUES (?,?,?,?,?,?)",
            (claim, ctx.seq, int(evidential), link, ctx.rec.get("actor") or "-",
             json.dumps(ctx.rec.get("via") or [])),
        )

    def _op_support(self, ctx: _Ctx) -> None:
        p = ctx.payload
        target = self._node(_require(p, "target"), "claim")
        ev = p.get("evidence")
        link = None
        if ev is not None:
            e = self._node(ev, "evidence", "source")
            rel = "HAS_EVIDENCE" if e["type"] == "evidence" else "SUPPORTED_BY"
            link = self._new_link(ctx, target["handle"], rel, e["handle"],
                                  {"note": p["note"]} if p.get("note") else None)
        else:
            ctx.notes.append("support without evidence is recorded as social, not evidential "
                             "(paper §10.12)")
        self._support_event(ctx, target["handle"], evidential=ev is not None, link=link)
        self._prov(ctx, target["handle"], "support")

    def _op_challenge(self, ctx: _Ctx) -> None:
        p = ctx.payload
        target = self._node(_require(p, "target"), "claim")
        reason = _require(p, "reason")
        against = p.get("against")
        if against is None:
            self._objection(ctx, target["handle"], kind=p.get("kind", "other"),
                            severity=p.get("severity", "major"), text=reason)
        else:
            other = self._node(against, "claim", "evidence", "source")
            rel = "CONTRADICTS" if other["type"] == "claim" else "CONTRADICTED_BY"
            self._new_link(ctx, target["handle"], rel, other["handle"], {"reason": reason})
        self._prov(ctx, target["handle"], "challenge")

    def _op_annotate(self, ctx: _Ctx) -> None:
        p = ctx.payload
        target = _require(p, "target")
        if target.startswith("L-"):
            self._link_row(target)
        elif target.startswith("B-"):
            self._branch(target)
        elif target.startswith(("R-", "V-", "O-")):
            table = {"R": "rounds", "V": "reviews", "O": "objections"}[target[0]]
            if self.conn.execute(f"SELECT 1 FROM {table} WHERE handle=?", (target,)
                                 ).fetchone() is None:
                raise OpError("unknown_handle", f"{target!r} does not exist")
        else:
            self._node(target)
        self._annotation(ctx, target, "note", _require(p, "text"))

    def _annotation(self, ctx: _Ctx, target: str, kind: str, text: str) -> str:
        x = self._next("X")
        self.conn.execute(
            "INSERT INTO annotations (handle, target, kind, text, seq, actor) "
            "VALUES (?,?,?,?,?,?)",
            (x, target, kind, text, ctx.seq, ctx.rec.get("actor") or "-"),
        )
        ctx.handles.append(x)
        return x

    # ── governance ───────────────────────────────────────────────────────────────────────────

    def _op_register_identity(self, ctx: _Ctx) -> None:
        p = ctx.payload
        kind = _require(p, "kind")
        if kind not in mivp.IDENTITY_KINDS:
            raise OpError("bad_field", f"kind must be one of {mivp.IDENTITY_KINDS}")
        n = self.conn.execute("SELECT COUNT(*) FROM identities").fetchone()[0]
        if n == 0 and kind != "human":
            raise OpError("bootstrap", "the first identity must be a human")
        label = _require(p, "label")
        family = p.get("model_family")
        if kind == "llm" and not family:
            raise OpError("missing_field", "an llm identity needs model_family")
        if family is not None:
            family = str(family).strip().lower()
            if family == "human":
                raise OpError("bad_field", "'human' is reserved for human reviewers")
        extra: dict[str, Any] = {}
        if p.get("harness"):
            if kind != "tool":
                raise OpError("bad_field", "only a tool can be a review harness")
            extra["harness"] = True
        if p.get("automation"):
            if kind != "tool":
                raise OpError("bad_field", "only a tool can be an automation identity")
            extra["automation"] = True
        hashes = {k: p.get(k) for k in ("mh", "ph", "rh")}
        verification = p.get("verification")
        if kind == "llm" and p.get("declared_model") and not hashes["mh"]:
            d = mivp.declared_identity(p["declared_model"], policy=p.get("policy"),
                                       runtime=p.get("runtime"))
            hashes = {k: d[k] for k in ("mh", "ph", "rh")}
            verification = verification or "declared"
        verification = verification or "unverified"
        if verification not in mivp.VERIFICATION_LEVELS:
            raise OpError("bad_field", f"verification must be one of {mivp.VERIFICATION_LEVELS}")
        if verification in ("soft", "strong"):
            raise OpError("unsupported", "soft/strong attestation is not implemented yet "
                          "(Phase 5); register as declared or unverified")
        cih = None
        if all(hashes.values()):
            try:
                cih = mivp.composite_instance_hash(hashes["mh"], hashes["ph"], hashes["rh"])
            except ValueError as exc:
                raise OpError("bad_field", f"mh/ph/rh must be hex: {exc}") from exc
        same = self.conn.execute(
            "SELECT handle, cih FROM identities WHERE kind=? AND label=? ORDER BY created_seq",
            (kind, label),
        ).fetchall()
        for row in same:
            if row["cih"] == cih:
                ctx.notes.append(f"identity already registered as {row['handle']}")
                ctx.handles.append(row["handle"])
                return
        if same:
            ctx.notes.append(f"{label}: configuration differs from {same[-1]['handle']} "
                             "(new CIH) — registered as a new identity")
        h = self._next(vocab.IDENTITY_PREFIX)
        self.conn.execute(
            "INSERT INTO identities (handle, kind, label, model_family, verification, mh, ph, rh,"
            " cih, pubkey, data_json, created_seq) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (h, kind, label, family, verification, hashes["mh"], hashes["ph"], hashes["rh"], cih,
             p.get("pubkey"), canonical_json(extra), ctx.seq),
        )
        ctx.handles.append(h)

    def _op_accept(self, ctx: _Ctx) -> None:
        target = _require(ctx.payload, "target")
        if target.startswith("L-"):
            self._accept_link(ctx, target)
            return
        node = self._node(target)
        if node["state"] != "proposed":
            raise OpError("bad_state", f"{target} is {node['state']}, not proposed")
        self._set(ctx, target, "state", "active", "accepted")
        self._prov(ctx, target, "accept")
        if node["type"] == "claim":
            # A claim and its assumptions are accepted as one unit.
            for r in self.conn.execute(
                "SELECT handle, dst FROM links WHERE src=? AND rel='DEPENDS_ON' "
                "AND state='proposed'", (target,)
            ).fetchall():
                if self._node(r["dst"])["state"] == "proposed":
                    self._set(ctx, r["dst"], "state", "active", f"accepted with {target}")
                    self._prov(ctx, r["dst"], "accept")
                self._accept_link(ctx, r["handle"])
            rest = self.conn.execute(
                "SELECT handle FROM links WHERE (src=? OR dst=?) AND state='proposed'",
                (target, target),
            ).fetchall()
            if rest:
                ctx.notes.append("still proposed (accept separately): "
                                 + ", ".join(r["handle"] for r in rest))

    def _accept_link(self, ctx: _Ctx, link: str) -> None:
        row = self._link_row(link)
        if row["state"] != "proposed":
            raise OpError("bad_state", f"{link} is {row['state']}, not proposed")
        for end in (row["src"], row["dst"]):
            if self._node(end)["state"] != "active":
                raise OpError("endpoint_not_active", f"accept {end} before {link}")
        self._set(ctx, link, "state", "active", "accepted")
        self._prov(ctx, link, "accept")
        self._on_link_active(ctx, link)

    def _op_reject(self, ctx: _Ctx) -> None:
        target = _require(ctx.payload, "target")
        reason = _require(ctx.payload, "reason")
        if target.startswith("L-"):
            lrow = self._link_row(target)
            if lrow["state"] != "proposed":
                raise OpError("bad_state", f"{target} is not proposed; use unlink")
            if lrow["rel"] == "DEPENDS_ON":
                raise OpError("premise_change", "a premise is part of the claim's identity; "
                              "reject the claim instead")
            self._set(ctx, target, "state", "retired", f"rejected: {reason}")
        else:
            if self._node(target)["state"] != "proposed":
                raise OpError("bad_state", f"{target} is not proposed; use deprecate")
            self._set(ctx, target, "state", "deprecated", f"rejected: {reason}")
            for r in self.conn.execute(
                "SELECT handle FROM links WHERE (src=? OR dst=?) AND state='proposed'",
                (target, target),
            ).fetchall():
                self._set(ctx, r["handle"], "state", "retired", f"endpoint {target} rejected")
        self._prov(ctx, target, "reject")

    def _op_deprecate(self, ctx: _Ctx) -> None:
        p = ctx.payload
        node = self._node(_require(p, "target"))
        reason = _require(p, "reason")
        self._basis_lock(ctx, [node["handle"]], f"deprecating {node['handle']}")
        if node["state"] in ("deprecated", "superseded"):
            raise OpError("bad_state", f"{node['handle']} is already {node['state']}")
        repl = p.get("replaced_by")
        if repl is not None:
            if node["type"] != "claim":
                raise OpError("bad_field", "replaced_by is only defined for claims")
            self._new_link(ctx, self._node(repl, "claim")["handle"], "REPLACES", node["handle"],
                           {"reason": reason})
        if self._node(node["handle"])["state"] != "superseded":
            self._set(ctx, node["handle"], "state", "deprecated", reason)
        self._prov(ctx, node["handle"], "deprecate")
        open_b = self.conn.execute(
            "SELECT handle FROM branches WHERE status='OPEN' AND (claim_a=? OR claim_b=?)",
            (node["handle"], node["handle"]),
        ).fetchall()
        if open_b:
            ctx.notes.append("open branches still involve this claim and stay open until "
                             "resolved: " + ", ".join(r["handle"] for r in open_b))

    def _op_unlink(self, ctx: _Ctx) -> None:
        link = _require(ctx.payload, "target")
        reason = _require(ctx.payload, "reason")
        row = self._link_row(link)
        if access.link_visible(self.conn, row):
            self._basis_lock(ctx, [row["src"], row["dst"]], f"retiring {link}")
        if row["rel"] == "DEPENDS_ON":
            raise OpError("premise_change", "a premise cannot be removed from a claim; deprecate "
                          "the assumption (the claim then needs re-review) or state a new "
                          "version of the claim")
        if row["state"] == "retired":
            raise OpError("bad_state", f"{link} is already retired")
        self._set(ctx, link, "state", "retired", reason)   # touches the link: both ends
        self._prov(ctx, link, "unlink")

    def _branch(self, handle: str) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM branches WHERE handle=?", (handle,)).fetchone()
        if row is None:
            raise OpError("unknown_handle", f"{handle!r} does not exist")
        return row

    def _op_resolve_branch(self, ctx: _Ctx) -> None:
        p = ctx.payload
        b = self._branch(_require(p, "target"))
        outcome = _require(p, "outcome")
        reason = _require(p, "reason")
        if b["status"] != "OPEN":
            raise OpError("bad_state", f"{b['handle']} is {b['status']}")
        self._basis_lock(ctx, [h for h in (b["claim_a"], b["claim_b"]) if h],
                         f"resolving {b['handle']}")
        if outcome not in policy.BRANCH_RESOLUTIONS:
            raise OpError("bad_field", f"outcome must be one of {policy.BRANCH_RESOLUTIONS}")
        if outcome == "MERGED":
            kept = _require(p, "kept")
            if kept not in (b["claim_a"], b["claim_b"]):
                raise OpError("bad_field", "kept must be one of the branch's two claims")
            other = b["claim_b"] if kept == b["claim_a"] else b["claim_a"]
            if b["trigger"].startswith("L-") and self._link_row(b["trigger"])["state"] == "active":
                self._set(ctx, b["trigger"], "state", "retired", f"branch merged: {reason}")
            if self._node(other)["state"] not in ("deprecated", "superseded"):
                self._new_link(ctx, kept, "REPLACES", other, {"reason": reason})
            ctx.touched |= {kept, other}
        self.conn.execute(
            "UPDATE branches SET status=?, resolution=?, resolved_seq=? WHERE handle=?",
            (outcome, reason, ctx.seq, b["handle"]),
        )
        self.conn.execute(
            "INSERT INTO status_history (handle, field, old, new, seq, reason) "
            "VALUES (?, 'status', 'OPEN', ?, ?, ?)", (b["handle"], outcome, ctx.seq, reason)
        )

    # ── review procedure (ADR-0001 §3) ───────────────────────────────────────────────────────

    def _round(self, handle: Any) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM rounds WHERE handle=?", (handle,)).fetchone()
        if row is None:
            raise OpError("unknown_handle", f"{handle!r} is not a review round")
        return row

    def _current_ruleset(self) -> sqlite3.Row:
        return self.conn.execute(
            "SELECT * FROM rulesets ORDER BY created_seq DESC, version DESC LIMIT 1"
        ).fetchone()

    def _op_set_ruleset(self, ctx: _Ctx) -> None:
        p = ctx.payload
        version = _require(p, "version")
        params = p.get("params") or {}
        if not isinstance(params, dict):
            raise OpError("bad_field", "params must be an object")
        if self.conn.execute("SELECT 1 FROM rulesets WHERE version=?", (version,)).fetchone():
            raise OpError("duplicate", f"rule set {version} exists; versions are immutable")
        try:
            merged = rules.validate_params(params)
        except ValueError as exc:
            raise OpError("bad_field", str(exc)) from exc
        self.conn.execute(
            "INSERT INTO rulesets VALUES (?,?,?,?)",
            (version, canonical_json(merged), rules.ruleset_hash(merged), ctx.seq),
        )
        ctx.notes.append(f"rule set {version} applies to rounds opened from now on")

    def _op_adopt_ruleset(self, ctx: _Ctx) -> None:
        """ADR-0011 E5: a documented rule change. From this journal position the rule set governs
        every claim, including claims without a review round; every claim is re-evaluated now.
        Its evaluation just before the change is kept (``reevaluations``), and status changes
        enter the status history with this sequence number. Administrative, never a review."""
        if ctx.gen < 10:
            raise OpError("unsupported", "adopt_ruleset needs engine generation 10")
        p = ctx.payload
        version = _require(p, "version")
        if self.conn.execute("SELECT 1 FROM rulesets WHERE version=?",
                             (version,)).fetchone() is None:
            raise OpError("unknown_handle", f"rule set {version} does not exist (set_ruleset)")
        reason = _justification(p.get("reason"), "reason (why the rules change)")
        prev = self.conn.execute("SELECT version FROM ruleset_adoptions ORDER BY seq DESC "
                                 "LIMIT 1").fetchone()
        previous = prev[0] if prev else None
        if previous == version:
            raise OpError("duplicate", f"{version} is already the adopted rule set")
        self.conn.execute("INSERT INTO ruleset_adoptions (seq, version, previous, reason) "
                          "VALUES (?,?,?,?)", (ctx.seq, version, previous, reason))
        claims = [r for r in self.conn.execute(
            "SELECT handle, epistemic_status, flags, status_json FROM nodes WHERE type='claim' "
            "ORDER BY created_seq")]
        for c in claims:
            self.conn.execute(
                "INSERT INTO reevaluations (seq, handle, ruleset, status, flags, status_json) "
                "VALUES (?,?,?,?,?,?)",
                (ctx.seq, c["handle"], previous, c["epistemic_status"], c["flags"],
                 c["status_json"] or ""))
            ctx.touched.add(c["handle"])
        ctx.notes.append(f"rule set {version} adopted for all claims ({len(claims)} re-evaluated; "
                         "their previous evaluation is kept)")

    def _op_open_review(self, ctx: _Ctx) -> None:
        """Open a round with a binding configuration (ADR-0002 §2): planned reviewers, required
        families, minimum number of reviews, rule set, frozen input packet + hash, dropout rule.
        """
        p = ctx.payload
        claim = self._node(_require(p, "target"), "claim")
        if claim["state"] != "active":
            raise OpError("bad_state", f"{claim['handle']} is {claim['state']}; only an accepted "
                          "claim can be reviewed")
        running = self.conn.execute(
            "SELECT handle FROM rounds WHERE claim=? AND phase IN ('blind', 'anti_delphi')",
            (claim["handle"],),
        ).fetchone()
        if running is not None:
            raise OpError("bad_state", f"round {running['handle']} is still open")
        rs = self._current_ruleset()
        params = json.loads(rs["params_json"])
        planned = _require(p, "reviewers", list)
        if len(set(planned)) != len(planned):
            raise OpError("bad_field", "reviewers must not repeat")
        families: dict[str, str] = {}
        for h in planned:
            ident = self.conn.execute("SELECT * FROM identities WHERE handle=?", (h,)).fetchone()
            if ident is None:
                raise OpError("unknown_identity", f"reviewer {h!r} is not registered")
            families[h] = _family(ident)
        if ctx.gen >= 4:
            # F-6 / ADR-0005 §1: no self-review, whoever opens the round and however it is reached
            own = sorted({h for h in planned if self._is_claim_author(ctx, h, claim["handle"])})
            if own:
                raise OpError("self_review", f"{', '.join(own)} asserted {claim['handle']} and "
                              "cannot be planned as its reviewer")
        required = p.get("required_families")
        if required is None:
            required = sorted(set(families.values()))
        missing_fam = sorted(set(required) - set(families.values()))
        if missing_fam:
            raise OpError("bad_config", "required families not covered by the planned "
                          f"reviewers: {', '.join(missing_fam)}")
        min_reviews = p.get("min_reviews", min(params["min_blind_reviews"], len(planned)))
        if not isinstance(min_reviews, int) or not 1 <= min_reviews <= len(planned):
            raise OpError("bad_config", "min_reviews must be between 1 and the number of "
                          "planned reviewers")
        sealed = bool(p.get("sealed"))
        if sealed and ctx.gen < 4:
            raise OpError("unsupported", "sealed rounds need engine generation 4")
        dropout = p.get("dropout_rule", "abort")
        if dropout not in vocab.DROPOUT_RULES:
            raise OpError("bad_config", f"dropout_rule must be one of {vocab.DROPOUT_RULES}")
        packet = packets.build_packet(
            self.conn, claim["handle"], ruleset=rs["version"], ruleset_hash=rs["hash"],
            task=p.get("task"), inputs=p.get("inputs"),
            frozen_at=(ctx.seq, ctx.rec["prev"]) if ctx.gen >= 3 else None,
        )
        phash = packets.packet_hash(packet)
        config = {
            "reviewers": list(planned),
            "families": families,
            "required_families": sorted(required),
            "min_reviews": min_reviews,
            "ruleset": rs["version"],
            "ruleset_hash": rs["hash"],
            "packet_hash": phash,
            "dropout_rule": dropout,
        }
        if sealed:
            config["sealed"] = True
            config["claim_version"] = claim["claim_id"]
        h = self._next("R")
        self.conn.execute(
            "INSERT INTO rounds (handle, claim, phase, ruleset, packet_json, packet_hash, "
            "config_json, auth, created_seq, opened_ts) VALUES (?,?, 'blind', ?,?,?,?,?,?,?)",
            (h, claim["handle"], rs["version"], canonical_json(packet), phash,
             canonical_json(config), ctx.rec.get("auth", {}).get("level", "declared"), ctx.seq,
             ctx.rec["ts"]),
        )
        # freeze the derived state as of opening (ADR-0003 §2)
        d = rules.derive(self.conn, claim["handle"], gen=ctx.gen, variants=self._variants)
        frozen = {"status": d.status, "flags": d.flags, "flag_evidence": d.flag_evidence,
                  "levels": d.levels, "reasons": d.reasons}
        if d.checks:
            frozen["checks"] = d.checks     # ADR-0009; absent before, so old caches match
        if d.own_status is not None:
            # ADR-0013: what the branch below may inherit from the frozen claim
            frozen["own_status"] = d.own_status
            if d.branch:
                frozen["branch"] = d.branch
        self.conn.execute("UPDATE rounds SET frozen_json=? WHERE handle=?",
                          (canonical_json(frozen), h))
        ctx.handles.append(h)
        ctx.touched.add(h)
        ctx.notes.append(f"blind phase open; packet_hash {phash}; planned reviewers "
                         + ", ".join(planned))

    def _op_advance_review(self, ctx: _Ctx) -> None:
        p = ctx.payload
        r = self._round(_require(p, "round"))
        to = _require(p, "to")
        cfg = json.loads(r["config_json"])
        if (r["phase"], to) == ("blind", "anti_delphi") and cfg.get("sealed"):
            # the reviews are still ciphertext: only the reveal process can disclose them
            if not p.get("premature"):
                raise OpError("sealed_round", f"{r['handle']} is sealed; disclosure happens by "
                              "disclose_round (automatic when every commitment verifies)")
            reason = _require(p, "reason")
            if cfg["dropout_rule"] != "premature_disclosure":
                raise OpError("bad_transition", f"{r['handle']} was configured with dropout "
                              "rule 'abort': abort the round instead")
            self.conn.execute("UPDATE rounds SET premature_reason=? WHERE handle=?",
                              (reason, r["handle"]))
            ctx.touched.add(r["handle"])
            ctx.notes.append("premature disclosure authorised; the reveal process discloses the "
                             "verifiable reviews, and the round does not count as a completed "
                             "blind review")
            return
        if (r["phase"], to) == ("blind", "anti_delphi"):
            submitted = {x[0] for x in self.conn.execute(
                "SELECT reviewer FROM reviews WHERE round=? AND stage='initial'", (r["handle"],))}
            outstanding = [h for h in cfg["reviewers"] if h not in submitted]
            if not outstanding:
                self.conn.execute(
                    "UPDATE rounds SET phase='anti_delphi', blind_closed_seq=?, blind_complete=1 "
                    "WHERE handle=?", (ctx.seq, r["handle"]),
                )
            elif self._failures_account_for(r, outstanding, len(submitted), cfg):
                # ADR-0007: every missing review is a recorded technical failure. Disclosure is
                # regular, but the round does not count as a completed blind review.
                self.conn.execute(
                    "UPDATE rounds SET phase='anti_delphi', blind_closed_seq=?, blind_complete=0 "
                    "WHERE handle=?", (ctx.seq, r["handle"]),
                )
                ctx.notes.append("disclosed with technical failures (no review, no verdict): "
                                 + ", ".join(outstanding))
            elif p.get("premature"):
                reason = _require(p, "reason")
                if cfg["dropout_rule"] != "premature_disclosure":
                    raise OpError("bad_transition", f"{r['handle']} was configured with dropout "
                                  "rule 'abort': abort the round instead")
                if len(submitted) < cfg["min_reviews"]:
                    raise OpError("bad_transition", f"only {len(submitted)} of the required "
                                  f"{cfg['min_reviews']} initial reviews are in")
                self.conn.execute(
                    "UPDATE rounds SET phase='anti_delphi', blind_closed_seq=?, blind_complete=0,"
                    " premature_reason=? WHERE handle=?", (ctx.seq, reason, r["handle"]),
                )
                ctx.notes.append("premature disclosure documented; this round does not count "
                                 "as a completed blind review (missing: "
                                 + ", ".join(outstanding) + ")")
            else:
                raise OpError("reviews_outstanding", "regular disclosure needs every planned "
                              "initial review; missing: " + ", ".join(outstanding))
        elif (r["phase"], to) == ("anti_delphi", "closed"):
            missing = self._revision_missing(r["handle"])
            if missing:
                ctx.notes.append("closed although these initial reviewers did not revise: "
                                 + ", ".join(missing) + " (ANTI_DELPHI_COMPLETED stays at "
                                 "'claimed')")
            self.conn.execute(
                "UPDATE rounds SET phase='closed', anti_delphi_held=1, closed_seq=? "
                "WHERE handle=?", (ctx.seq, r["handle"]),
            )
        else:
            raise OpError("bad_transition",
                          f"{r['handle']}: {r['phase']} → {to} is not allowed (blind → "
                          "anti_delphi → closed; the anti-Delphi phase is never skipped; "
                          "use abort_review to stop a round)")
        self._phase_history(ctx, r, to, p.get("reason"))
        if r["phase"] == "blind":
            self._end_of_freeze(ctx)

    def _op_abort_review(self, ctx: _Ctx) -> None:
        p = ctx.payload
        r = self._round(_require(p, "round"))
        reason = _require(p, "reason")
        if r["phase"] not in ("blind", "anti_delphi"):
            raise OpError("bad_state", f"{r['handle']} is {r['phase']}")
        self.conn.execute(
            "UPDATE rounds SET phase='aborted', aborted_reason=?, closed_seq=? WHERE handle=?",
            (reason, ctx.seq, r["handle"]),
        )
        self._phase_history(ctx, r, "aborted", reason)
        if r["phase"] == "blind":
            self._end_of_freeze(ctx)
            ctx.notes.append("aborted before disclosure: its reviews stay sealed and count "
                             "for nothing")

    # ── commit-reveal (ADR-0005 §3) ───────────────────────────────────────────────────────────

    _COMMIT_KEYS = frozenset({"round", "commitment", "ciphertext", "packet_hash"})

    def _sealed_round(self, ref: str) -> tuple[sqlite3.Row, dict[str, Any]]:
        r = self._round(ref)
        cfg = json.loads(r["config_json"])
        if not cfg.get("sealed"):
            raise OpError("bad_state", f"{r['handle']} is not a sealed round")
        return r, cfg

    def _op_commit_review(self, ctx: _Ctx) -> None:
        """A sealed initial review: commitment + ciphertext, never plaintext."""
        p = ctx.payload
        extra = sorted(set(p) - self._COMMIT_KEYS)
        if extra:
            raise OpError("bad_field", "a commitment carries only round, commitment, ciphertext "
                          "and packet_hash, never review text; refused fields: "
                          + ", ".join(extra))
        r, cfg = self._sealed_round(_require(p, "round"))
        if r["phase"] != "blind":
            raise OpError("bad_state", f"{r['handle']} is in phase {r['phase']}; commitments are "
                          "only accepted in the blind phase")
        author, _ = self._review_author(ctx)
        me = author["handle"]
        if self._is_claim_author(ctx, me, r["claim"]):
            raise OpError("self_review", f"{me} asserted {r['claim']} and cannot review it")
        if me not in cfg["reviewers"]:
            raise OpError("not_planned", f"{me} is not a planned reviewer of {r['handle']} "
                          f"({', '.join(cfg['reviewers'])})")
        prev = self.conn.execute("SELECT handle FROM review_commitments WHERE round=? AND "
                                 "reviewer=?", (r["handle"], me)).fetchone()
        if prev is not None:
            raise OpError("duplicate", f"{me} already committed in {r['handle']} "
                          f"({prev['handle']}); a commitment is immutable")
        if p.get("packet_hash") is not None and p["packet_hash"] != r["packet_hash"]:
            raise OpError("packet_mismatch", f"the round's packet_hash is {r['packet_hash']}")
        com = _require(p, "commitment")
        if not sealing.COMMITMENT_RE.match(com):
            raise OpError("bad_field", "commitment must be sha256:<64 hex digits>")
        if not sealing.ciphertext_shape_ok(p.get("ciphertext")):
            raise OpError("bad_field", "ciphertext must be base64 HPKE output of a padded "
                          f"plaintext ({sealing.PAD}-byte buckets, at most "
                          f"{sealing.MAX_CIPHERTEXT} bytes)")
        h = self._next("H")
        self.conn.execute(
            "INSERT INTO review_commitments (handle, round, reviewer, commitment, ciphertext, "
            "actor, via_json, seq, status) VALUES (?,?,?,?,?,?,?,?, 'sealed')",
            (h, r["handle"], me, com, p["ciphertext"], ctx.rec.get("actor") or "-",
             json.dumps(ctx.rec.get("via") or []), ctx.seq))
        n = self.conn.execute("SELECT COUNT(*) FROM review_commitments WHERE round=?",
                              (r["handle"],)).fetchone()[0]
        ctx.handles.append(h)
        ctx.touched.add(r["handle"])
        ctx.notes.append(f"sealed review committed ({n} of {len(cfg['reviewers'])} planned)")

    def _op_disclose_round(self, ctx: _Ctx) -> None:
        """Disclose a sealed round: every reveal is checked against its commitment by the engine.

        ``reveals`` = [{reviewer, review, nonce}], ``failures`` = [{reviewer, reason}]. Regular
        disclosure needs a verified review from every planned reviewer. Otherwise only failures
        may be recorded (no plaintext is journaled) until a human authorises a premature
        disclosure or aborts the round. A failure can never count as a review."""
        p = ctx.payload
        r, cfg = self._sealed_round(_require(p, "round"))
        if r["phase"] != "blind":
            raise OpError("bad_state", f"{r['handle']} is in phase {r['phase']}")
        reveals, failures = p.get("reveals") or [], p.get("failures") or []
        if not isinstance(reveals, list) or not isinstance(failures, list):
            raise OpError("bad_field", "reveals and failures must be lists")
        commits = {c["reviewer"]: c for c in self.conn.execute(
            "SELECT * FROM review_commitments WHERE round=? ORDER BY seq", (r["handle"],))}
        named: set[str] = set()

        def target(item: Any, what: str) -> sqlite3.Row:
            who = item.get("reviewer") if isinstance(item, dict) else None
            if who not in commits:
                raise OpError("unknown_handle", f"{what}: {who!r} has no commitment in "
                              f"{r['handle']}")
            if who in named:
                raise OpError("duplicate", f"{who} is named twice")
            if commits[who]["status"] == "revealed":
                raise OpError("bad_state", f"{commits[who]['handle']} is already revealed")
            named.add(who)
            return commits[who]

        verified: dict[str, dict[str, Any]] = {}
        for rv in reveals:
            c = target(rv, "reveal")
            review = rv.get("review")
            if not isinstance(review, dict):
                raise OpError("bad_field", "a reveal needs the review object")
            ctx_ = sealing.context(cfg["claim_version"], r["handle"], c["reviewer"],
                                   r["packet_hash"])
            try:
                ok = sealing.commitment(ctx_, review, rv.get("nonce")) == c["commitment"]
            except sealing.SealError:
                ok = False
            if not ok:
                raise OpError("commitment_mismatch", f"the reveal for {c['reviewer']} does not "
                              f"match {c['handle']}; record it as a failure instead")
            verified[c["reviewer"]] = review
        reporter = ctx.author["handle"] if ctx.author is not None else "-"
        for f in failures:
            c = target(f, "failure")
            reason = _nonempty(f.get("reason"), "failure reason")
            self.conn.execute("UPDATE review_commitments SET status='failed', failure=?, "
                              "status_seq=? WHERE handle=?", (reason, ctx.seq, c["handle"]))
            ph = self._next("P")
            self.conn.execute(
                "INSERT INTO round_problems (handle, round, kind, text, reported_by, seq) "
                "VALUES (?,?,?,?,?,?)", (ph, r["handle"], "reveal_failed",
                                         f"{c['handle']} of {c['reviewer']}: {reason}",
                                         reporter, ctx.seq))
            ctx.handles.append(ph)
        missing = [h for h in cfg["reviewers"] if h not in commits]
        unverified = [h for h in cfg["reviewers"] if h in commits and h not in verified]
        regular = not missing and not unverified
        ctx.touched.add(r["handle"])
        if not verified:
            if not failures:
                raise OpError("missing_field", "nothing to disclose or to report")
            ctx.notes.append("failures recorded; the round stays sealed. A human decides: "
                             "authorise a premature disclosure (advance_review premature) or "
                             "abort the round")
            return
        if not regular and r["premature_reason"] is None:
            raise OpError("disclosure_not_allowed", "regular disclosure needs a verified review "
                          "from every planned reviewer (missing: "
                          + (", ".join(missing + unverified)) + "); record failures without "
                          "reveals and let a human decide")
        if not regular and len(verified) < cfg["min_reviews"]:
            raise OpError("bad_transition", f"only {len(verified)} of the required "
                          f"{cfg['min_reviews']} reviews verify")
        for who in cfg["reviewers"]:
            if who not in verified:
                continue
            c = commits[who]
            review = {k: v for k, v in verified[who].items()
                      if k not in vocab.CONTROLLED_FIELDS}
            if review.get("stage", "initial") != "initial":
                raise OpError("review_invalid", f"the sealed review of {who} is not initial")
            review.update(round=r["handle"], stage="initial")
            via = json.loads(c["via_json"])
            chain = [self.conn.execute("SELECT * FROM identities WHERE handle=?",
                                       (h,)).fetchone() for h in [c["actor"], *via]]
            sub = _Ctx({**ctx.rec, "op": "submit_review", "payload": review,
                        "actor": c["actor"], "via": via},
                       human_only=all(i["kind"] == "human" for i in chain), chain=chain,
                       reveal=True)
            try:
                self._op_submit_review(sub)
            except OpError as exc:
                # only the code: the message may quote the review, which must not leak
                raise OpError("review_invalid", f"the sealed review of {who} ({c['handle']}) "
                              f"is not a valid review [{exc.code}]; record it as a failure "
                              "instead") from None
            v = next(h for h in sub.handles if h.startswith("V-"))
            self.conn.execute("UPDATE review_commitments SET status='revealed', review=?, "
                              "status_seq=? WHERE handle=?", (v, ctx.seq, c["handle"]))
            ctx.handles += sub.handles
            ctx.touched |= sub.touched
            ctx.links |= sub.links
        self.conn.execute(
            "UPDATE rounds SET phase='anti_delphi', blind_closed_seq=?, blind_complete=? "
            "WHERE handle=?", (ctx.seq, int(regular), r["handle"]))
        self._phase_history(ctx, r, "anti_delphi",
                            "disclosure: every commitment verified" if regular else
                            f"premature disclosure: {r['premature_reason']}")
        self._end_of_freeze(ctx)
        ctx.notes.append(
            f"{len(verified)} sealed review(s) verified and disclosed"
            + ("" if regular else "; premature: the round does not count as a completed blind "
               "review (not verified: " + ", ".join(missing + unverified) + ")"))

    def _status_logic(self, r: sqlite3.Row) -> int:
        return int(rules.load_params(self.conn, r["ruleset"]).get("status_logic", 1))

    def _same_pass_objections(self, r: sqlite3.Row, me: str, n_mine: int) -> set[str]:
        """Status logic 2 (ADR-0008 §2): a revision in anti-Delphi pass k answers the objections
        that existed before that pass. Objections raised with another reviewer's k-th or later
        revision belong to the same (or a later) pass and bind the next one, so every revision of
        a pass is checked against the same information state, whatever the order of submission.
        ``n_mine``: the reviewer's reviews so far (initial + revisions), so this is pass n_mine."""
        if self._status_logic(r) < 2:
            return set()
        k = n_mine
        out = set()
        for o in self.conn.execute(
                "SELECT o.handle, o.raised_by, v.seq AS vseq FROM objections o "
                "JOIN reviews v ON v.handle=o.review WHERE o.round=? AND o.raised_by!=? "
                "AND v.stage='revision'", (r["handle"], me)):
            j = self.conn.execute(
                "SELECT COUNT(*) FROM reviews WHERE round=? AND reviewer=? AND "
                "stage='revision' AND seq<=?", (r["handle"], o["raised_by"], o["vseq"])
            ).fetchone()[0]
            if j >= k:
                out.add(o["handle"])
        return out

    def _failures_account_for(self, r: sqlite3.Row, outstanding: list[str], n_submitted: int,
                              cfg: dict[str, Any]) -> bool:
        if self._status_logic(r) < 2 or n_submitted < cfg["min_reviews"]:
            return False
        failed = {x[0] for x in self.conn.execute(
            "SELECT reviewer FROM review_failures WHERE round=?", (r["handle"],))}
        return all(h in failed for h in outstanding)

    def _op_report_review_failure(self, ctx: _Ctx) -> None:
        """ADR-0007: record that a planned initial review failed for technical reasons. Logistics
        only: it is no review, carries no verdict and never counts as dissent or support."""
        p = ctx.payload
        r = self._round(_require(p, "round"))
        reviewer = _require(p, "reviewer")
        reason = _justification(p.get("reason"), "failure reason")
        if self._status_logic(r) < 2:
            raise OpError("bad_state", f"{r['handle']} uses rule set {r['ruleset']}, which has "
                          "no technical-failure handling (status_logic 2 needed)")
        if r["phase"] != "blind":
            raise OpError("bad_state", f"{r['handle']} is {r['phase']}; failures are recorded "
                          "for missing initial reviews in the blind phase")
        cfg = json.loads(r["config_json"])
        if reviewer not in cfg["reviewers"]:
            raise OpError("bad_field", f"{reviewer} is not a planned reviewer of {r['handle']}")
        if self.conn.execute("SELECT 1 FROM reviews WHERE round=? AND reviewer=? AND "
                             "stage='initial'", (r["handle"], reviewer)).fetchone():
            raise OpError("bad_state", f"{reviewer} has submitted an initial review")
        if self.conn.execute("SELECT 1 FROM review_failures WHERE round=? AND reviewer=?",
                             (r["handle"], reviewer)).fetchone():
            raise OpError("duplicate", f"failure of {reviewer} in {r['handle']} is recorded")
        self.conn.execute(
            "INSERT INTO review_failures (round, reviewer, reason, reported_by, seq) "
            "VALUES (?,?,?,?,?)", (r["handle"], reviewer, reason, ctx.author["handle"], ctx.seq))
        ctx.handles.append(r["handle"])
        ctx.touched.add(r["handle"])
        ctx.touched.add(r["claim"])

    def _op_auto_advance(self, ctx: _Ctx) -> None:
        """A regular transition whose conditions all hold (ADR-0005 §4). Every exception —
        premature disclosure, closing with missing revisions, aborting — stays a human act."""
        p = ctx.payload
        r = self._round(_require(p, "round"))
        to = _require(p, "to")
        cfg = json.loads(r["config_json"])
        if (r["phase"], to) == ("blind", "anti_delphi"):
            if cfg.get("sealed"):
                raise OpError("sealed_round", f"{r['handle']} is sealed: use disclose_round")
        elif (r["phase"], to) == ("anti_delphi", "closed"):
            missing = self._revision_missing(r["handle"])
            if missing:
                raise OpError("needs_human", "not every initial reviewer revised ("
                              + ", ".join(missing) + "); closing anyway is a human decision")
        else:
            raise OpError("bad_transition", f"{r['handle']}: {r['phase']} → {to} is not a "
                          "regular automatic transition")
        sub = _Ctx({**ctx.rec, "payload": {
            "round": r["handle"], "to": to,
            "reason": "automatic: every condition of the regular transition holds"}},
            human_only=ctx.human_only, chain=ctx.chain)
        self._op_advance_review(sub)
        ctx.handles += [r["handle"], *sub.handles]
        ctx.touched |= sub.touched
        ctx.links |= sub.links
        ctx.notes += sub.notes

    def _phase_history(self, ctx: _Ctx, r: sqlite3.Row, to: str, reason: Any) -> None:
        self.conn.execute(
            "INSERT INTO status_history (handle, field, old, new, seq, reason) "
            "VALUES (?, 'phase', ?, ?, ?, ?)", (r["handle"], r["phase"], to, ctx.seq, reason),
        )
        ctx.touched.add(r["handle"])

    def _revision_missing(self, rnd: str) -> list[str]:
        initial = {x[0] for x in self.conn.execute(
            "SELECT reviewer FROM reviews WHERE round=? AND stage='initial'", (rnd,))}
        revised = {x[0] for x in self.conn.execute(
            "SELECT reviewer FROM reviews WHERE round=? AND stage='revision'", (rnd,))}
        return sorted(initial - revised)

    def _review_author(self, ctx: _Ctx) -> tuple[sqlite3.Row, str]:
        author = ctx.author
        if author is None:
            raise OpError("no_actor", "a review needs an author identity")
        if author["kind"] == "human" and not ctx.human_only:
            raise OpError("bad_chain", "a human-authored review cannot pass through an LLM")
        return author, _family(author)

    def _independence(self, ctx: _Ctx, p: dict[str, Any], contaminated: bool) -> str:
        """ADR-0002 §2. ``enforced`` needs attested access separation, which no harness
        provides yet: registering a tool as harness is an organisational declaration only."""
        if contaminated:
            return "contaminated"
        harness = any(
            i["kind"] == "tool" and json.loads(i["data_json"] or "{}").get("harness")
            for i in ctx.chain
        )
        statement = p.get("independence_statement")
        if statement is not None:
            _justification(statement, "independence_statement")
        return "declared" if harness or statement else "unknown"

    _HANDLE_RE = re.compile(r"\bV-\d+\b")

    def _op_submit_review(self, ctx: _Ctx) -> None:
        p = ctx.payload
        rnd = self._round(_require(p, "round"))
        cfg = json.loads(rnd["config_json"])
        stage = p.get("stage", "initial")
        if stage not in vocab.REVIEW_STAGES:
            raise OpError("bad_field", f"stage must be one of {vocab.REVIEW_STAGES}")
        author, family = self._review_author(ctx)
        me = author["handle"]
        if ctx.gen >= 4 and self._is_claim_author(ctx, me, rnd["claim"]):
            # F-6: also catches a co-assertion made after the round was opened
            raise OpError("self_review", f"{me} asserted {rnd['claim']} and cannot review it")
        verdict = _require(p, "verdict")
        if verdict not in vocab.VERDICTS:
            raise OpError("bad_field", f"verdict must be one of {vocab.VERDICTS}")
        # ADR-0002 §1: every verdict needs a justification; a bare verdict token is none
        _justification(p.get("rationale"), "rationale")
        deriv = p.get("derivation") or {"kind": "none"}
        if not isinstance(deriv, dict) or deriv.get("kind") not in vocab.DERIVATION_KINDS:
            raise OpError("bad_field", f"derivation.kind must be one of {vocab.DERIVATION_KINDS}")
        if deriv["kind"] == "adopted" and not deriv.get("from"):
            raise OpError("missing_field", "an adopted derivation must name its origin (from)")
        work_hash = _work_product(deriv, "derivation")
        deriv_level = "documented" if work_hash else "claimed"
        comp = p.get("computation")
        if comp is not None:
            if not isinstance(comp, dict):
                raise OpError("bad_field", "computation must be an object")
            _work_product(comp, "computation")
            if comp.get("reproduces") is not None and not isinstance(comp.get("matches"), bool):
                raise OpError("bad_field", "a reproduction needs matches: true | false")
        mine = self.conn.execute(
            "SELECT * FROM reviews WHERE round=? AND reviewer=? ORDER BY seq", (rnd["handle"], me)
        ).fetchall()
        others = {x[0] for x in self.conn.execute(
            "SELECT handle FROM reviews WHERE round=? AND reviewer!=?", (rnd["handle"], me))}
        contaminated = bool(p.get("prior_exposure"))
        revises = None
        inherited: str | None = None

        if stage == "initial":
            if cfg.get("sealed") and not ctx.reveal:
                raise OpError("sealed_round", f"{rnd['handle']} is sealed: submit commit_review "
                              "(commitment + ciphertext); the review is journaled at disclosure")
            if rnd["phase"] != "blind":
                raise OpError("bad_state", f"{rnd['handle']} is in phase {rnd['phase']}; initial "
                              "reviews are only accepted in the blind phase")
            if me not in cfg["reviewers"]:
                raise OpError("not_planned", f"{me} is not a planned reviewer of "
                              f"{rnd['handle']} ({', '.join(cfg['reviewers'])})")
            if mine:
                raise OpError("duplicate", f"{me} already reviewed in {rnd['handle']} "
                              f"({mine[0]['handle']}); an initial review is immutable")
            if p.get("packet_hash") != rnd["packet_hash"]:
                raise OpError("packet_mismatch", "the review must cite the round's packet_hash "
                              f"{rnd['packet_hash']}")
            cited = set(self._HANDLE_RE.findall(canonical_json(p))) & others
            if cited:
                raise OpError("blind_violation", "an initial review cannot refer to other reviews "
                              f"of the same round ({', '.join(sorted(cited))})")
            if ctx.gen >= 4:
                prior = conflicts.prior_involvement(self.conn, rnd["claim"], rnd["created_seq"])
                if ctx.gen >= 10:
                    # ADR-0011 E2: work on the claim's checks ends blindness too, and the same
                    # principal under another handle is the same reviewer
                    for k, v in conflicts.check_involvement(self.conn, rnd["claim"],
                                                            rnd["created_seq"]).items():
                        prior[k] = sorted(set(prior.get(k, [])) | set(v))
                    mine = sorted({x for k, v in prior.items()
                                   if conflicts.same_principal(self.conn, k, me) for x in v})
                else:
                    mine = prior.get(me, [])
                if mine:
                    contaminated = True
                    ctx.notes.append(f"{me} was involved before {rnd['handle']} opened ("
                                     + "; ".join(mine) + "): independence recorded as "
                                     "contaminated")
        else:
            if rnd["phase"] != "anti_delphi":
                raise OpError("bad_state", f"{rnd['handle']} is in phase {rnd['phase']}; "
                              "revisions belong to the anti-Delphi phase")
            if not mine:
                raise OpError("bad_state", "only reviewers with an initial review can revise")
            revises = _require(p, "revises")
            if revises != mine[-1]["handle"]:
                raise OpError("bad_field", f"revises must name your latest review "
                              f"{mine[-1]['handle']}")
            prev = mine[-1]
            prev_body = json.loads(prev["body_json"])
            changed = (verdict != prev["verdict"]
                       or (p.get("rationale") or "") != (prev_body.get("rationale") or ""))
            if changed:
                _justification(p.get("change_reason"), "change_reason (verdict or rationale "
                               f"differs from {prev['handle']}; the earlier review stays)")
            self._check_cross_examination(rnd["handle"], me, p.get("cross_examination"))
            if any(m["independence"] == "contaminated" for m in mine):
                contaminated = True
            inherited = mine[0]["independence"]

        objs = p.get("objections") or []
        cexs = p.get("counterexamples") or []
        if not isinstance(objs, list) or not isinstance(cexs, list):
            raise OpError("bad_field", "objections and counterexamples must be lists")
        if verdict == "refute" and not (objs or cexs):
            own_live = [o for o in self.conn.execute(
                "SELECT handle FROM objections WHERE round=? AND raised_by=?",
                (rnd["handle"], me)) if rules.objection_state(self.conn, o[0]) != "withdrawn"]
            conceded = any(isinstance(x, dict) and x.get("stance") == "concede"
                           for x in (p.get("responses") or []))
            conceded = conceded or self.conn.execute(
                "SELECT 1 FROM objection_responses r JOIN objections o ON o.handle=r.objection "
                "WHERE o.round=? AND r.responder=? AND r.stance='concede'", (rnd["handle"], me)
            ).fetchone() is not None
            if not (own_live or conceded):
                raise OpError("unreasoned_dissent", "refute needs at least one objection or "
                              "counterexample, own or conceded (Alexandria V.6)")

        responses = p.get("responses") or []
        if not isinstance(responses, list):
            raise OpError("bad_field", "responses must be a list")
        answered = {x.get("objection") for x in responses if isinstance(x, dict)}
        if stage == "revision":
            same_pass = self._same_pass_objections(rnd, me, len(mine))
            owed = [
                o["handle"] for o in self.conn.execute(
                    "SELECT handle, raised_by FROM objections WHERE round=? AND raised_by!=? "
                    "ORDER BY seq", (rnd["handle"], me))
                if rules.objection_state(self.conn, o["handle"]) == "open"
                and o["handle"] not in same_pass
                and self.conn.execute(
                    "SELECT 1 FROM objection_responses WHERE objection=? AND responder=?",
                    (o["handle"], me)).fetchone() is None
                and o["handle"] not in answered
            ]
            if owed:
                raise OpError("response_required", "a revision must rebut or concede every open "
                              "objection of the others: " + ", ".join(owed))

        basis: list[str] = []
        for b in p.get("basis") or []:
            n = self._node(b, "source", "evidence")
            for h in (n["handle"], _jdata(n).get("source") if n["type"] == "evidence" else None):
                if h and h not in basis:
                    basis.append(h)

        body = {k: v for k, v in p.items() if k not in ("round", "stage", "packet_hash")}
        body_json = canonical_json(body)
        h = self._next("V")
        self.conn.execute(
            "INSERT INTO reviews (handle, round, claim, reviewer, reviewer_kind, family, stage, "
            "revises, verdict, derivation_kind, derivation_from, derivation_level, work_hash, "
            "independence, body_json, body_hash, seq) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (h, rnd["handle"], rnd["claim"], me, author["kind"], family, stage, revises, verdict,
             deriv["kind"], deriv.get("from"), deriv_level, work_hash,
             # a revision keeps the independence of its initial review unless contaminated
             "contaminated" if contaminated else (inherited
                                                   or self._independence(ctx, p, False)),
             body_json,
             "sha256:" + sha256_hex(body_json), ctx.seq),
        )
        for b in basis:
            self.conn.execute("INSERT INTO review_basis VALUES (?, ?)", (h, b))
        ctx.handles.append(h)
        ctx.touched.add(rnd["claim"])
        if deriv["kind"] == "own" and not work_hash:
            ctx.notes.append("own derivation is only claimed (no steps or artifact): it does not "
                             "count as an independent line")
        ostage = "initial" if stage == "initial" else "anti_delphi"
        for c in cexs:
            text = c.get("text") if isinstance(c, dict) else c
            sev = (c.get("severity") if isinstance(c, dict) else None) or "critical"
            self._objection(ctx, rnd["claim"], kind="counterexample", severity=sev,
                            text=_justification(text, "counterexample"), rnd=rnd["handle"],
                            review=h, stage=ostage, raised_by=me)
        for o in objs:
            if not isinstance(o, dict):
                raise OpError("bad_field", "an objection is {kind, severity, text}")
            self._objection(ctx, rnd["claim"], kind=o.get("kind", "other"),
                            severity=o.get("severity", "major"),
                            text=_justification(o.get("text"), "objection"), rnd=rnd["handle"],
                            review=h, stage=ostage, raised_by=me, against=o.get("against"))
        for x in responses:
            if not isinstance(x, dict):
                raise OpError("bad_field", "a response is {objection, stance, reason}")
            self._respond(ctx, x.get("objection"), x.get("stance"), x.get("reason"), me, h)
        if ctx.rec.get("stripped"):
            ctx.notes.append("review provenance comes from the identity chain only")

    def _check_cross_examination(self, rnd: str, me: str, cx: Any) -> None:
        """ADR-0002 §4: a revision documents the counter-examination, also when nothing was
        found. Repeating the initial verdict is not enough."""
        if not isinstance(cx, dict):
            raise OpError("cross_examination_required",
                          "a revision must document its cross-examination: "
                          + ", ".join(vocab.CROSS_EXAMINATION_FIELDS))
        missing = [f for f in vocab.CROSS_EXAMINATION_FIELDS if f not in cx]
        if missing:
            raise OpError("cross_examination_required", "missing: " + ", ".join(missing))
        others = {r[0]: r[1] for r in self.conn.execute(
            "SELECT handle, reviewer FROM reviews WHERE round=? AND stage='initial' "
            "AND reviewer!=?", (rnd, me))}
        examined = cx["examined"]
        if not isinstance(examined, list):
            raise OpError("bad_field", "examined must be a list")
        seen = set()
        for e in examined:
            if not isinstance(e, dict) or e.get("finding") not in vocab.EXAMINATION_FINDINGS:
                raise OpError("bad_field", "examined entries are {review, finding: holds | fails "
                              "| unclear, note}")
            target = self.conn.execute(
                "SELECT round, reviewer FROM reviews WHERE handle=?", (e.get("review"),)
            ).fetchone()
            if target is None or target["round"] != rnd or target["reviewer"] == me:
                raise OpError("bad_field", f"{e.get('review')!r} is not another reviewer's "
                              "review in this round")
            _justification(e.get("note"), f"examination note on {e['review']}")
            seen.add(e["review"])
        unexamined = sorted(set(others) - seen)
        if unexamined:
            raise OpError("cross_examination_required", "every other initial review must be "
                          "examined; missing: " + ", ".join(unexamined))
        for f in ("weaknesses_sought", "counterarguments_considered", "common_failure_modes"):
            items = cx[f]
            if not isinstance(items, list) or not items:
                raise OpError("cross_examination_required", f"{f} must list what was examined")
            for it in items:
                _justification(it, f)
        if not isinstance(cx["remaining_objections"], list):
            raise OpError("bad_field", "remaining_objections must be a list (may be empty)")
        _justification(cx["verdict_reason"], "verdict_reason")

    # ── objections ───────────────────────────────────────────────────────────────────────────

    def _objection(self, ctx: _Ctx, claim: str, *, kind: str, severity: str, text: str,
                   rnd: str | None = None, review: str | None = None, stage: str = "free",
                   raised_by: str | None = None, against: Any = None) -> str:
        if kind not in vocab.OBJECTION_KINDS:
            raise OpError("bad_field", f"objection kind must be one of {vocab.OBJECTION_KINDS}")
        if severity not in vocab.SEVERITIES:
            raise OpError("bad_field", f"severity must be one of {vocab.SEVERITIES}")
        raiser = raised_by or (ctx.author["handle"] if ctx.author else "-")
        if against is not None:
            # ADR-0007: the objection targets one review's reasoning, not the claim as a whole;
            # ADR-0009: or one recorded check of the claim (it then suspends only that check)
            t = self.conn.execute("SELECT claim FROM reviews WHERE handle=?",
                                  (against,)).fetchone()
            if t is None and ctx.gen >= 5:
                t = self.conn.execute("SELECT claim FROM checks WHERE handle=?",
                                      (against,)).fetchone()
            if t is None or t["claim"] != claim:
                raise OpError("bad_field", f"against must name a review or check of {claim}")
        h = self._next("O")
        self.conn.execute(
            "INSERT INTO objections (handle, claim, round, review, stage, raised_by, kind, "
            "severity, text, seq, against) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (h, claim, rnd, review, stage, raiser, kind, severity, text, ctx.seq, against),
        )
        ctx.handles.append(h)
        ctx.touched.add(claim)
        return h

    def _respond(self, ctx: _Ctx, objection: Any, stance: Any, reason: Any, responder: str,
                 review: str | None) -> None:
        o = self.conn.execute("SELECT * FROM objections WHERE handle=?", (objection,)).fetchone()
        if o is None:
            raise OpError("unknown_handle", f"{objection!r} is not an objection")
        if stance not in vocab.STANCES:
            raise OpError("bad_field", f"stance must be one of {vocab.STANCES}")
        reason = _justification(reason, "response reason")
        if stance == "withdraw" and responder != o["raised_by"]:
            raise OpError("forbidden", "only the raiser can withdraw an objection")
        if stance != "withdraw" and responder == o["raised_by"]:
            raise OpError("bad_field", "the raiser can only withdraw their own objection")
        if o["round"]:
            phase = self._round(o["round"])["phase"]
            if phase == "blind":
                raise OpError("blind_violation", "objections of a blind round are not disclosed "
                              "yet; respond in the anti-Delphi phase")
        self.conn.execute(
            "INSERT INTO objection_responses (objection, responder, stance, reason, review, seq) "
            "VALUES (?,?,?,?,?,?)", (o["handle"], responder, stance, reason, review, ctx.seq),
        )
        ctx.touched.add(o["claim"])

    def _op_raise_objection(self, ctx: _Ctx) -> None:
        p = ctx.payload
        if ctx.gen >= 5 and isinstance(p.get("target"), str) and p["target"].startswith(
                vocab.NODE_PREFIX["method"] + "-"):
            # ADR-0009 rule 5: an objection against a method suspends every check using it
            method = self._node(p["target"], "method")
            if p.get("round") is not None or p.get("against") is not None:
                raise OpError("bad_field", "an objection against a method has no round and no "
                              "against")
            self._objection(ctx, method["handle"], kind=_require(p, "kind"),
                            severity=p.get("severity", "major"),
                            text=_justification(p.get("text"), "objection"))
            ctx.touched |= self._checks_using(method["handle"])
            return
        claim = self._node(_require(p, "target"), "claim")
        rnd = p.get("round")
        stage = "free"
        if rnd is not None:
            r = self._round(rnd)
            if r["claim"] != claim["handle"]:
                raise OpError("bad_field", f"{rnd} reviews {r['claim']}")
            if r["phase"] != "anti_delphi":
                raise OpError("bad_state", "inside a round, objections are raised in a review "
                              "(blind phase) or during the anti-Delphi phase")
            stage = "anti_delphi"
        self._objection(ctx, claim["handle"], kind=_require(p, "kind"),
                        severity=p.get("severity", "major"),
                        text=_justification(p.get("text"), "objection"), rnd=rnd,
                        stage=stage, against=p.get("against"))

    def _op_respond_objection(self, ctx: _Ctx) -> None:
        p = ctx.payload
        if ctx.author is None:
            raise OpError("no_actor", "a response needs an author")
        self._respond(ctx, _require(p, "objection"), _require(p, "stance"), p.get("reason"),
                      ctx.author["handle"], None)

    def _op_dismiss_objection(self, ctx: _Ctx) -> None:
        p = ctx.payload
        o = self.conn.execute(
            "SELECT * FROM objections WHERE handle=?", (_require(p, "objection"),)
        ).fetchone()
        if o is None:
            raise OpError("unknown_handle", "unknown objection")
        if o["dismissed"]:
            raise OpError("bad_state", f"{o['handle']} is already dismissed")
        reason = _require(p, "reason")
        self.conn.execute("UPDATE objections SET dismissed=?, dismissed_seq=? WHERE handle=?",
                          (reason, ctx.seq, o["handle"]))
        self.conn.execute(
            "INSERT INTO status_history (handle, field, old, new, seq, reason) "
            "VALUES (?, 'objection', NULL, 'dismissed', ?, ?)", (o["handle"], ctx.seq, reason),
        )
        ctx.touched.add(o["claim"])
        ctx.notes.append("dismissal is administrative (inadmissible), not a scientific rebuttal")

    # ── assurance outside reviews ────────────────────────────────────────────────────────────

    def _assurance(self, ctx: _Ctx, claim: str, kind: str, subject: str | None, verdict: str,
                   data: dict[str, Any]) -> None:
        self.conn.execute(
            "INSERT INTO assurance_events (claim, kind, actor, subject, verdict, data_json, seq) "
            "VALUES (?,?,?,?,?,?,?)",
            (claim, kind, ctx.author["handle"] if ctx.author else "-", subject, verdict,
             canonical_json(data), ctx.seq),
        )
        ctx.touched.add(claim)

    def _op_check_extraction(self, ctx: _Ctx) -> None:
        p = ctx.payload
        link = self._link_row(_require(p, "link"))
        if link["rel"] != "HAS_EVIDENCE":
            raise OpError("bad_field", "check_extraction applies to a HAS_EVIDENCE link")
        verdict = _require(p, "verdict")
        if verdict not in ("faithful", "unfaithful"):
            raise OpError("bad_field", "verdict must be faithful | unfaithful")
        extractor = json.loads(link["data_json"]).get("extracted_by")
        checker = ctx.author["handle"] if ctx.author else None
        if checker is None or checker == extractor or (
                ctx.gen >= 10 and conflicts.same_principal(self.conn, checker, extractor)):
            raise OpError("forbidden", "the extraction must be checked by a different identity "
                          f"than the extractor ({extractor})")
        note = p.get("note") or ""
        self._assurance(ctx, link["src"], "extraction_check", link["handle"], verdict,
                        {"note": note, "extractor": extractor})
        if verdict == "unfaithful":
            self._objection(ctx, link["src"], kind="extraction", severity="major",
                            text=f"extraction via {link['handle']} judged unfaithful: {note}")

    def _op_record_external_confirmation(self, ctx: _Ctx) -> None:
        """An external expert's judgement, recorded by a human administrator. ``claimed`` when
        only described; ``documented`` when the evidence is a checkable reference
        {ref, sha256} of the expert's statement (ADR-0002 §5)."""
        p = ctx.payload
        claim = self._node(_require(p, "target"), "claim")
        verdict = _require(p, "verdict")
        if verdict not in ("confirm", "reject"):
            raise OpError("bad_field", "verdict must be confirm | reject")
        expert = _require(p, "expert")
        evidence = p.get("evidence")
        if isinstance(evidence, dict):
            if not evidence.get("ref") or not _SHA256_RE.match(str(evidence.get("sha256", ""))):
                raise OpError("bad_field", "evidence must be {ref, sha256 (64 hex)} or text")
            documented = True
        else:
            _justification(evidence, "evidence")
            documented = False
            ctx.notes.append("external judgement recorded as claimed only; give evidence "
                             "{ref, sha256} of the expert's statement to document it")
        self._assurance(ctx, claim["handle"], "external_confirmation", expert, verdict,
                        {"evidence": evidence, "documented": documented,
                         "note": p.get("note")})
        if verdict == "reject":
            self._objection(ctx, claim["handle"], kind="external_rejection", severity="major",
                            text=f"external expert {expert} rejects: "
                                 f"{p.get('note') or evidence}")

    # ── sources ──────────────────────────────────────────────────────────────────────────────

    def _op_amend_source(self, ctx: _Ctx) -> None:
        p = ctx.payload
        src = self._node(_require(p, "target"), "source")
        kind = _require(p, "kind")
        if kind not in vocab.AMENDMENT_KINDS:
            raise OpError("bad_field", f"kind must be one of {vocab.AMENDMENT_KINDS}")
        note = _require(p, "note")
        affects = p.get("affects") or []
        for a in affects:
            e = self._node(a, "evidence")
            if _jdata(e).get("source") != src["handle"]:
                raise OpError("bad_field", f"{a} is not a passage of {src['handle']}")
        cur = self.conn.execute(
            "INSERT INTO source_amendments (source, kind, affects_json, note, seq) "
            "VALUES (?,?,?,?,?)", (src["handle"], kind, canonical_json(affects), note, ctx.seq),
        )
        self._prov(ctx, src["handle"], f"amend:{kind}")
        if src["handle"] in access.frozen_basis(self.conn):
            # ADR-0003 §2: recorded now, applied when no blind round has the source in its basis
            return
        self._effect_amendment(ctx, cur.lastrowid)

    def _effect_amendment(self, ctx: _Ctx, amendment_id: int) -> None:
        a = self.conn.execute("SELECT * FROM source_amendments WHERE id=?",
                              (amendment_id,)).fetchone()
        src = self._node(a["source"], "source")
        self.conn.execute("UPDATE source_amendments SET applied_seq=? WHERE id=?",
                          (ctx.seq, amendment_id))
        if a["kind"] == "retraction" and _jdata(src).get("publication_status") != "retracted":
            data = {**_jdata(src), "publication_status": "retracted"}
            self.conn.execute("UPDATE nodes SET data_json=?, updated_seq=? WHERE handle=?",
                              (canonical_json(data), ctx.seq, src["handle"]))
            self.conn.execute(
                "INSERT INTO status_history (handle, field, old, new, seq, reason) "
                "VALUES (?, 'publication_status', ?, 'retracted', ?, ?)",
                (src["handle"], _jdata(src).get("publication_status"), ctx.seq, a["note"]),
            )
        ctx.touched.add(src["handle"])

    # ── release (administrative, never a review) ─────────────────────────────────────────────

    def _op_release(self, ctx: _Ctx) -> None:
        p = ctx.payload
        claim = self._node(_require(p, "target"), "claim")
        level = _require(p, "level")
        if level not in vocab.RELEASE_STATES or level == "none":
            raise OpError("bad_field", "level must be internal | publication")
        status = claim["epistemic_status"]
        override = p.get("override_reason")
        if level == "publication" and status != "validated" and not override:
            raise OpError("override_required", f"{claim['handle']} is {status}, not validated; "
                          "publication needs a written override_reason")
        self.conn.execute(
            "INSERT INTO releases (claim, level, status_at_release, override_reason, actor, "
            "auth, seq) VALUES (?,?,?,?,?,?,?)",
            (claim["handle"], level, status, override, ctx.rec.get("actor"),
             ctx.rec.get("auth", {}).get("level", "declared"), ctx.seq),
        )
        self._set(ctx, claim["handle"], "release_state", level,
                  f"released at status {status}" + (f"; override: {override}" if override
                                                     else ""))
        if status != "validated":
            ctx.notes.append(f"released without validation (status {status}); this stays "
                             "visible and is no review")

    # ── solution attempts (ADR-0001 §7) ──────────────────────────────────────────────────────

    def _op_record_attempt(self, ctx: _Ctx) -> None:
        p = ctx.payload
        target = self._node(_require(p, "target"), "claim", "question")
        result = _require(p, "result")
        if result not in vocab.ATTEMPT_RESULTS:
            raise OpError("bad_field", f"result must be one of {vocab.ATTEMPT_RESULTS}")
        method = self._node(p["method"], "method")["handle"] if p.get("method") else None
        if result == "failure" and not p.get("failure_cause"):
            raise OpError("missing_field", "a failed attempt needs failure_cause")
        prior = [
            r[0] for r in self.conn.execute(
                "SELECT n.handle FROM nodes n JOIN links l ON l.src=n.handle AND "
                "l.rel='ATTEMPTS' AND l.dst=? WHERE n.type='attempt' "
                "AND json_extract(n.data_json, '$.result')='failure' "
                "AND json_extract(n.data_json, '$.method') IS ? ORDER BY n.created_seq",
                (target["handle"], method))
        ]
        data = {
            "target": target["handle"], "method": method, "result": result,
            "failure_cause": p.get("failure_cause"), "negative_scope": p.get("negative_scope"),
            "alternatives": p.get("alternatives") or [], "assumptions": p.get("assumptions") or [],
            "repeats": prior,
        }
        h = self._insert_node(ctx, "attempt", _require(p, "description").strip(),
                              data_json=canonical_json(data))
        self._prov(ctx, h, "attempt")
        ctx.handles.append(h)
        self._new_link(ctx, h, "ATTEMPTS", target["handle"])
        if method:
            self._new_link(ctx, h, "USES_METHOD", method)
        if prior:
            ctx.notes.append(f"repeats documented failure(s) {', '.join(prior)} with the same "
                             "target and method")
        if result == "failure":
            ctx.notes.append(f"a failed attempt does not refute {target['handle']}; it is "
                             "recorded as a reusable negative result")


    # ── checks executed outside the engine (ADR-0009) ────────────────────────────────────────

    def _checks_using(self, method: str) -> set[str]:
        return {r[0] for r in self.conn.execute(
            "SELECT handle FROM checks WHERE method=? ORDER BY seq", (method,))}

    def _op_record_check(self, ctx: _Ctx) -> None:
        """The result of a check run outside the engine (proof assistant, CAS/SMT, enumeration,
        numerical, data). Only references and hashes are journaled: the engine never executes
        code. Level and effect are derived (``rules.check_states``)."""
        p = ctx.payload
        if ctx.author is None:
            raise OpError("no_actor", "a check needs an author")
        claim = self._node(_require(p, "target"), "claim")
        method = self._node(_require(p, "method"), "method")
        mdata = json.loads(method["data_json"] or "{}")
        kind = mdata.get("check_kind")
        if kind not in vocab.RECORDED_CHECK_KINDS:
            raise OpError("bad_field", f"{method['handle']} is no method for recorded checks "
                          f"(check_kind {kind!r}; recorded: {vocab.RECORDED_CHECK_KINDS})")
        if method["state"] == "deprecated":
            raise OpError("inactive_endpoint", f"{method['handle']} was withdrawn")
        if ctx.gen >= 6:
            lineage = set(rules.method_lineage(self.conn, method["handle"]))
            about = {r[0] for r in self.conn.execute(
                "SELECT dst FROM links WHERE src=? AND rel='CONCERNS_METHOD' "
                "AND state!='retired'", (claim["handle"],))}
            if about & lineage:
                raise OpError("self_review", f"{claim['handle']} is a claim about "
                              f"{method['handle']} (or a version of it); a method cannot "
                              "confirm its own correctness (ADR-0010 E2)")
        result = _require(p, "result")
        if result not in vocab.CHECK_RESULTS:
            raise OpError("bad_field", f"result must be one of {vocab.CHECK_RESULTS}")
        scope = _require(p, "scope")
        allowed = vocab.KIND_SCOPES[kind]
        widest = mdata.get("scope")
        if widest in allowed:
            allowed = allowed[allowed.index(widest):]
        if scope not in allowed:
            raise OpError("bad_field", f"scope {scope!r} exceeds what a {kind} check with "
                          f"{method['handle']} reaches ({', '.join(allowed)})")
        data: dict[str, Any] = {"description": _justification(p.get("description"),
                                                               "description")}
        if scope == "bounded":
            data["bound"] = _justification(p.get("bound"), "bound (the range checked)")
        if kind == "enumeration" and scope == "general":
            data["domain"] = _justification(p.get("domain"), "domain (the finite domain "
                                            "enumerated completely)")
        formalization_sha = None
        if kind in vocab.FORMAL_CHECK_FLAG:
            text = _justification(p.get("formalization"), "formalization (the formal statement "
                                  "the check is about)")
            formalization_sha = sha256_hex(text)
            data["formalization"] = text
        input_sha = _ref(p["input"], "input") if p.get("input") is not None else None
        output_sha = _ref(p["output"], "output") if p.get("output") is not None else None
        data["input"], data["output"] = p.get("input"), p.get("output")
        if result == "witness_against":
            w = p.get("witness")
            if w is None or (isinstance(w, str) and not w.strip()):
                raise OpError("missing_field", "a counterexample needs its witness")
            data["witness"] = w
        if p.get("runtime") is not None:
            data["runtime"] = _justification(p.get("runtime"), "runtime")
        if ctx.gen >= 10 and p.get("prior_exposure") is not None:
            # ADR-0011 E2: a declaration can only mark a check as not independent, never as
            # independent; independence itself is derived from the journal
            pe = p["prior_exposure"]
            if (not isinstance(pe, list) or not pe
                    or not all(isinstance(x, str) and x.strip() for x in pe)):
                raise OpError("bad_field", "prior_exposure must be a non-empty list of what the "
                              "author saw before the check (handles or references)")
            data["prior_exposure"] = sorted({x.strip() for x in pe})
        art = mdata.get("artifact")
        method_sha = art.get("sha256") if isinstance(art, dict) else None
        reproduces = p.get("reproduces")
        orig = None
        if reproduces is not None:
            orig = self.conn.execute("SELECT * FROM checks WHERE handle=?",
                                     (reproduces,)).fetchone()
            if orig is None or orig["claim"] != claim["handle"] or orig["reproduces"]:
                raise OpError("bad_field", f"reproduces must name a primary check of "
                              f"{claim['handle']}")
            if orig["method"] != method["handle"] or orig["input_sha"] != input_sha:
                raise OpError("bad_field", "a reproduction runs the same method on the same "
                              f"input as {reproduces}; anything else is a check of its own")
            if self._same(ctx, orig["author"], ctx.author["handle"]):
                raise OpError("self_review", f"{reproduces} was recorded by "
                              f"{orig['author']}; a reproduction needs another identity "
                              "(from generation 10: another principal)")
            if orig["result"] != result or orig["scope"] != scope:
                raise OpError("bad_field", "a reproduction reports the result and scope of the "
                              "run it repeats; a different outcome shows in the output hash")
            if formalization_sha != orig["formalization_sha"]:
                raise OpError("bad_field", "a reproduction checks the same formalization")
        h = self._next(vocab.CHECK_PREFIX)
        self.conn.execute(
            "INSERT INTO checks (handle, claim, method, kind, result, scope, author, family, "
            "method_sha, input_sha, output_sha, formalization_sha, reproduces, data_json, seq, "
            "gen) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (h, claim["handle"], method["handle"], kind, result, scope, ctx.author["handle"],
             _family(ctx.author), method_sha, input_sha, output_sha, formalization_sha,
             reproduces, canonical_json(data), ctx.seq, ctx.gen))
        self._prov(ctx, h, "check")
        ctx.handles.append(h)
        ctx.touched.add(claim["handle"])
        if orig is not None and orig["output_sha"] != output_sha:
            # the same method on the same input gave another output: the original's result is
            # not reproducible, which is a reasoned objection against it (suspends it)
            self._objection(ctx, claim["handle"], kind="formal_error", severity="major",
                            text=f"reproduction {h} of {reproduces} with the same method and "
                                 "input produced a different output hash", against=reproduces)
            ctx.notes.append(f"{h} does not reproduce {reproduces}: objection raised")
        if result in ("rejected", "undecided", "error"):
            ctx.notes.append(f"a {result} check does not refute {claim['handle']} (ADR-0009 "
                             "rule 3); it is listed among the dead ends")
        if scope != "general" and result == "holds":
            ctx.notes.append(f"scope {scope}: no general verification (ADR-0009 rule 2)")

    def _check_row(self, handle: Any) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM checks WHERE handle=?", (handle,)).fetchone()
        if row is None:
            raise OpError("unknown_handle", f"{handle!r} is not a recorded check")
        if row["reproduces"]:
            raise OpError("bad_field", f"{handle} is a reproduction; examine {row['reproduces']}")
        return row

    def _same(self, ctx: _Ctx, a: str | None, b: str | None) -> bool:
        """Same identity; from generation 10 the same principal (ADR-0011 E1: one fingerprint,
        one principal)."""
        if ctx.gen < 10:
            return a is not None and a == b
        return conflicts.same_principal(self.conn, a, b)

    def _is_claim_author(self, ctx: _Ctx, who: str, claim: str) -> bool:
        authors = conflicts.claim_authors(self.conn, claim)
        if ctx.gen < 10:
            return who in authors
        return any(conflicts.same_principal(self.conn, who, a) for a in authors)

    def _independent_examiner(self, ctx: _Ctx, chk: sqlite3.Row, what: str) -> str:
        if ctx.author is None:
            raise OpError("no_actor", f"{what} needs an author")
        me = ctx.author["handle"]
        if self._same(ctx, me, chk["author"]):
            raise OpError("self_review", f"{chk['handle']} was recorded by {me}"
                          + (f" (same principal as {chk['author']})" if me != chk["author"]
                             else "") + f"; {what} must come from another identity")
        if self._is_claim_author(ctx, me, chk["claim"]):
            raise OpError("self_review", f"{me} asserted {chk['claim']} and cannot examine "
                          "checks of it")
        return me

    # ── checkability and method fitness (ADR-0010) ──────────────────────────────────────────

    def _op_classify_check(self, ctx: _Ctx) -> None:
        """ADR-0010 E1: which check routes suit a claim, with reason, reach and domain. Planning
        metadata: no epistemic effect, never a review. Anyone may classify (open initiative); the
        latest classification per author counts."""
        p = ctx.payload
        if ctx.author is None:
            raise OpError("no_actor", "a classification needs an author")
        claim = self._node(_require(p, "target"), "claim")
        if claim["state"] in ("superseded", "deprecated"):
            raise OpError("inactive_endpoint", f"{claim['handle']} is {claim['state']}")
        data: dict[str, Any] = {}
        for key in ("unclear", "assumptions_incomplete", "scope_unclear"):
            if p.get(key) is not None:
                data[key] = _justification(p.get(key), key)
        routes = p.get("routes") or []
        if not isinstance(routes, list):
            raise OpError("bad_field", "routes must be a list")
        if not routes and "unclear" not in data:
            raise OpError("missing_field", "a classification names routes, or says why the "
                          "checkability is unclear (unclear)")
        out_routes, seen = [], set()
        for rt in routes:
            if not isinstance(rt, dict):
                raise OpError("bad_field", "each route is {route, reach, reason, domain}")
            name = rt.get("route")
            if name not in vocab.ROUTES:
                raise OpError("bad_field", f"route must be one of {vocab.ROUTES}")
            if name in seen:
                raise OpError("bad_field", f"route {name} named twice")
            seen.add(name)
            reach = rt.get("reach")
            if reach not in vocab.ROUTE_REACH[name]:
                raise OpError("bad_field", f"reach {reach!r} exceeds what {name} reaches "
                              f"({', '.join(vocab.ROUTE_REACH[name])})")
            out_routes.append({
                "route": name, "reach": reach,
                "reason": _justification(rt.get("reason"), f"reason for {name}"),
                "domain": _justification(rt.get("domain"), f"domain of {name} (the range the "
                                         "route covers)"),
            })
        feats = p.get("features") or {}
        if not isinstance(feats, dict) or any(
                k not in ("formal", "finite_domain", "computational", "dataset")
                or not isinstance(v, bool) for k, v in feats.items()):
            raise OpError("bad_field", "features: {formal, finite_domain, computational, "
                          "dataset} with true | false")
        if feats:
            data["features"] = dict(sorted(feats.items()))
        if p.get("formalization") is not None:
            text = _justification(p.get("formalization"), "formalization")
            data["formalization"] = text
            data["formalization_sha"] = sha256_hex(text)
        h = self._next(vocab.CLASSIFICATION_PREFIX)
        self.conn.execute(
            "INSERT INTO classifications (handle, claim, author, family, routes_json, data_json, "
            "seq) VALUES (?,?,?,?,?,?,?)",
            (h, claim["handle"], ctx.author["handle"], _family(ctx.author),
             canonical_json(out_routes), canonical_json(data), ctx.seq))
        self._prov(ctx, h, "classify")
        ctx.handles.append(h)
        if ctx.author["handle"] in conflicts.claim_authors(self.conn, claim["handle"]):
            ctx.notes.append("classified by an author of the claim: recorded, but the "
                             "classification task stays open until another identity classifies")

    def _op_examine_method(self, ctx: _Ctx) -> None:
        """ADR-0010 E2: the fitness of a method is its own object of examination, by an identity
        other than the method's author. ``unfit`` is a reasoned objection against the method and
        suspends every check that uses it (ADR-0009 rule 5)."""
        p = ctx.payload
        if ctx.author is None:
            raise OpError("no_actor", "a method examination needs an author")
        method = self._node(_require(p, "method"), "method")
        if json.loads(method["data_json"] or "{}").get("check_kind") is None:
            raise OpError("bad_field", f"{method['handle']} is no check method")
        me = ctx.author["handle"]
        if self._same(ctx, me, conflicts.node_author(self.conn, method["handle"])):
            raise OpError("self_review", f"{method['handle']} was created by {me}; a method "
                          "cannot confirm its own fitness")
        verdict = _require(p, "verdict")
        if verdict not in vocab.METHOD_VERDICTS:
            raise OpError("bad_field", f"verdict must be one of {vocab.METHOD_VERDICTS}")
        reason = _justification(p.get("reason"), "reason")
        scope = _justification(p.get("scope"), "scope (for which claims and conditions)")
        self._assurance(ctx, method["handle"], "method_examination", method["handle"], verdict,
                        {"reason": reason, "scope": scope})
        if verdict == "unfit":
            self._objection(ctx, method["handle"], kind="formal_error", severity="major",
                            text=f"method {method['handle']} examined unfit: {reason}")

    def _op_check_formalization(self, ctx: _Ctx) -> None:
        """ADR-0009 E3: does the formal statement of a check render the claim faithfully (scope,
        assumptions, definitions)? Analogous to check_extraction; a jury may do this, but it
        produces no proof. ``unfaithful`` raises an objection against the check."""
        p = ctx.payload
        chk = self._check_row(_require(p, "check"))
        if not chk["formalization_sha"]:
            raise OpError("bad_field", f"{chk['handle']} has no formalization")
        verdict = _require(p, "verdict")
        if verdict not in ("faithful", "unfaithful"):
            raise OpError("bad_field", "verdict must be faithful | unfaithful")
        self._independent_examiner(ctx, chk, "a formalization check")
        reason = _justification(p.get("reason"), "reason")
        self._assurance(ctx, chk["claim"], "formalization_check", chk["handle"], verdict,
                        {"reason": reason, "formalization_sha": chk["formalization_sha"]})
        if verdict == "unfaithful":
            self._objection(ctx, chk["claim"], kind="extraction", severity="major",
                            text=f"formalization of {chk['handle']} judged unfaithful: {reason}",
                            against=chk["handle"])

    def _op_check_witness(self, ctx: _Ctx) -> None:
        """ADR-0009 rule 2: a counterexample is examined independently in both respects — does
        the witness meet the claim's preconditions (scope, assumptions, definitions), and does
        it actually refute the claim as stated? Reproducing the script does not show this.
        ``disputes`` raises an objection against the check."""
        p = ctx.payload
        chk = self._check_row(_require(p, "check"))
        if chk["result"] != "witness_against":
            raise OpError("bad_field", f"{chk['handle']} reports no counterexample")
        self._independent_examiner(ctx, chk, "a witness check")
        pre = _justification(p.get("preconditions"), "preconditions (why the witness does or "
                             "does not satisfy them)")
        ref = _justification(p.get("refutation"), "refutation (why the witness does or does "
                             "not refute the claim as stated)")
        met, refutes = p.get("preconditions_met"), p.get("refutes")
        if not isinstance(met, bool) or not isinstance(refutes, bool):
            raise OpError("bad_field", "preconditions_met and refutes must be true | false")
        verdict = "confirms" if met and refutes else "disputes"
        self._assurance(ctx, chk["claim"], "witness_check", chk["handle"], verdict,
                        {"preconditions": pre, "preconditions_met": met, "refutation": ref,
                         "refutes": refutes})
        if verdict == "disputes":
            kind = "scope" if not met else "formal_error"
            self._objection(ctx, chk["claim"], kind=kind, severity="major",
                            text=f"witness of {chk['handle']} disputed: "
                                 + (pre if not met else ref), against=chk["handle"])

    # ── tasks (ADR-0004 §3) ──────────────────────────────────────────────────────────────────

    def _agent(self, ctx: _Ctx) -> sqlite3.Row:
        if ctx.author is None:
            raise OpError("no_actor", "a task operation needs an author identity")
        return ctx.author

    def _task(self, ctx: _Ctx, ref: Any) -> sqlite3.Row:
        """A task by handle or key; a derived task is materialised on first use."""
        if not isinstance(ref, str) or not ref:
            raise OpError("missing_field", "field 'task' is required (W-n or a task_key)")
        row = tasks.find(self.conn, ref)
        if row is not None and ctx.gen >= 4 and tasks.embargoed(
                self.conn, row, ctx.author["handle"] if ctx.author is not None else None):
            # F-8: same answer as for an unknown task, so the refusal does not leak existence
            raise OpError("unknown_handle", f"{ref!r} is neither a task nor a derived task key")
        if row is not None:
            return row
        # F-20: the key is rebuilt in the pack form of the record's generation
        d = next((x for g in tasks.key_generations(ctx.gen)
                  for x in tasks.derived_tasks(self.conn, g) if x["task_key"] == ref), None)
        if d is None:
            raise OpError("unknown_handle", f"{ref!r} is neither a task nor a derived task key")
        h = self._insert_task(ctx, d, created_by=None)
        ctx.notes.append(f"derived task materialised as {h}")
        return tasks.find(self.conn, h)

    def _insert_task(self, ctx: _Ctx, d: dict[str, Any], *, created_by: str | None) -> str:
        h = self._next(tasks.TASK_PREFIX)
        self.conn.execute(
            "INSERT INTO tasks (handle, task_key, task_type, research_question, target_claim, "
            "target_version, input_hash, input_json, created_by, created_seq, created_ts, "
            "eligible_agents_json, eligible_families_json, excluded_json, priority, deadline, "
            "dependencies_json, visibility, origin) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (h, d["task_key"], d["task_type"], d["research_question"], d["target_claim"],
             d["target_version"], d["input_hash"], canonical_json(d["input"]), created_by,
             ctx.seq, ctx.rec["ts"], canonical_json(d["eligible_agents"]),
             canonical_json(d["eligible_model_families"]),
             canonical_json(d["excluded_reviewers"]), d["priority"], d["deadline"],
             canonical_json(d["dependencies"]), d["visibility"], d["origin"]),
        )
        ctx.handles.append(h)
        return h

    def _task_event(self, ctx: _Ctx, task: str, kind: str, agent: str, **cols: Any) -> None:
        self.conn.execute(
            "INSERT INTO task_events (task, kind, agent, seq, ts, lease_until, result_ref, "
            "result_hash, request_id, reason) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (task, kind, agent, ctx.seq, ctx.rec["ts"], cols.get("lease_until"),
             cols.get("result_ref"), cols.get("result_hash"), cols.get("request_id"),
             cols.get("reason")),
        )

    def _op_task_create(self, ctx: _Ctx) -> None:
        """Any identity may propose a task (open research initiative, ADR-0003 §3)."""
        p = ctx.payload
        author = self._agent(ctx)["handle"]
        ttype = _require(p, "task_type")
        if ttype not in tasks.TASK_TYPES:
            raise OpError("bad_field", f"task_type must be one of {tasks.TASK_TYPES}")
        question = _justification(p.get("research_question"), "research_question")
        target = version = None
        claim_pack: dict[str, Any] | None = None
        if p.get("target_claim") is not None:
            c = self._node(p["target_claim"], "claim")
            target, version = c["handle"], c["claim_id"]
            claim_pack = tasks.claim_pack(self.conn, target)
        elif ttype in tasks.CHECKING_TYPES:
            raise OpError("missing_field", f"a {ttype} task needs target_claim")
        families = p.get("eligible_model_families") or []
        if not isinstance(families, list) or not all(isinstance(f, str) for f in families):
            raise OpError("bad_field", "eligible_model_families must be a list of strings")
        excluded = p.get("excluded_reviewers") or []
        if not isinstance(excluded, list):
            raise OpError("bad_field", "excluded_reviewers must be a list of identity handles")
        for h in excluded:
            if not self.conn.execute("SELECT 1 FROM identities WHERE handle=?",
                                     (h,)).fetchone():
                raise OpError("unknown_identity", f"{h!r} is not registered")
        if ttype in tasks.CHECKING_TYPES:
            # no self-review: the task's author and the claim's author cannot take it
            excluded = [*excluded, author, *[a for a in [tasks.claim_author(self.conn, target)]
                                             if a]]
        deps = p.get("dependencies") or []
        if not isinstance(deps, list):
            raise OpError("bad_field", "dependencies must be a list of task handles")
        for dep in deps:
            if tasks.find(self.conn, dep) is None:
                raise OpError("unknown_handle", f"dependency {dep!r} is not a task")
        priority = p.get("priority", 1)
        if not isinstance(priority, int) or not 0 <= priority <= 5:
            raise OpError("bad_field", "priority must be an integer 0..5 (a proposal)")
        deadline = p.get("deadline")
        if deadline is not None:
            try:
                tasks.parse_ts(deadline)
            except (TypeError, ValueError):
                raise OpError("bad_field", "deadline must look like 2026-12-31T00:00:00.000000Z"
                              ) from None
        visibility = p.get("visibility", "public")
        if visibility != "public":
            raise OpError("bad_field", "proposed tasks are public; blind and embargoed tasks "
                          "are derived from review rounds")
        pack = {"question": tasks.normalise_question(question), "claim": claim_pack,
                "context": p.get("context")}
        ih = tasks.input_hash(pack)
        key = tasks.task_key(ttype, target, version, ih)
        dup = tasks.find(self.conn, key)
        if dup is not None:
            raise OpError("duplicate", f"the same task exists as {dup['handle']}")
        self._insert_task(ctx, {
            "task_key": key, "task_type": ttype, "research_question": question,
            "target_claim": target, "target_version": version, "input_hash": ih, "input": pack,
            "eligible_agents": [], "eligible_model_families": sorted(set(families)),
            "excluded_reviewers": sorted(set(excluded)), "priority": priority,
            "deadline": deadline, "dependencies": list(deps), "visibility": visibility,
            "origin": "proposed",
        }, created_by=author)

    def _lease_hours(self, p: dict[str, Any]) -> float:
        hours = p.get("lease_hours", tasks.LEASE_HOURS)
        if not isinstance(hours, int | float) or not 0 < hours <= tasks.MAX_LEASE_TOTAL_HOURS:
            raise OpError("bad_field", f"lease_hours must be in (0, {tasks.MAX_LEASE_TOTAL_HOURS}]")
        return float(hours)

    def _op_task_claim(self, ctx: _Ctx) -> None:
        p = ctx.payload
        agent = self._agent(ctx)
        t = self._task(ctx, p.get("task"))
        now = ctx.rec["ts"]
        st = tasks.task_state(self.conn, t, now)
        if st["status"] in ("done", "cancelled", "superseded"):
            raise OpError("bad_state", f"{t['handle']} is {st['status']}")
        if st["assigned_to"] is not None:
            raise OpError("already_claimed", f"{t['handle']} is claimed by {st['assigned_to']} "
                          f"until {st['lease_until']}")
        who = agent["handle"]
        if ctx.gen >= 8 and not tasks.result_ops(t["task_type"], json.loads(t["input_json"]),
                                                 ctx.gen):
            raise OpError("administrative", f"{t['handle']} is an offer to the administrator "
                          f"({t['task_type']}): it is done by a governance operation, not taken "
                          "as a task")
        eligible = json.loads(t["eligible_agents_json"])
        if eligible and who not in eligible:
            raise OpError("not_eligible", f"{t['handle']} is reserved for {', '.join(eligible)}")
        fams = json.loads(t["eligible_families_json"])
        if fams and _family(agent) not in fams:
            raise OpError("not_eligible", f"{t['handle']} needs a model family in {fams}")
        excluded = set(json.loads(t["excluded_json"]))
        if (ctx.gen >= 4 and t["task_type"] in tasks.CHECKING_TYPES and t["target_claim"]):
            # F-6: authorship is checked now, not only when the task was made (co-assertions)
            excluded |= conflicts.claim_authors(self.conn, t["target_claim"])
        if who in excluded or (ctx.gen >= 10 and any(
                conflicts.same_principal(self.conn, who, x) for x in excluded)):
            raise OpError("excluded", f"{who} may not take {t['handle']} (own content or "
                          "conflict of interest; no self-review)")
        for dep in json.loads(t["dependencies_json"]):
            d = tasks.find(self.conn, dep)
            if tasks.task_state(self.conn, d, now)["status"] != "done":
                raise OpError("dependency_open", f"{t['handle']} waits for {dep}")
        if st["status"] == "stalled":
            ctx.notes.append(f"{t['handle']} already had {st['attempts']} attempts")
        until = tasks.add_hours(now, self._lease_hours(p))
        self._task_event(ctx, t["handle"], "claim", who, lease_until=until)
        if t["handle"] not in ctx.handles:
            ctx.handles.append(t["handle"])
        ctx.notes.append(f"{t['handle']} claimed by {who} until {until}")

    def _held(self, ctx: _Ctx, ref: Any) -> tuple[sqlite3.Row, str]:
        t = self._task(ctx, ref)
        who = self._agent(ctx)["handle"]
        agent, _ = tasks.holder(self.conn, t["handle"], ctx.rec["ts"])
        if agent != who:
            raise OpError("not_holder", f"{who} holds no valid lease on {t['handle']}"
                          + (f" ({agent} does)" if agent else " (lease expired or released)"))
        return t, who

    def _op_task_renew(self, ctx: _Ctx) -> None:
        p = ctx.payload
        t, who = self._held(ctx, p.get("task"))
        start = self.conn.execute(
            "SELECT ts FROM task_events WHERE task=? AND kind='claim' ORDER BY seq DESC LIMIT 1",
            (t["handle"],)).fetchone()["ts"]
        until = tasks.add_hours(ctx.rec["ts"], self._lease_hours(p))
        if until > tasks.add_hours(start, tasks.MAX_LEASE_TOTAL_HOURS):
            raise OpError("lease_limit", f"a lease ends at most {tasks.MAX_LEASE_TOTAL_HOURS} h "
                          "after the claim; release and claim again")
        self._task_event(ctx, t["handle"], "renew", who, lease_until=until)
        ctx.handles.append(t["handle"])

    def _op_task_release(self, ctx: _Ctx) -> None:
        p = ctx.payload
        t, who = self._held(ctx, p.get("task"))
        self._task_event(ctx, t["handle"], "release", who,
                         reason=_justification(p.get("reason"), "release reason"))
        ctx.handles.append(t["handle"])

    def _op_task_submit(self, ctx: _Ctx) -> None:
        """Hand in a result: the result operation runs in this same journal record (atomic)."""
        p = ctx.payload
        ref = p.get("task")
        who = self._agent(ctx)["handle"]
        result = p.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("payload"), dict):
            raise OpError("missing_field", "result must be {op, payload}")
        result_hash = "sha256:" + sha256_hex(canonical_json(result))
        request_id = p.get("request_id")
        t = tasks.find(self.conn, ref) if isinstance(ref, str) else None
        if t is not None:
            done = self.conn.execute(
                "SELECT * FROM task_events WHERE task=? AND kind='submit' ORDER BY seq LIMIT 1",
                (t["handle"],)).fetchone()
            if done is not None:
                same = done["agent"] == who and (
                    done["result_hash"] == result_hash
                    or (request_id is not None and done["request_id"] == request_id))
                if same:
                    ctx.handles.append(done["result_ref"] or t["handle"])
                    ctx.notes.append(f"duplicate submission for {t['handle']} ignored; the "
                                     f"result is {done['result_ref']}")
                    return
                raise OpError("already_done", f"{t['handle']} is done ({done['result_ref']}); "
                              "a different result needs a new task or a revision")
        t, who = self._held(ctx, ref)
        if p.get("input_hash") != t["input_hash"]:
            raise OpError("input_mismatch", f"the result must cite input_hash {t['input_hash']}")
        if t["target_claim"]:
            cur = self._node(t["target_claim"])
            if cur["claim_id"] != t["target_version"] or cur["state"] in (
                    "superseded", "deprecated"):
                raise OpError("stale_input", f"{t['target_claim']} is {cur['state']} or changed "
                              "since the task was made; the task is superseded")
        rop = result.get("op")
        pack = json.loads(t["input_json"])
        allowed = (tasks.result_ops(t["task_type"], pack, ctx.gen) if ctx.gen >= 4
                   else sorted(tasks.RESULT_OPS[t["task_type"]]))
        if rop not in allowed or rop not in policy.PROPOSAL_OPS:
            raise OpError("bad_result", f"a {t['task_type']} result must be one of {allowed}")
        rpayload = dict(result["payload"])
        if "round" in pack and rpayload.get("round") != pack["round"]:
            raise OpError("bad_result", f"the result must concern round {pack['round']}")
        stripped = sorted(vocab.CONTROLLED_FIELDS & rpayload.keys())
        for k in stripped:
            del rpayload[k]
        if ctx.gen >= 4 and t["target_claim"]:
            # F-7 / ADR-0005 §2: a result must be about the task's target, not any claim
            wanted = {t["target_claim"]} | {pack[k] for k in ("claim_a", "claim_b") if pack.get(k)}
            about = self._result_targets(rop, rpayload)
            if about is None:
                raise OpError("bad_result", f"a {rop} result has no determinable target; "
                              f"{t['handle']} is about {t['target_claim']}")
            if not about & wanted:
                raise OpError("wrong_target", f"the result is about {', '.join(sorted(about))}"
                              f", but {t['handle']} is about {', '.join(sorted(wanted))}")
        if ctx.gen >= 7:
            # F-11 / F-12: the result must be exactly what the task asks for (method and its
            # version, check, question, link), checked before anything is journaled
            if t["task_type"] == "OPEN_QUESTION" and pack.get("question") and \
                    self._result_targets(rop, rpayload) is None:
                raise OpError("bad_result", f"a {rop} result names no question; "
                              f"{t['handle']} is about {pack['question']}")
            bad = tasks.result_mismatch(self.conn, t["task_type"], pack, t["target_claim"],
                                        rop, rpayload, ctx.gen)
            if bad is not None:
                raise OpError(bad[0], f"{t['handle']}: {bad[1]}")
        sub = _Ctx({**ctx.rec, "op": rop, "payload": rpayload}, human_only=ctx.human_only,
                   chain=ctx.chain)
        getattr(self, f"_op_{rop}")(sub)
        ctx.touched |= sub.touched
        ctx.links |= sub.links
        ctx.notes += sub.notes
        if stripped:
            ctx.notes.append("controlled fields stripped from the result: " + ", ".join(stripped))
        result_ref = sub.handles[0] if sub.handles else None
        self._task_event(ctx, t["handle"], "submit", who, result_ref=result_ref,
                         result_hash=result_hash, request_id=request_id)
        ctx.handles += [t["handle"], *sub.handles]

    def _result_targets(self, rop: str, p: dict[str, Any]) -> set[str] | None:
        """The claims a result operation is about, resolved through the stored records.
        ``None`` for operations that create something new (claim, create)."""

        def one(ref: Any) -> set[str]:
            if not isinstance(ref, str):
                return set()
            table = {"L": ("links", "src, dst"), "B": ("branches", "claim_a, claim_b"),
                     "R": ("rounds", "claim"), "V": ("reviews", "claim"),
                     "O": ("objections", "claim"), vocab.CHECK_PREFIX: ("checks", "claim"),
                     vocab.CLASSIFICATION_PREFIX: ("classifications", "claim")
                     }.get(ref.split("-", 1)[0])
            if table is None:
                return {ref}
            row = self.conn.execute(
                f"SELECT {table[1]} FROM {table[0]} WHERE handle=?", (ref,)).fetchone()
            return {x for x in row if x} if row is not None else set()

        keys = {"support": ("target",), "annotate": ("target",), "raise_objection": ("target",),
                "record_attempt": ("target",), "challenge": ("target", "against"),
                "link": ("src", "dst"), "submit_review": ("round",),
                "commit_review": ("round",),
                "respond_objection": ("objection",),
                # ADR-0009/0010: checks and their examinations
                "classify_check": ("target",), "record_check": ("target",),
                "check_extraction": ("link",), "check_witness": ("check",),
                "check_formalization": ("check",)}.get(rop)
        if keys is None:
            return None
        out: set[str] = set()
        for k in keys:
            out |= one(p.get(k))
        return out

    def _op_task_cancel(self, ctx: _Ctx) -> None:
        p = ctx.payload
        t = self._task(ctx, p.get("task"))
        if t["cancelled_seq"] is not None:
            raise OpError("bad_state", f"{t['handle']} is already cancelled")
        self.conn.execute("UPDATE tasks SET cancelled_seq=?, cancel_reason=? WHERE handle=?",
                          (ctx.seq, _require(p, "reason"), t["handle"]))
        ctx.handles.append(t["handle"])


def _jdata(row: sqlite3.Row) -> dict[str, Any]:
    return json.loads(row["data_json"] or "{}")


def _nonempty(val: Any, what: str) -> str:
    if not isinstance(val, str) or not val.strip():
        raise OpError("missing_field", f"{what} needs text")
    return val.strip()


def _justification(val: Any, what: str) -> str:
    """ADR-0002 §1: a justification must exist and must not be a bare verdict token. This is
    not a quality judgement (no minimum length); quality is assessed through documented work
    products and the other reviewers' cross-examination."""
    if not isinstance(val, str) or not val.strip():
        raise OpError("missing_justification", f"{what} is required and cannot be empty")
    norm = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", val.lower())).strip()
    if not norm or norm in vocab.BARE_ASSENT:
        raise OpError("bare_justification", f"{what} {val.strip()!r} only states a verdict; "
                      "give the reasons")
    return val.strip()


_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _ref(obj: Any, what: str) -> str:
    """A checkable reference {ref, sha256 (64 hex)}; returns the hash."""
    if (not isinstance(obj, dict) or not isinstance(obj.get("ref"), str) or not obj["ref"].strip()
            or not _SHA256_RE.match(str(obj.get("sha256", "")))):
        raise OpError("bad_field", f"{what} must be {{ref, sha256 (64 hex)}}")
    return obj["sha256"]


def _work_product(obj: dict[str, Any], what: str) -> str | None:
    """Hash of a documented work product: ``steps`` (the argument / calculation, step by step)
    or ``artifact`` {uri, sha256} for an external, checkable product. None if absent."""
    steps, artifact = obj.get("steps"), obj.get("artifact")
    if obj.get("work") is not None:  # computation: {work: {steps | artifact}}
        work = obj["work"]
        if not isinstance(work, dict):
            raise OpError("bad_field", f"{what}.work must be {{steps}} or {{artifact}}")
        return _work_product(work, f"{what}.work")
    if steps is None and artifact is None:
        return None
    parts: dict[str, Any] = {}
    if steps is not None:
        if not isinstance(steps, list) or not steps:
            raise OpError("bad_field", f"{what}.steps must be a non-empty list")
        # deliberately the coarse legacy canonicalisation: here a false *match* only merges two
        # derivation lines (fewer independent lines — the conservative direction), ADR-0003 §1
        parts["steps"] = [canonicalize_text(_justification(x, f"{what} step")) for x in steps]
    if artifact is not None:
        if (not isinstance(artifact, dict) or not artifact.get("uri")
                or not _SHA256_RE.match(str(artifact.get("sha256", "")))):
            raise OpError("bad_field", f"{what}.artifact needs uri and a sha256 (64 hex)")
        parts["artifact"] = artifact["sha256"]
    return "sha256:" + sha256_hex(canonical_json(parts))


def _family(ident: sqlite3.Row) -> str:
    if ident["kind"] == "human":
        return "human"
    if ident["kind"] == "llm":
        return ident["model_family"]
    return f"tool:{ident['label'].lower()}"
