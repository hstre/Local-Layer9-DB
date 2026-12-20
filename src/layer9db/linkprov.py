"""Provenance of a relation and its independent counter-check (ADR-0016, generation 13).

Who first proposed a link between two claims, who worked on it, who submitted it and who is meant
to check it: until generation 13 this lived only in Git (``relationship_provenance`` in a
proposal file) and never reached the journal, so a self-developed link could later be "confirmed"
by its own originator under another handle or after being passed on by someone else.

From generation 13 a ``link`` op may carry ``relation_provenance`` and ``amend_link_provenance``
adds a further version; ``review_link`` records a counter-check. This module holds the pure
parts, shared by the engine and ``tools/apply_proposal.py``:

* :func:`normalize` — the one structural validator (no database), fail closed;
* :func:`chain_participants` — who in an identity chain took part in the content;
* :func:`involved` — every principal that may not confirm the link independently, with reasons:
  named originators and contributors of *every* version (a later version can add, never
  remove, involvement), the participants of every submission, and the authors of claim ends;
* :func:`origin_state` — ``documented`` / ``open`` / ``absent``; only ``documented`` lets a
  confirmation count as independent.

Nothing here sets a status or decides truth; a confirmation is a recorded review of a link, not
an acceptance (that stays governance, ``accept``).
"""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from . import access, conflicts

GEN = 13
FIELD = "relation_provenance"          # "provenance" is a controlled field (vocab)
SCHEMA = "l9-link-provenance-1"
VERDICTS = ("confirms", "disputes")
REVIEW_PREFIX = "G"                    # "Gegenprüfung"; D, F, J, Y stay free

_IDENT = re.compile(r"^I-\d+$")
_COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
_KEYS = {"schema", "originator", "contributors", "submitter", "counterreviewer"}


class ProvenanceError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message


