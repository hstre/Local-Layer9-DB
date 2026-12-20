"""ADR-0016 (generation 13): provenance of a relation in the journal, no self-confirmation.

Synthetic data only. Covers the order of 20.12.2026: provenance survives import and rebuild,
originators / contributors / submitters / claim authors cannot confirm a link independently
(directly, relayed by a third party, or under another handle of the same principal), an
independent counter-check succeeds, unclear origin keeps independence open, faulty proposals
are refused without partial import, older journals replay unchanged, decisions are identical
before and after a rebuild.
"""

from __future__ import annotations

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

from layer9db import Layer9, OpError, engine, linkprov

from .conftest import make_clock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import apply_proposal  # noqa: E402

S = linkprov.SCHEMA


def _prov(originator, contributors, counter, **extra):
    return {"schema": S, "originator": originator, "contributors": contributors,
            "counterreviewer": counter, **extra}


def _two_claims(w):
    a = w.claim("the heat trace has a glide term").handle
    b = w.claim("isospectral flat Klein bottles are isometric").handle
    return a, b


def _link(w, a, b, prov, *, via=None):
    via = [w.gpt] if via is None else via
    payload = {"src": b, "rel": "DERIVED_FROM", "dst": a}
    if prov is not None:
        payload[linkprov.FIELD] = prov
    return w.op("link", payload, via=via).handle


def _review(w, link, who, verdict="confirms", *, relay=()):
    human = who in (w.human, w.expert)
    return w.db.submit("review_link", {"target": link, "verdict": verdict,
                                       "reason": f"{who} re-derived the dependency from the text"},
                       actor=who if human else w.human, via=[] if human else [*relay, who])


def _dump(db: Layer9) -> dict:
    out = {}
    for t in ("links", "link_provenance", "link_reviews", "nodes", "status_history"):
        out[t] = [tuple(r) for r in db.conn.execute(f"SELECT * FROM {t} ORDER BY rowid")]
    return out


# ── 1. the finding, and that different provenance now reaches the journal ─────────────────────

def test_different_provenance_is_kept_apart_in_journal_and_cache(w):
    a, b = _two_claims(w)
    variants = [
        _prov({"external": "R. R. Isangulov", "locator": "S. 41"}, [], {"open": "unassigned"}),
        _prov({"identity": w.gpt, "locator": "Bericht §2"},
              [{"identity": w.claude, "role": "Prüfrechnung"}], {"identity": w.gemini}),
        _prov({"open": "first proposer not found"}, {"open": "not reconstructed"},
              {"open": "unassigned"}),
    ]
    links = []
    for i, p in enumerate(variants):
        c = w.claim(f"variant claim {i}").handle
        links.append(w.op("link", {"src": c, "rel": "DERIVED_FROM", "dst": a,
                                   linkprov.FIELD: p}, via=[w.gpt]).handle)
    recs = [json.loads(x) for x in (w.root / "journal" / "ops.jsonl").read_text().splitlines()]
    stored = [r["payload"][linkprov.FIELD] for r in recs if r["op"] == "link"]
    assert stored == variants                       # the journal holds them, distinct
    rows = [json.loads(linkprov.versions(w.db.conn, h)[0]["data_json"]) for h in links]
    assert rows == [linkprov.normalize(p) for p in variants]
    assert [linkprov.origin_state(w.db.conn, h) for h in links] == [
        "documented", "documented", "open"]
    # the provenance is not duplicated into the link's own data
    assert all(linkprov.FIELD not in json.loads(w.db.conn.execute(
        "SELECT data_json FROM links WHERE handle=?", (h,)).fetchone()[0]) for h in links)
    assert b


def test_provenance_was_a_controlled_field_and_must_use_its_own_name(w):
    a, b = _two_claims(w)
    res = w.op("link", {"src": b, "rel": "DERIVED_FROM", "dst": a,
                        "provenance": {"originator": "x"}}, via=[w.gpt])
    assert "provenance" in res.stripped            # why the old field never reached the cache


# ── 2. no self-confirmation ──────────────────────────────────────────────────────────────────

@pytest.fixture
def edge(w):
    a, b = _two_claims(w)
    p = _prov({"identity": w.claude, "locator": "Bericht C-65, §3"},
              [{"identity": w.gemini, "role": "Gegenrechnung"}], {"open": "noch unbesetzt"})
    return _link(w, a, b, p, via=[w.gpt])     # Claude's idea, passed on and submitted by GPT


