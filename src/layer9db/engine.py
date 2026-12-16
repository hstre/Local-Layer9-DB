"""The write path: every change is an operation → validated → journalled → materialised.

``Layer9.submit(op, payload, actor=..., via=...)`` is the only way to change state.
The same ``_apply`` code runs for live writes and for rebuilding the SQLite cache from the
journal, so the materialised state is a deterministic function of the journal.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path
from typing import Any

from . import mivp, policy, vocab
from .canonical import (
    GENESIS_HASH,
    SPL_VERSION,
    canonical_form,
    canonical_json,
    canonicalize_text,
    claim_id,
)
from .journal import Journal, JournalError, seal_record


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
    model_families: list[str]
    handles: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def seq(self) -> int:
        return self.rec["seq"]

    @property
    def payload(self) -> dict[str, Any]:
        return self.rec["payload"]

    @property
    def new_state(self) -> str:
        """Human-only chains write active objects; anything LLM/tool-mediated is a proposal."""
        return "active" if self.human_only else "proposed"


def _schema_sql() -> str:
    return resources.files("layer9db").joinpath("schema.sql").read_text(encoding="utf-8")


def _require(p: dict[str, Any], key: str, kind: type = str) -> Any:
    val = p.get(key)
    if val is None or (isinstance(val, str) and not val.strip()):
        raise OpError("missing_field", f"field {key!r} is required")
    if not isinstance(val, kind):
        raise OpError("bad_field", f"field {key!r} must be {kind.__name__}")
    return val


class Layer9:
    """A local Layer-9 node rooted at a directory holding ``journal/ops.jsonl``."""

    def __init__(self, root: str | Path, *, clock: Callable[[], str] | None = None):
        self.root = Path(root)
        self.journal = Journal(self.root / "journal" / "ops.jsonl")
        self.db_path = self.root / ".cache" / "layer9.sqlite"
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
                row = conn.execute("SELECT value FROM meta WHERE key='head'").fetchone()
                if row is not None and row["value"] == j_head:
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
    ) -> Result:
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

        rec = {
            "seq": seq + 1,
            "ts": ts,
            "op": op,
            "actor": actor,
            "via": list(via),
            "session": session,
            "payload": payload,
            "stripped": stripped,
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
            return _Ctx(rec, human_only=True, model_families=[])
        kinds: list[str] = []
        families: list[str] = []
        for h in [actor, *via]:
            row = self.conn.execute(
                "SELECT kind, model_family FROM identities WHERE handle=?", (h,)
            ).fetchone()
            if row is None:
                raise OpError("unknown_identity", f"identity {h!r} is not registered")
            kinds.append(row["kind"])
            if row["kind"] == "llm" and row["model_family"]:
                families.append(row["model_family"])
        if kinds[0] == "llm":
            raise OpError("bad_chain", "an LLM cannot be the acting identity; put it in `via`")
        human_only = all(k == "human" for k in kinds)
        if op in policy.GOVERNANCE_OPS and not human_only:
            raise OpError(
                "forbidden",
                f"{op!r} is a governance operation; it needs a human-only identity chain "
                "(LLMs and tools may only propose)",
            )
        return _Ctx(rec, human_only=human_only, model_families=families)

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
        }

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
        form = canonical_form(
            f["statement"], subject=f["subject"], predicate=f["predicate"], obj=f["object"],
            scope=f["scope"],
        )
        cid = claim_id(form)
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
            # Independent co-assertion of an existing claim (paper §7.2): no new node.
            self._prov(ctx, existing["handle"], "co-assert")
            self._support_event(ctx, existing["handle"], evidential=False, link=None)
            ctx.notes.append(f"co-assertion: identical proposition already exists as "
                             f"{existing['handle']}")
            return existing["handle"], False

        depth = 0
        if branch_parent is not None:
            depth = self._node(branch_parent)["branch_depth"] + 1
        assumptions = self._resolve_assumptions(ctx, f["assumptions"])
        handle = self._insert_node(
            ctx,
            "claim",
            f["statement"],
            policy_state="pending",
            claim_id=cid,
            canonical_form=form,
            spl_version=SPL_VERSION,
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
            "INSERT INTO canon_lineage VALUES (?,?,?,?)", (handle, SPL_VERSION, cid, ctx.seq)
        )
        self._prov(ctx, handle, role)
        ctx.handles.insert(pos, handle)
        for a in assumptions:
            self._new_link(ctx, handle, "DEPENDS_ON", a)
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

    def _create_assumption(self, ctx: _Ctx, p: dict[str, Any]) -> str:
        statement = _require(p, "statement").strip()
        key = "assumption:" + canonicalize_text(statement)
        row = self.conn.execute("SELECT handle FROM nodes WHERE dedupe_key=?", (key,)).fetchone()
        if row is not None:
            ctx.notes.append(f"assumption already exists as {row['handle']}")
            return row["handle"]
        data = {k: v for k, v in p.items() if k not in ("type", "statement", "genesis")}
        h = self._insert_node(ctx, "assumption", statement, dedupe_key=key,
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
            p = {**p, "source": src["handle"]}
        else:
            text = _require(p, self._TEXT_FIELD[ntype])
        if ntype == "source":
            kind = _require(p, "kind")
            if kind not in vocab.SOURCE_KINDS:
                raise OpError("bad_field", f"source kind must be one of {vocab.SOURCE_KINDS}")
            if p.get("doi"):
                dedupe = "doi:" + str(p["doi"]).strip().lower()
        elif ntype in ("concept", "entity"):
            dedupe = f"{ntype}:" + canonicalize_text(text)
        if dedupe is not None:
            row = self.conn.execute(
                "SELECT handle FROM nodes WHERE dedupe_key=?", (dedupe,)
            ).fetchone()
            if row is not None:
                ctx.notes.append(f"{ntype} already exists as {row['handle']}")
                ctx.handles.append(row["handle"])
                return
        data = {k: v for k, v in p.items() if k not in ("type", self._TEXT_FIELD.get(ntype))}
        h = self._insert_node(ctx, ntype, str(text).strip(), dedupe_key=dedupe,
                              data_json=canonical_json(data))
        self._prov(ctx, h, "create")
        ctx.handles.append(h)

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
        self, ctx: _Ctx, src: str, rel: str, dst: str, data: dict[str, Any] | None = None
    ) -> str:
        if rel not in vocab.RELATIONS:
            raise OpError("bad_field", f"unknown relation {rel!r}")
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
        ctx.handles.append(h)
        if state == "active":
            self._on_link_active(ctx, h)
        return h

    def _on_link_active(self, ctx: _Ctx, link: str) -> None:
        row = self._link_row(link)
        rel, src, dst = row["rel"], row["src"], row["dst"]
        if rel == "CONTRADICTS":
            self._contest(ctx, src, link)
            self._contest(ctx, dst, link)
            reason = json.loads(row["data_json"]).get("reason") or "CONTRADICTS"
            ctx.handles.append(
                self._open_branch(ctx, src, dst, link, reason, "HUMAN_REVIEW_ONLY")
            )
        elif rel == "CONTRADICTED_BY":
            self._contest(ctx, src, link)
        elif rel == "REPLACES":
            self._set(ctx, dst, "state", "superseded", f"replaced by {src} ({link})")

    def _contest(self, ctx: _Ctx, claim: str, link: str) -> None:
        if self._node(claim)["policy_state"] != "flagged":
            self._set(ctx, claim, "policy_state", "contested", f"conflict {link}")

    def _active_conflicts(self, claim: str) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM links WHERE state='active' AND rel IN "
            "('CONTRADICTS','CONTRADICTED_BY') AND (src=? OR (dst=? AND rel='CONTRADICTS'))",
            (claim, claim),
        ).fetchone()[0]

    def _uncontest(self, ctx: _Ctx, claim: str, reason: str) -> None:
        node = self._node(claim)
        if node["policy_state"] == "contested" and self._active_conflicts(claim) == 0:
            # Back to pending, never straight back to validated/sealed: re-earn it.
            self._set(ctx, claim, "policy_state", "pending", reason)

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
        self._new_link(ctx, _require(p, "src"), _require(p, "rel"), _require(p, "dst"), data)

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
            x = self._annotation(ctx, target["handle"], "challenge", reason, open_=True)
            ctx.notes.append(f"open challenge {x} recorded on {target['handle']}; it blocks "
                             "validation until a human answers it (annotate with answers)")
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
        else:
            self._node(target)
        text = _require(p, "text")
        answers = p.get("answers")
        if answers is not None:
            ch = self.conn.execute(
                "SELECT * FROM annotations WHERE handle=? AND kind='challenge'", (answers,)
            ).fetchone()
            if ch is None:
                raise OpError("unknown_handle", f"{answers!r} is not a challenge")
            if ch["target"] != target:
                raise OpError("bad_field", f"{answers} is a challenge on {ch['target']}")
            if ch["open"] and ctx.human_only:
                self.conn.execute("UPDATE annotations SET open=0 WHERE handle=?", (answers,))
                ctx.notes.append(f"challenge {answers} closed")
            elif ch["open"]:
                ctx.notes.append(f"answer to {answers} recorded; only a human can close it")
        self._annotation(ctx, target, "note", text, open_=False, answers=answers)

    def _annotation(self, ctx: _Ctx, target: str, kind: str, text: str, *, open_: bool,
                    answers: str | None = None) -> str:
        x = self._next("X")
        self.conn.execute(
            "INSERT INTO annotations (handle, target, kind, text, open, answers, seq, actor) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (x, target, kind, text, int(open_), answers, ctx.seq, ctx.rec.get("actor") or "-"),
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
            " cih, pubkey, created_seq) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (h, kind, label, family, verification, hashes["mh"], hashes["ph"], hashes["rh"], cih,
             p.get("pubkey"), ctx.seq),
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
            if self._link_row(target)["state"] != "proposed":
                raise OpError("bad_state", f"{target} is not proposed; use unlink")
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
        if row["state"] == "retired":
            raise OpError("bad_state", f"{link} is already retired")
        self._set(ctx, link, "state", "retired", reason)
        self._prov(ctx, link, "unlink")
        if row["rel"] in vocab.CONFLICT_RELATIONS:
            for end in (row["src"], row["dst"]):
                if self._node(end)["type"] == "claim":
                    self._uncontest(ctx, end, f"conflict {link} removed: {reason}")

    def _op_validate(self, ctx: _Ctx) -> None:
        node = self._node(_require(ctx.payload, "target"), "claim")
        h = node["handle"]
        if node["state"] != "active":
            raise OpError("bad_state", f"{h} is {node['state']}; only active claims validate")
        if node["policy_state"] != "pending":
            raise OpError("bad_state", f"{h} is {node['policy_state']}, expected pending")
        if not any(
            self._node(a)["state"] == "active" for a in self._active_assumptions(h)
        ):
            raise OpError("no_assumptions", f"{h} has no active assumption (Alexandria X.4)")
        n_open = self.conn.execute(
            "SELECT COUNT(*) FROM annotations WHERE target=? AND kind='challenge' AND open=1",
            (h,),
        ).fetchone()[0]
        if n_open:
            raise OpError("open_challenge", f"{h} has {n_open} unanswered challenge(s)")
        self._set(ctx, h, "policy_state", "validated", ctx.payload.get("note"))
        self._prov(ctx, h, "validate")

    def _active_assumptions(self, claim: str) -> list[str]:
        return [
            r["dst"]
            for r in self.conn.execute(
                "SELECT dst FROM links WHERE src=? AND rel='DEPENDS_ON' AND state='active'",
                (claim,),
            )
        ]

    def _op_seal(self, ctx: _Ctx) -> None:
        node = self._node(_require(ctx.payload, "target"), "claim")
        h = node["handle"]
        if node["policy_state"] != "validated":
            raise OpError("bad_state", f"{h} is {node['policy_state']}; only validated claims seal")
        if not self._traceable(h):
            raise OpError(
                "not_traceable",
                f"{h} has no active link to literature (non-chat source/evidence) and is not "
                "DERIVED_FROM a sealed claim (Alexandria seal criterion D.2)",
            )
        open_b = self.conn.execute(
            "SELECT handle FROM branches WHERE status='OPEN' AND (claim_a=? OR claim_b=?)",
            (h, h),
        ).fetchall()
        if open_b:
            raise OpError("open_branch", f"{h} is part of open branch(es) "
                          + ", ".join(r["handle"] for r in open_b))
        if node["impact"] == "high":
            fams = self.model_families_for(h)
            if len(fams) < policy.SEAL_MIN_MODEL_FAMILIES:
                raise OpError(
                    "diversity",
                    f"{h} is high-impact; sealing needs contributions from >= "
                    f"{policy.SEAL_MIN_MODEL_FAMILIES} model families, found "
                    f"{sorted(fams) or 'none'} (paper §10.18)",
                )
        self._set(ctx, h, "policy_state", "sealed", ctx.payload.get("note"))
        self._prov(ctx, h, "seal")

    def model_families_for(self, claim: str) -> set[str]:
        """Model families of LLMs that appear in the claim's provenance or support."""
        vias: list[str] = []
        for r in self.conn.execute("SELECT via_json FROM provenance WHERE handle=?", (claim,)):
            vias += json.loads(r["via_json"])
        for r in self.conn.execute("SELECT via_json FROM support_events WHERE claim=?", (claim,)):
            vias += json.loads(r["via_json"])
        fams: set[str] = set()
        for v in set(vias):
            row = self.conn.execute(
                "SELECT kind, model_family FROM identities WHERE handle=?", (v,)
            ).fetchone()
            if row and row["kind"] == "llm" and row["model_family"]:
                fams.add(row["model_family"])
        return fams

    def _traceable(self, claim: str) -> bool:
        for r in self.conn.execute(
            "SELECT l.rel, n.type, n.data_json FROM links l JOIN nodes n ON n.handle=l.dst "
            "WHERE l.src=? AND l.state='active'", (claim,)
        ):
            if r["rel"] in vocab.EVIDENTIAL_RELATIONS and self._is_literature(r["type"],
                                                                             r["data_json"]):
                return True
        return self.conn.execute(
            "SELECT COUNT(*) FROM links l JOIN nodes n ON n.handle=l.dst WHERE l.src=? "
            "AND l.rel='DERIVED_FROM' AND l.state='active' AND n.policy_state='sealed'",
            (claim,),
        ).fetchone()[0] > 0

    def _is_literature(self, ntype: str, data_json: str) -> bool:
        data = json.loads(data_json)
        if ntype == "evidence":
            src = self._node(data["source"])
            data = json.loads(src["data_json"])
        return data.get("kind") not in vocab.NON_LITERATURE_KINDS

    def _op_flag(self, ctx: _Ctx) -> None:
        node = self._node(_require(ctx.payload, "target"), "claim")
        reason = _require(ctx.payload, "reason")
        self._set(ctx, node["handle"], "policy_state", "flagged", reason)
        self._prov(ctx, node["handle"], "flag")

    def _op_unflag(self, ctx: _Ctx) -> None:
        node = self._node(_require(ctx.payload, "target"), "claim")
        reason = _require(ctx.payload, "reason")
        if node["policy_state"] != "flagged":
            raise OpError("bad_state", f"{node['handle']} is not flagged")
        new = "contested" if self._active_conflicts(node["handle"]) else "pending"
        self._set(ctx, node["handle"], "policy_state", new, reason)
        self._prov(ctx, node["handle"], "unflag")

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
            for end in (kept, other):
                self._uncontest(ctx, end, f"branch {b['handle']} merged")
        self.conn.execute(
            "UPDATE branches SET status=?, resolution=?, resolved_seq=? WHERE handle=?",
            (outcome, reason, ctx.seq, b["handle"]),
        )
        self.conn.execute(
            "INSERT INTO status_history (handle, field, old, new, seq, reason) "
            "VALUES (?, 'status', 'OPEN', ?, ?, ?)", (b["handle"], outcome, ctx.seq, reason)
        )