def _text(v: Any, what: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ProvenanceError("bad_provenance", f"{what} must be a non-empty text")
    return v.strip()


def _open(v: Any, what: str) -> dict[str, str] | None:
    """An explicitly open entry: ``{"open": "<why>"}``. The reason is required, so that an
    open field is a statement, not an omission."""
    if isinstance(v, dict) and "open" in v:
        if set(v) != {"open"}:
            raise ProvenanceError("bad_provenance", f"{what}: an open entry has only 'open'")
        return {"open": _text(v["open"], f"{what}.open")}
    return None


def _party(v: Any, what: str, extra: tuple[str, ...]) -> dict[str, str]:
    if not isinstance(v, dict):
        raise ProvenanceError("bad_provenance", f"{what} must be an object")
    kinds = [k for k in ("identity", "external") if k in v]
    if len(kinds) != 1:
        raise ProvenanceError("bad_provenance",
                              f"{what} names exactly one of 'identity' (I-n) or 'external'")
    unknown = set(v) - {kinds[0], *extra}
    if unknown:
        raise ProvenanceError("bad_provenance", f"{what}: unknown field(s) {sorted(unknown)}")
    out: dict[str, str] = {}
    if kinds[0] == "identity":
        if not isinstance(v["identity"], str) or not _IDENT.match(v["identity"]):
            raise ProvenanceError("bad_provenance",
                                  f"{what}.identity must be a resolved handle I-n, got "
                                  f"{v['identity']!r} (unresolved reference?)")
        out["identity"] = v["identity"]
    else:
        out["external"] = _text(v["external"], f"{what}.external")
    for k in extra:
        if k in v and v[k] is not None:
            out[k] = _text(v[k], f"{what}.{k}")
    return out


def _key(p: dict[str, str]) -> tuple[str, str]:
    return ("identity", p["identity"]) if "identity" in p else ("external", p["external"].lower())


def normalize(raw: Any) -> dict[str, Any]:
    """The canonical form of a provenance record, or :class:`ProvenanceError`. Pure: identity
    handles are checked for form only; the engine checks that they exist."""
    if not isinstance(raw, dict):
        raise ProvenanceError("bad_provenance", f"{FIELD} must be an object")
    unknown = set(raw) - _KEYS
    if unknown:
        raise ProvenanceError("bad_provenance", f"unknown field(s) {sorted(unknown)}")
    if raw.get("schema") != SCHEMA:
        raise ProvenanceError("bad_provenance", f"schema must be {SCHEMA!r}")
    for k in ("originator", "contributors", "counterreviewer"):
        if k not in raw:
            raise ProvenanceError("bad_provenance",
                                  f"{k} is required; mark it {{'open': '<why>'}} if unknown")
    out: dict[str, Any] = {"schema": SCHEMA}

    o = _open(raw["originator"], "originator")
    if o is None:
        o = _party(raw["originator"], "originator", ("locator", "commit", "note"))
        if "locator" not in o and "commit" not in o:
            raise ProvenanceError("bad_provenance",
                                  "originator needs a locator or a commit (first evidence)")
        if "commit" in o and not _COMMIT.match(o["commit"]):
            raise ProvenanceError("bad_provenance", "originator.commit must be 7–40 hex digits")
    out["originator"] = o

    c = _open(raw["contributors"], "contributors")
    if c is None:
        if not isinstance(raw["contributors"], list):
            raise ProvenanceError("bad_provenance",
                                  "contributors must be a list (possibly empty) or open")
        seen: set[tuple[str, str]] = set()
        c = []
        for i, x in enumerate(raw["contributors"]):
            p = _party(x, f"contributors[{i}]", ("role",))
            if "role" not in p:
                raise ProvenanceError("bad_provenance", f"contributors[{i}] needs a role")
            if _key(p) in seen:
                raise ProvenanceError("conflicting_provenance",
                                      f"contributors[{i}] names {p} twice")
            seen.add(_key(p))
            c.append(p)
    out["contributors"] = c

    r = _open(raw["counterreviewer"], "counterreviewer")
    if r is None:
        r = _party(raw["counterreviewer"], "counterreviewer", ())
        if "identity" not in r:
            raise ProvenanceError("bad_provenance",
                                  "counterreviewer is an identity (I-n) or open")
    out["counterreviewer"] = r

    if raw.get("submitter") is not None:
        s = _party(raw["submitter"], "submitter", ())
        if "identity" not in s:
            raise ProvenanceError("bad_provenance", "submitter is an identity (I-n)")
        out["submitter"] = s

    if "identity" in r and r["identity"] in developers(out):
        raise ProvenanceError("conflicting_provenance",
                              f"{r['identity']} is named as originator or contributor and as "
                              "counterreviewer")
    return out


def developers(norm: dict[str, Any]) -> set[str]:
    """Identity handles named as originator or contributor."""
    out = set()
    o = norm.get("originator") or {}
    if "identity" in o:
        out.add(o["identity"])
    if isinstance(norm.get("contributors"), list):
        out |= {p["identity"] for p in norm["contributors"] if "identity" in p}
    return out


def named_identities(norm: dict[str, Any]) -> set[str]:
    out = developers(norm)
    for k in ("counterreviewer", "submitter"):
        if "identity" in (norm.get(k) or {}):
            out.add(norm[k]["identity"])
    return out


def chain_participants(chain: list[dict[str, Any]] | list[sqlite3.Row]) -> list[str]:
    """Who in an identity chain took part in the content. A human acting first in a longer
    chain only relays (the operator who imports a model's proposal); everyone else counts,
    tools included. A human acting alone is the author."""
    hs = [r["handle"] for r in chain]
    if len(chain) > 1 and chain[0]["kind"] == "human":
        return hs[1:]
    return hs


def _chain_rows(conn: sqlite3.Connection, actor: str | None, via: list[str]) -> list[Any]:
    rows = []
    for h in [actor, *via]:
        r = conn.execute("SELECT handle, kind FROM identities WHERE handle=?", (h,)).fetchone()
        if r is not None:
            rows.append(r)
    return rows


def versions(conn: sqlite3.Connection, link: str) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM link_provenance WHERE link=? ORDER BY version",
                        (link,)).fetchall()


def involved(conn: sqlite3.Connection, link: str, vs: list[sqlite3.Row] | None = None
             ) -> dict[str, list[str]]:
    """Principal → reasons it cannot confirm ``link`` independently (``vs``: the provenance
    versions to consider, default all — embargoed ones included, which only ever excludes
    more)."""
    reasons: dict[str, set[str]] = {}

    def add(who: str | None, why: str) -> None:
        p = conflicts.principal(conn, who)
        if p and p != "-":
            reasons.setdefault(p, set()).add(f"{who}: {why}" if who != p else why)

    for r in conn.execute("SELECT actor, via_json FROM provenance WHERE handle=? AND role='link'",
                          (link,)):
        for h in chain_participants(_chain_rows(conn, r["actor"], json.loads(r["via_json"]))):
            add(h, "submitted the link")
    for v in versions(conn, link) if vs is None else vs:
        norm = json.loads(v["data_json"])
        o = norm.get("originator") or {}
        if "identity" in o:
            add(o["identity"], f"originator (version {v['version']})")
        if isinstance(norm.get("contributors"), list):
            for p in norm["contributors"]:
                if "identity" in p:
                    add(p["identity"], f"contributor (version {v['version']})")
        if v["kind"] == "submission":
            for h in json.loads(v["participants_json"]):
                add(h, "submitted the link")
    row = conn.execute("SELECT src, dst FROM links WHERE handle=?", (link,)).fetchone()
    if row is not None:
        for end in (row["src"], row["dst"]):
            t = conn.execute("SELECT type FROM nodes WHERE handle=?", (end,)).fetchone()
            if t is not None and t["type"] == "claim":
                for a in conflicts.claim_authors(conn, end):
                    add(a, f"author of {end}")
    return {k: sorted(v) for k, v in sorted(reasons.items())}