@pytest.mark.parametrize("who", ["claude", "gemini", "gpt", "human"])
def test_originator_contributor_submitter_and_claim_author_cannot_confirm(w, edge, who):
    ident = getattr(w, who)
    with pytest.raises(OpError) as e:
        _review(w, edge, ident)
    assert e.value.code == "not_independent"


def test_relay_through_a_third_party_does_not_launder(w, edge):
    other = w.llm("mistral")
    with pytest.raises(OpError, match="not_independent"):
        _review(w, edge, w.claude, relay=[other])       # Claude's text, passed on by another
    with pytest.raises(OpError, match="not_independent"):
        _review(w, edge, other, relay=[w.claude])       # Claude as conduit counts too


def test_another_handle_of_the_same_principal_is_refused(w, edge):
    twin = w.db.submit("register_identity", {
        "kind": "llm", "label": "claude @ claude code", "model_family": "anthropic",
        "declared_model": "claude-opus-5-5"}, actor=w.human).handle
    assert twin != w.claude
    with pytest.raises(OpError, match="not_independent"):
        _review(w, edge, twin)


def test_independent_counter_check_succeeds_and_can_dispute(w, edge):
    outsider = w.llm("mistral")
    res = _review(w, edge, outsider)
    assert res.handles[0].startswith("G-")
    v = linkprov.view(w.db.conn, edge)
    assert v["reviews"][0]["independence_now"] == "independent"
    assert v["reviews"][0]["independence_at_record"] == "independent"
    # an involved party may disagree with its own link: recorded, never independent
    d = _review(w, edge, w.claude, "disputes")
    assert linkprov.view(w.db.conn, edge)["reviews"][1]["independence_at_record"] == "involved"
    assert d.handles


def test_unclear_origin_keeps_independence_open(w):
    a, b = _two_claims(w)
    open_link = _link(w, a, b, _prov({"open": "unknown"}, [], {"open": "unassigned"}))
    c = w.claim("third claim").handle
    bare = _link(w, a, c, None)
    outsider = w.llm("mistral")
    _review(w, open_link, outsider)
    _review(w, bare, outsider)
    assert linkprov.view(w.db.conn, open_link)["reviews"][0]["independence_now"] == "open"
    assert linkprov.view(w.db.conn, bare)["reviews"][0]["independence_now"] == "open"
    assert linkprov.origin_state(w.db.conn, bare) == "absent"


# ── 3. assignment of the counter-reviewer ────────────────────────────────────────────────────

def test_assignment_of_an_involved_counterreviewer_is_refused(w):
    a, b = _two_claims(w)
    with pytest.raises(OpError, match="not_independent"):   # submitter GPT as its own checker
        _link(w, a, b, _prov({"identity": w.claude, "locator": "x"}, [],
                             {"identity": w.gpt}))
    with pytest.raises(OpError, match="conflicting_provenance"):
        _link(w, a, b, _prov({"identity": w.claude, "locator": "x"}, [],
                             {"identity": w.claude}))
    assert w.db.conn.execute("SELECT COUNT(*) FROM links WHERE src=?", (b,)).fetchone()[0] == 0
    ok = _link(w, a, b, _prov({"identity": w.claude, "locator": "x"}, [],
                              {"identity": w.gemini}))
    assert _review(w, ok, w.gemini).handles
    assert linkprov.view(w.db.conn, ok)["reviews"][0]["assigned"] is True


def test_a_later_version_adds_involvement_and_is_versioned(w, edge):
    outsider = w.llm("mistral")
    _review(w, edge, outsider)
    w.db.submit("amend_link_provenance", {
        "target": edge, "reason": "Nachtrag: mistral hat die Gleichung mitentwickelt",
        linkprov.FIELD: _prov({"identity": w.claude, "locator": "Bericht C-65, §3"},
                              [{"identity": outsider, "role": "Mitentwicklung"}],
                              {"open": "neu zu besetzen"})}, actor=w.human, via=[w.gemini])
    v = linkprov.view(w.db.conn, edge)
    assert [x["version"] for x in v["versions"]] == [1, 2]
    # removal from the newer version does not remove involvement (union over versions)
    assert w.gemini in v["involved"]
    # the earlier confirmation stays recorded, its current independence is re-derived
    assert v["reviews"][0]["independence_at_record"] == "independent"
    assert v["reviews"][0]["independence_now"] == "involved"
    with pytest.raises(OpError, match="not_independent"):
        _review(w, edge, outsider)


def test_an_amendment_cannot_assign_a_now_involved_counterreviewer(w, edge):
    with pytest.raises(OpError, match="not_independent"):
        w.db.submit("amend_link_provenance", {
            "target": edge, "reason": "Gegenprüfer zuweisen",
            linkprov.FIELD: _prov({"identity": w.claude, "locator": "x"}, [],
                                  {"identity": w.gemini})}, actor=w.human)


