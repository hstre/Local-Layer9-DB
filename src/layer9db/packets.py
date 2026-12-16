"""Review packets and read guards (ADR-0001 §3, §10).

* :func:`build_packet` — the frozen, deterministic input of a review round. Its hash is what every
  initial review must cite.
* :func:`read_review` — the only read path for review bodies that the views use. During the blind
  phase only the author of a review may read it (``BlindViolation`` otherwise).
* :func:`anti_delphi_packet` — the disclosure after the blind phase: all initial reviews and all
  objections, with the duty to respond.
* Markdown views for iPad use: blind packet, anti-Delphi packet, objections, dependencies,
  validation report.

Honest limit (ADR-0001 W7): the journal is a public file. The guard stops the *tools* from mixing
reviews; it cannot stop a person from opening ``ops.jsonl``. Independence stays ``declared`` unless
a harness enforces isolation.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import access, vocab
from .access import BlindViolation
from .canonical import canonical_json, sha256_hex

__all__ = ["BlindViolation"]


# ── the blind packet ────────────────────────────────────────────────────────────────────────

def _data(row: sqlite3.Row) -> dict[str, Any]:
    return json.loads(row["data_json"] or "{}")


def build_packet(
    conn: sqlite3.Connection,
    claim: str,
    *,
    ruleset: str,
    ruleset_hash: str,
    task: str | None = None,
    inputs: Any = None,
    frozen_at: tuple[int, str] | None = None,
) -> dict[str, Any]:
    """Everything a reviewer may see in the blind phase, and nothing about other reviews.

    With ``frozen_at`` = (seq, journal head before it) the packet is version 2 (ADR-0003 §2): it
    also records the complete information state the round freezes — claim version, the status
    and flags at opening, the known objections with their state — and the journal position. All
    planned reviewers get exactly this packet; nothing recorded later changes it."""
    c = conn.execute("SELECT * FROM nodes WHERE handle=?", (claim,)).fetchone()
    links = conn.execute(
        "SELECT l.handle AS link, l.rel, l.state AS link_state, l.src, l.dst, l.created_seq, "
        "n.* FROM links l JOIN nodes n ON n.handle=l.dst WHERE l.src=? AND l.state!='retired' "
        "ORDER BY l.handle", (claim,)
    ).fetchall()
    if frozen_at is not None:
        links = access.visible_links(conn, links)
    assumptions, definitions, sources, evidence, premises = [], [], {}, [], []

    def add_source(s: sqlite3.Row) -> None:
        d = _data(s)
        sources[s["handle"]] = {
            "handle": s["handle"],
            "title": s["text"],
            "kind": d.get("kind"),
            "authors": d.get("authors"),
            "year": d.get("year"),
            "venue": d.get("venue"),
            "publication_status": d.get("publication_status", "unknown"),
            "version": d.get("version"),
            "doi": d.get("doi"),
            "arxiv": d.get("arxiv"),
        }

    for lk in links:
        if lk["rel"] == "DEPENDS_ON":
            assumptions.append({"handle": lk["handle"], "text": lk["text"],
                                "state": lk["state"]})
        elif lk["rel"] == "ABOUT":
            definitions.append({"handle": lk["handle"], "label": lk["text"],
                                "definition": _data(lk).get("definition")})
        elif lk["rel"] == "DERIVED_FROM":
            premises.append({"handle": lk["handle"], "statement": lk["text"]})
        elif lk["type"] == "evidence":
            d = _data(lk)
            s = conn.execute("SELECT * FROM nodes WHERE handle=?", (d["source"],)).fetchone()
            add_source(s)
            evidence.append({
                "handle": lk["handle"], "rel": lk["rel"], "source": s["handle"],
                "quote": d.get("quote"), "locator": d.get("locator"), "page": d.get("page"),
                "evidence_kind": d.get("evidence_kind", "textual"),
            })
        elif lk["type"] == "source":
            add_source(lk)
    packet = {
        "packet_version": 1,
        "claim": {
            "handle": c["handle"],
            "claim_id": c["claim_id"],
            "statement": c["text"],
            "category": c["category"],
            "modality": c["modality"],
            "predicate": c["predicate"],
            "subject": c["subject"],
            "object": c["object"],
            "scope": json.loads(c["scope_json"]) if c["scope_json"] else None,
            "uncertainty": json.loads(c["uncertainty_json"]) if c["uncertainty_json"] else None,
        },
        "assumptions": assumptions,
        "definitions": definitions,
        "premises": premises,
        "sources": [sources[k] for k in sorted(sources)],
        "evidence": evidence,
        "inputs": inputs,
        "task": task or "Prüfe die Aussage unabhängig. Urteil: support | refute | undecided | "
                        "insufficient_evidence. Begründung, Methode, Herleitung, Schwachstellen, "
                        "Gegenbeispiele, Unsicherheiten, Basis angeben.",
        "ruleset": {"version": ruleset, "hash": ruleset_hash},
    }
    if frozen_at is None:
        return packet
    from .rules import objection_state

    seq, head = frozen_at
    packet["packet_version"] = 2
    packet["information_state"] = {
        "frozen_at_seq": seq,
        "journal_head": head,
        "claim_version": c["claim_id"],
        "identity_version": json.loads(c["identity_json"] or "{}").get("v"),
        "status_at_opening": c["epistemic_status"],
        "flags_at_opening": c["flags"] or 0,
        "known_objections": [
            {"handle": o["handle"], "kind": o["kind"], "severity": o["severity"],
             "raised_by": o["raised_by"], "text": o["text"],
             "state": objection_state(conn, o["handle"])}
            for o in access.visible_objections(conn, "claim=?", (claim,))
        ],
        "dependent_claims": [r["src"] for r in access.visible_links(conn, conn.execute(
            "SELECT * FROM links WHERE dst=? AND rel='DERIVED_FROM' AND state!='retired' "
            "ORDER BY src", (claim,)).fetchall())],
    }
    return packet


def packet_hash(packet: dict[str, Any]) -> str:
    return "sha256:" + sha256_hex(canonical_json(packet))


# ── guarded reads ───────────────────────────────────────────────────────────────────────────

def read_review(conn: sqlite3.Connection, review: str, *, reader: str | None) -> dict[str, Any]:
    r = conn.execute("SELECT * FROM reviews WHERE handle=?", (review,)).fetchone()
    if r is None:
        raise KeyError(review)
    access.require_review(conn, r, reader)
    out = dict(r)
    out["body"] = json.loads(out.pop("body_json"))
    return out


def round_overview(conn: sqlite3.Connection, rnd: str) -> dict[str, Any]:
    """What may be shown about a round at any time: its configuration and who has submitted
    (needed to know whether disclosure is possible), never what."""
    r = conn.execute("SELECT * FROM rounds WHERE handle=?", (rnd,)).fetchone()
    subs = conn.execute(
        "SELECT reviewer, stage FROM reviews WHERE round=? ORDER BY seq", (rnd,)
    ).fetchall()
    return {
        "round": rnd, "claim": r["claim"], "phase": r["phase"], "ruleset": r["ruleset"],
        "packet_hash": r["packet_hash"], "auth": r["auth"],
        "config": json.loads(r["config_json"]),
        "submitted": [dict(s) for s in subs],
    }


def anti_delphi_packet(conn: sqlite3.Connection, rnd: str, *, reader: str | None = None
                       ) -> dict[str, Any]:
    from .rules import objection_state

    r = conn.execute("SELECT * FROM rounds WHERE handle=?", (rnd,)).fetchone()
    if not access.is_disclosed(conn, rnd):
        raise BlindViolation(f"{rnd} is still sealed; the anti-Delphi packet exists only after "
                             "disclosure")
    reviews = [read_review(conn, v[0], reader=reader) for v in conn.execute(
        "SELECT handle FROM reviews WHERE round=? AND stage='initial' ORDER BY seq", (rnd,))]
    objections = []
    for o in conn.execute("SELECT * FROM objections WHERE round=? ORDER BY seq", (rnd,)):
        responses = [dict(x) for x in conn.execute(
            "SELECT responder, stance, reason, review, seq FROM objection_responses "
            "WHERE objection=? ORDER BY seq, id", (o["handle"],))]
        objections.append({**dict(o), "state": objection_state(conn, o["handle"]),
                           "responses": responses})
    duty = None
    if reader is not None:
        duty = [o["handle"] for o in objections
                if o["raised_by"] != reader and o["state"] == "open"
                and not any(x["responder"] == reader for x in o["responses"])]
    return {
        "round": rnd,
        "claim": r["claim"],
        "packet": json.loads(r["packet_json"]),
        "initial_reviews": reviews,
        "objections": objections,
        "must_respond_to": duty,
        "rules": "Jeder Gutachter muss jeden offenen Einwand der anderen widerlegen (rebut) oder "
                 "anerkennen (concede), jeweils mit Grund, und eine Gegenprüfung dokumentieren "
                 "(cross_examination: examined, weaknesses_sought, "
                 "counterarguments_considered, common_failure_modes, remaining_objections, "
                 "verdict_reason). Keinen Fehler zu finden ist zulässig, die Prüfung muss aber "
                 "nachvollziehbar sein. Urteils- oder Begründungsänderungen brauchen "
                 "change_reason. Dissens bleibt gespeichert. Diese Phase findet auch bei "
                 "Einstimmigkeit statt.",
        "premature_disclosure": r["premature_reason"],
    }


# ── Markdown views (iPad) ───────────────────────────────────────────────────────────────────

def _md_json(obj: Any) -> str:
    return "```json\n" + json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n```"


def blind_packet_md(conn: sqlite3.Connection, rnd: str) -> str:
    r = conn.execute("SELECT * FROM rounds WHERE handle=?", (rnd,)).fetchone()
    p = json.loads(r["packet_json"])
    lines = [
        f"# Blindpaket {rnd} – {p['claim']['handle']}",
        "",
        f"`packet_hash`: `{r['packet_hash']}`  ·  Regelwerk `{r['ruleset']}`",
        "",
        "Gib dieses Paket in einen **frischen** Chat ohne Vorgeschichte. Zeige keine anderen "
        "Gutachten. Das Gutachten muss den `packet_hash` nennen. Wenn du die Aussage schon "
        "kanntest, setze `prior_exposure`.",
        "",
        f"> {p['claim']['statement']}",
        "",
        _md_json(p),
        "",
        "## Antwortformat (l9-Block)",
        "",
        _md_json({
            "op": "submit_review", "round": rnd, "stage": "initial",
            "packet_hash": r["packet_hash"], "verdict": "support|refute|undecided|"
            "insufficient_evidence", "rationale": "…", "method": "…",
            "derivation": {"kind": "own|adopted|none", "from": None,
                           "steps": ["Rechenweg / Argument, Schritt für Schritt"]},
            "independence_statement": "frischer Chat, nur dieses Paket gesehen",
            "weaknesses": [], "counterexamples": [], "objections": [], "uncertainties": [],
            "basis": [], "model_version": "…", "prior_exposure": False,
        }),
    ]
    return "\n".join(lines) + "\n"


def anti_delphi_md(conn: sqlite3.Connection, rnd: str, *, reader: str | None = None) -> str:
    ad = anti_delphi_packet(conn, rnd, reader=reader)
    out = [f"# Anti-Delphi-Paket {rnd} – {ad['claim']}", "", ad["rules"], ""]
    if ad["must_respond_to"] is not None:
        out += [f"**Antwortpflicht für {reader}:** "
                + (", ".join(ad["must_respond_to"]) or "keine offenen Einwände"), ""]
    out.append("## Erstgutachten")
    for v in ad["initial_reviews"]:
        b = v["body"]
        out += ["", f"### {v['handle']} — {v['reviewer']} ({v['family']}), Urteil "
                f"`{v['verdict']}`, Unabhängigkeit `{v['independence']}`",
                "", b.get("rationale") or "", ""]
    out += ["", "## Einwände"]
    for o in ad["objections"]:
        out.append(f"- **{o['handle']}** [{o['kind']}/{o['severity']}] von {o['raised_by']}: "
                   f"{o['text']} — Zustand `{o['state']}`")
        for x in o["responses"]:
            out.append(f"  - {x['responder']}: {x['stance']} — {x['reason']}")
    return "\n".join(out) + "\n"


def objections_md(conn: sqlite3.Connection, claim: str | None = None, *,
                  reader: str | None = None) -> str:
    from .rules import objection_state

    rows = access.visible_objections(conn, "claim=?" if claim else "1",
                                     (claim,) if claim else (), reader=reader)
    out = ["# Einwände" + (f" zu {claim}" if claim else ""), "",
           "| Einwand | Claim | Art | Schwere | von | Phase | Zustand |",
           "|---|---|---|---|---|---|---|"]
    for o in rows:
        state = objection_state(conn, o["handle"])
        out.append(f"| {o['handle']} | {o['claim']} | {o['kind']} | {o['severity']} | "
                   f"{o['raised_by']} | {o['stage'] or '-'} | {state} |")
    return "\n".join(out) + "\n"


def dependencies_md(conn: sqlite3.Connection, claim: str) -> str:
    out = [f"# Abhängigkeiten von {claim}", ""]
    for rel, title in (("DEPENDS_ON", "Annahmen"), ("DERIVED_FROM", "Prämissen")):
        out.append(f"## {title}")
        for r in access.visible_links(conn, conn.execute(
            "SELECT l.handle, l.src, l.dst, l.created_seq, l.state AS ls, n.handle AS h, n.text, "
            "n.state, n.epistemic_status FROM links l JOIN nodes n ON n.handle=l.dst "
            "WHERE l.src=? AND l.rel=? AND l.state!='retired' ORDER BY l.handle", (claim, rel)
        ).fetchall()):
            status = r["epistemic_status"] or r["state"]
            out.append(f"- {r['h']} ({status}, Link {r['handle']} {r['ls']}): {r['text']}")
        out.append("")
    out.append("## Abhängige Claims")
    for r in access.visible_links(conn, conn.execute(
        "SELECT * FROM links WHERE dst=? AND rel='DERIVED_FROM' AND state!='retired' "
        "ORDER BY src", (claim,)
    ).fetchall()):
        out.append(f"- {r['src']}")
    return "\n".join(out) + "\n"


def validation_report_md(conn: sqlite3.Connection, claim: str) -> str:
    from .rules import flag_names

    n = conn.execute("SELECT * FROM nodes WHERE handle=?", (claim,)).fetchone()
    st = json.loads(n["status_json"] or "{}")
    out = [
        f"# Validierungsbericht {claim}",
        "",
        f"> {n['text']}",
        "",
        f"- Epistemischer Status: **{n['epistemic_status']}** "
        f"(Alexandria: {vocab.ALEXANDRIA_STATUS.get(n['epistemic_status'], 'UNVALIDATED')})",
        f"- Lebenszyklus: {n['state']} · Freigabe: {n['release_state']}",
        f"- Prüfmerkmale: {', '.join(flag_names(n['flags'] or 0)) or '—'} (Maske {n['flags']})",
        "",
        "## Nachweisgrade (behauptet < dokumentiert < verifiziert < reproduziert)",
        *[f"- {k}: {v}" for k, v in st.get("levels", {}).items()],
        "",
        "## Begründung",
        *[f"- {r}" for r in st.get("reasons", [])],
        "",
        "## Belege je Prüfmerkmal",
        *[f"- {k}: {', '.join(v)}" for k, v in st.get("flags", {}).items()],
        "",
        "Hinweis: Status und Merkmale sind aus Ereignissen abgeleitet, nicht gesetzt. "
        "`validated` heißt: das Verfahren nach Regelwerk ist bestanden. Es ist keine "
        "Wahrheitsgarantie.",
    ]
    return "\n".join(out) + "\n"