def origin_state(conn: sqlite3.Connection, link: str, vs: list[sqlite3.Row] | None = None
                 ) -> str:
    """``documented`` if the latest version names originator and contributors; ``open`` if one of
    them is marked open; ``absent`` without any version. Only ``documented`` allows a
    confirmation to count as independent (unclear origin keeps independence open)."""
    vs = versions(conn, link) if vs is None else vs
    if not vs:
        return "absent"
    norm = json.loads(vs[-1]["data_json"])
    if "open" in norm["originator"] or isinstance(norm["contributors"], dict):
        return "open"
    return "documented"


def counterreviewer(conn: sqlite3.Connection, link: str,
                    vs: list[sqlite3.Row] | None = None) -> str | None:
    vs = versions(conn, link) if vs is None else vs
    if not vs:
        return None
    return (json.loads(vs[-1]["data_json"])["counterreviewer"]).get("identity")


def independence(conn: sqlite3.Connection, link: str, participants: list[str]) -> str:
    """``involved`` / ``open`` / ``independent`` for a reviewer chain, as the journal stands."""
    inv = involved(conn, link)
    if any(conflicts.principal(conn, h) in inv for h in participants):
        return "involved"
    return "independent" if origin_state(conn, link) == "documented" else "open"


# ── read path (ADR-0002 §2 / ADR-0003 §2) ────────────────────────────────────────────────────

def _visible(conn: sqlite3.Connection, link: sqlite3.Row, seq: int, author: str | None,
             reader: str | None, basis: dict[str, int]) -> bool:
    if not access.link_visible(conn, link, basis=basis) or access.touches_frozen(
            basis, (link["src"], link["dst"]), seq):
        return reader is not None and conflicts.same_principal(conn, reader, author)
    return True


def view(conn: sqlite3.Connection, link: str, *, reader: str | None = None
         ) -> dict[str, Any] | None:
    """Provenance versions and counter-checks of a link, as ``reader`` may see them. Entries
    recorded while an end is in a blind round's frozen basis stay invisible except to their
    author. ``independence_now`` is re-derived from the current journal, next to the value at
    recording time, so a later disclosed involvement is never hidden."""
    row = conn.execute("SELECT * FROM links WHERE handle=?", (link,)).fetchone()
    if row is None:
        return None
    basis = access.frozen_basis(conn)
    vs = [v for v in versions(conn, link)
          if _visible(conn, row, v["seq"], v["recorded_by"], reader, basis)]
    out_vs = [{"version": v["version"], "seq": v["seq"], "kind": v["kind"],
               "recorded_by": v["recorded_by"], "operator": v["operator"],
               "reason": v["reason"], **json.loads(v["data_json"])} for v in vs]
    reviews = []
    for r in conn.execute("SELECT * FROM link_reviews WHERE link=? ORDER BY seq", (link,)):
        if not _visible(conn, row, r["seq"], r["reviewer"], reader, basis):
            continue
        reviews.append({
            "handle": r["handle"], "verdict": r["verdict"], "reason": r["reason"],
            "reviewer": r["reviewer"], "seq": r["seq"], "assigned": bool(r["assigned"]),
            "independence_at_record": r["independence"],
            "independence_now": independence(conn, link, json.loads(r["participants_json"])),
        })
    if not access.link_visible(conn, row, basis=basis) and not out_vs and not reviews:
        return None
    return {
        "link": link, "src": row["src"], "rel": row["rel"], "dst": row["dst"],
        "state": row["state"], "origin": origin_state(conn, link, vs),
        "counterreviewer": counterreviewer(conn, link, vs),
        "involved": involved(conn, link, vs), "versions": out_vs, "reviews": reviews,
    }