def test_submitter_in_payload_must_match_the_chain(w):
    a, b = _two_claims(w)
    with pytest.raises(OpError, match="conflicting_provenance"):
        _link(w, a, b, _prov({"identity": w.claude, "locator": "x"}, [], {"open": "-"},
                             submitter={"identity": w.gemini}), via=[w.gpt])


@pytest.mark.parametrize("bad, code", [
    ({"schema": S, "originator": {"identity": "I-2"}, "contributors": [],
      "counterreviewer": {"open": "x"}}, "bad_provenance"),              # no locator/commit
    ({"schema": S, "originator": {"open": ""}, "contributors": [],
      "counterreviewer": {"open": "x"}}, "bad_provenance"),              # open without reason
    ({"schema": S, "originator": {"open": "x"}, "contributors": [],
      "counterreviewer": {"open": "x"}, "who": 1}, "bad_provenance"),    # unknown field
    ({"schema": S, "originator": {"open": "x"}, "contributors": [],
      "counterreviewer": {"identity": "$dot"}}, "bad_provenance"),       # unresolved ref
    ({"schema": S, "originator": {"open": "x"},
      "contributors": [{"identity": "I-2", "role": "a"}, {"identity": "I-2", "role": "b"}],
      "counterreviewer": {"open": "x"}}, "conflicting_provenance"),
    ({"schema": S, "originator": {"identity": "I-99", "locator": "x"}, "contributors": [],
      "counterreviewer": {"open": "x"}}, "unknown_identity"),
])
def test_faulty_records_are_refused_before_writing(w, bad, code):
    a, b = _two_claims(w)
    n = w.db.conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]
    with pytest.raises(OpError) as e:
        _link(w, a, b, bad)
    assert e.value.code == code
    assert w.db.conn.execute("SELECT COUNT(*) FROM links").fetchone()[0] == n


# ── 4. import via apply_proposal, faulty proposals, rebuild ──────────────────────────────────

def _proposal():
    return {"ops": [
        {"op": "register_identity", "actor": "I-1", "ref": "$dot",
         "payload": {"kind": "llm", "label": "dot synthetic", "model_family": "openai",
                     "declared_model": "dot-synthetic"}},
        {"op": "claim", "actor": "I-1", "via": ["$dot"], "ref": "$heat",
         "payload": {"statement": "synthetic heat trace", "category": "MODEL",
                     "modality": "suggestion"}},
        {"op": "claim", "actor": "I-1", "via": ["$dot"], "ref": "$rigid",
         "payload": {"statement": "synthetic rigidity", "category": "MODEL",
                     "modality": "suggestion"}},
        {"op": "link", "actor": "I-1", "via": ["$dot"], "ref": "$edge",
         "payload": {"src": "$rigid", "rel": "DERIVED_FROM", "dst": "$heat"}},
    ], "relationship_provenance": {"$edge": {
        "schema": S, "originator": {"external": "synthetic author", "locator": "S. 41"},
        "contributors": [{"identity": "$dot", "role": "Extraktion"}],
        "submitter": {"identity": "$dot"},
        "counterreviewer": {"open": "keine Zuweisung"}}}}


@pytest.fixture
def node(tmp_path):
    home = tmp_path / "node"
    db = Layer9(home, clock=make_clock())
    db.submit("register_identity", {"kind": "human", "label": "operator"}, actor=None)
    db.close()
    return home


def _ops(home):
    return (home / "journal" / "ops.jsonl").read_text()


def test_import_through_the_tool_and_rebuild_keep_provenance_and_decisions(node, tmp_path):
    assert apply_proposal.main([str(node), _write(tmp_path, _proposal()), "--write"]) == 0
    db = Layer9(node)
    edge = db.conn.execute("SELECT handle FROM links WHERE rel='DERIVED_FROM'").fetchone()[0]
    dot = db.conn.execute("SELECT handle FROM identities WHERE label='dot synthetic'"
                          ).fetchone()[0]
    v = linkprov.view(db.conn, edge)
    assert v["versions"][0]["contributors"] == [{"identity": dot, "role": "Extraktion"}]
    assert v["versions"][0]["operator"] == "I-1" and v["versions"][0]["recorded_by"] == dot
    other = db.submit("register_identity", {"kind": "llm", "label": "independent",
                                            "model_family": "x", "declared_model": "x"},
                      actor="I-1").handle
    with pytest.raises(OpError, match="not_independent"):
        db.submit("review_link", {"target": edge, "verdict": "confirms",
                                  "reason": "dot checks its own extraction"},
                  actor="I-1", via=[dot])
    db.submit("review_link", {"target": edge, "verdict": "confirms",
                              "reason": "re-derived from Satz 1 and Lemma 2"},
              actor="I-1", via=[other])
    before, view_before = _dump(db), linkprov.view(db.conn, edge)
    db.close()
    shutil.rmtree(node / ".cache")
    db = Layer9(node)                                   # rebuild from the journal
    try:
        assert _dump(db) == before
        assert linkprov.view(db.conn, edge) == view_before
        assert view_before["reviews"][0]["independence_now"] == "independent"
    finally:
        db.close()


