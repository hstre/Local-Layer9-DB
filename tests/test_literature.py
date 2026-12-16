"""Literature from the start: lit_status, evidential vs social support, gap list."""

from __future__ import annotations

from layer9db import query


def test_lit_status_derivation(w):
    c = w.claim("p", category="EMPIRICAL").handle
    assert query.get(w.db.conn, c)["lit_status"] == "none"
    assert c in query.open_items(w.db.conn)["literature_gaps"]

    s1 = w.op("create", {"type": "source", "title": "Paper A", "kind": "paper"}).handle
    w.op("link", {"src": c, "rel": "MENTIONED_IN", "dst": s1})
    assert query.get(w.db.conn, c)["lit_status"] == "mentioned"

    e = w.op("create", {"type": "evidence", "source": s1, "quote": "we observe p",
                        "page": 3}).handle
    w.op("support", {"target": c, "evidence": e})
    assert query.get(w.db.conn, c)["lit_status"] == "supported"
    assert c not in query.open_items(w.db.conn)["literature_gaps"]

    s2 = w.op("create", {"type": "source", "title": "Paper B", "kind": "paper"}).handle
    w.op("challenge", {"target": c, "against": s2, "reason": "B finds not-p"})
    view = query.get(w.db.conn, c)
    assert view["lit_status"] == "contested"
    assert view["epistemic_status"] == "contested"


def test_evidential_and_social_support_are_counted_apart(w):
    c = w.claim("p").handle
    s = w.op("create", {"type": "source", "title": "Paper", "kind": "paper"}).handle
    w.op("support", {"target": c})
    w.op("support", {"target": c}, via=[w.claude])
    w.op("support", {"target": c, "evidence": s})
    view = query.get(w.db.conn, c)
    assert (view["support_evidential"], view["support_social"]) == (1, 2)


def test_source_dedupes_on_doi(w):
    s1 = w.op("create", {"type": "source", "title": "X", "kind": "paper", "doi": "10.1/ABC"})
    s2 = w.op("create", {"type": "source", "title": "X (again)", "kind": "paper",
                         "doi": "10.1/abc"})
    assert s1.handle == s2.handle


def test_search_finds_claims(w):
    w.claim("non-orientable surfaces have no consistent normal")
    hits = query.search(w.db.conn, "orientable normal")
    assert hits and hits[0].startswith("C-")