def _write(tmp_path, proposal) -> str:
    p = tmp_path / f"p{len(list(tmp_path.glob('p*.json')))}.json"
    p.write_text(json.dumps(proposal, ensure_ascii=False))
    return str(p)


def _broken():
    p = _proposal()
    orphan = copy.deepcopy(p)
    orphan["relationship_provenance"]["$nothing"] = orphan["relationship_provenance"]["$edge"]
    double = copy.deepcopy(p)
    double["ops"][3]["payload"][linkprov.FIELD] = p["relationship_provenance"]["$edge"]
    missing = copy.deepcopy(p)
    del missing["relationship_provenance"]
    not_ident = copy.deepcopy(p)
    not_ident["relationship_provenance"]["$edge"]["counterreviewer"] = {"identity": "$heat"}
    undefined = copy.deepcopy(p)
    undefined["ops"][3]["payload"]["dst"] = "$later"
    twice = copy.deepcopy(p)
    twice["ops"][2]["ref"] = "$heat"
    invalid = copy.deepcopy(p)
    invalid["relationship_provenance"]["$edge"]["originator"] = {"external": "x"}
    late_fail = copy.deepcopy(p)      # passes validation, the engine refuses the last op
    late_fail["relationship_provenance"]["$edge"]["counterreviewer"] = {"identity": "$dot"}
    late_fail["relationship_provenance"]["$edge"]["contributors"] = []
    return {"orphan": orphan, "double": double, "missing": missing, "not_ident": not_ident,
            "undefined": undefined, "twice": twice, "invalid": invalid, "late_fail": late_fail}


@pytest.mark.parametrize("case", sorted(_broken()))
def test_faulty_proposals_never_import_partially(node, tmp_path, case):
    before = _ops(node)
    assert apply_proposal.main([str(node), _write(tmp_path, _broken()[case]), "--write"]) == 1
    assert _ops(node) == before


def test_without_provenance_is_a_dry_run_option_only(node, tmp_path):
    p = _write(tmp_path, _broken()["missing"])
    assert apply_proposal.main([str(node), p, "--without-provenance"]) == 0
    with pytest.raises(SystemExit):
        apply_proposal.main([str(node), p, "--write", "--without-provenance"])


# ── 5. older journals ────────────────────────────────────────────────────────────────────────

def test_generation_12_records_replay_as_before(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 12)
    home = tmp_path / "old"
    db = Layer9(home, clock=make_clock())
    h = db.submit("register_identity", {"kind": "human", "label": "h"}, actor=None).handle
    a = db.submit("claim", {"statement": "a", "category": "MODEL", "modality": "hypothesis"},
                  actor=h).handle
    b = db.submit("claim", {"statement": "b", "category": "MODEL", "modality": "hypothesis"},
                  actor=h).handle
    raw = {"anything": "stored verbatim before generation 13"}
    link = db.submit("link", {"src": b, "rel": "DERIVED_FROM", "dst": a,
                              linkprov.FIELD: raw}, actor=h).handle
    with pytest.raises(OpError, match="unsupported"):
        db.submit("review_link", {"target": link, "verdict": "disputes", "reason": "too early"},
                  actor=h)
    before = _dump(db)
    db.close()
    monkeypatch.setattr(engine, "ENGINE_GENERATION", 13)
    shutil.rmtree(home / ".cache")
    db = Layer9(home)
    try:
        assert _dump(db) == before
        assert json.loads(db.conn.execute("SELECT data_json FROM links WHERE handle=?",
                                          (link,)).fetchone()[0])[linkprov.FIELD] == raw
        assert linkprov.versions(db.conn, link) == []
        assert linkprov.origin_state(db.conn, link) == "absent"
    finally:
        db.close()


# ── 6. blind phase ───────────────────────────────────────────────────────────────────────────

def test_counter_check_during_a_blind_round_is_embargoed(w, edge):
    src = w.db.conn.execute("SELECT src FROM links WHERE handle=?", (edge,)).fetchone()[0]
    w.open(src, [w.expert, w.llm("google", "blind reviewer")])
    outsider = w.llm("mistral")
    res = _review(w, edge, outsider)
    assert any("embargoed" in n for n in res.notes)
    assert linkprov.view(w.db.conn, edge)["reviews"] == []                 # public reader
    assert linkprov.view(w.db.conn, edge, reader=outsider)["reviews"]      # its author


# ── 7. duplicate JSON keys (Nachauftrag 20.12.: counter-check on eea2158) ───────────────────

_P = ('{"schema":"l9-link-provenance-1","originator":{"external":"A","locator":"LOC"},'
      '"contributors":[],"counterreviewer":{"open":"x"}}')
_OPS = ('[{"op":"claim","actor":"I-1","ref":"$a","payload":{"statement":"a","category":"MODEL",'
        '"modality":"hypothesis"}},'
        '{"op":"claim","actor":"I-1","ref":"$b","payload":{"statement":"b","category":"MODEL",'
        '"modality":"hypothesis"}},'
        '{"op":"link","actor":"I-1","ref":"$edge","payload":{"src":"$b","rel":"DERIVED_FROM",'
        '"dst":"$a"EXTRA}}]')


def _p(loc: str) -> str:
    return _P.replace("LOC", loc)


def _ops_raw(extra: str = "") -> str:
    return _OPS.replace("EXTRA", extra)


def _raw(ops: str, prov: str) -> str:
    return '{"ops":' + ops + ',"relationship_provenance":{' + prov + '}}'


RAW_OK = _raw(_ops_raw(), '"$edge":' + _p("S. 41"))
RAW_DUP = {
    # the counter-check's case: two provenance entries, contradictory locators
    "provenance_entry": _raw(_ops_raw(), '"$edge":' + _p("S. 99") + ',"$edge":' + _p("S. 41")),
    "identical_values": _raw(_ops_raw(), '"$edge":' + _p("S. 41") + ',"$edge":' + _p("S. 41")),
    "unicode_escape": _raw(_ops_raw(),
                           '"$edge":' + _p("S. 99") + ',"\\u0024edge":' + _p("S. 41")),
    "root": '{"ops":' + _ops_raw() + ',"ops":' + _ops_raw()
            + ',"relationship_provenance":{"$edge":' + _p("S. 41") + '}}',
    "operation": RAW_OK.replace('{"op":"link","actor":"I-1",',
                                '{"op":"link","actor":"I-1","actor":"I-1",'),
    "payload": _raw(_ops_raw(',"dst":"$b"'), '"$edge":' + _p("S. 41")),
    "inside_provenance": RAW_OK.replace('"locator":"S. 41"',
                                        '"locator":"S. 41","locator":"S. 99"'),
}


@pytest.mark.parametrize("case", sorted(RAW_DUP))
@pytest.mark.parametrize("write", [False, True])
def test_duplicate_json_keys_are_refused_at_every_level(node, tmp_path, case, write, capsys):
    p = tmp_path / "dup.json"
    p.write_text(RAW_DUP[case], encoding="utf-8")
    before_journal = _ops(node)
    db = Layer9(node)
    before = _dump(db)
    db.close()
    assert apply_proposal.main([str(node), str(p), *(["--write"] if write else [])]) == 1
    err = capsys.readouterr().err
    assert "duplicate JSON key" in err
    assert "S. 99" not in err and "S. 41" not in err           # no payload values in the message
    assert _ops(node) == before_journal
    db = Layer9(node)
    try:
        assert _dump(db) == before
    finally:
        db.close()


def test_same_field_names_in_separate_objects_stay_valid_and_survive_rebuild(node, tmp_path):
    assert RAW_OK.count('"actor"') == 3 and RAW_OK.count('"statement"') == 2
    p = tmp_path / "ok.json"
    p.write_text(RAW_OK, encoding="utf-8")
    assert apply_proposal.main([str(node), str(p), "--write"]) == 0
    db = Layer9(node)
    edge = db.conn.execute("SELECT handle FROM links WHERE rel='DERIVED_FROM'").fetchone()[0]
    want = linkprov.view(db.conn, edge)
    db.close()
    shutil.rmtree(node / ".cache")
    db = Layer9(node)
    try:
        got = linkprov.view(db.conn, edge)
        assert got == want
        assert got["versions"][0]["originator"]["locator"] == "S. 41"
    finally:
        db.close()
