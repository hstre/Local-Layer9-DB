"""F-15 (cross-review of 4443a9f): the journal keeps the past; the work queue reads the present.
A rejected evidence link, a withdrawn objection, a deprecated source or evidence node, an answer
from a withdrawn claim no longer count. Each case is checked after a SQLite rebuild too."""

from __future__ import annotations

import pytest

from layer9db import tasks

from .test_work_queue import _classify, _extracted_claim, _queue, _source


def _both(w, check):
    check()
    w.db.rebuild()
    check()


def _lit(w, title="the cited table"):
    return w.op("create", {"type": "source", "kind": "paper", "title": title,
                           "url": "https://example.org/table.pdf"}).handle


def _source_claim(w):
    c = _extracted_claim(w, 1, _source(w))
    _classify(w, w.gemini, c, [("source_check", "provenance")])
    assert len(_queue(w, c, "SOURCE_CHECK")) == 1
    return c


def _n(w, c, ttype):
    return len(_queue(w, c, ttype))


def test_f15_rejected_evidence_link_reopens_the_source_check(w):
    c = _source_claim(w)
    lit = _lit(w)
    w.db.submit("support", {"target": c, "evidence": lit, "note": "table 2 lists the numbers"},
                actor=w.human, via=[w.claude])
    link = w.db.conn.execute("SELECT handle, state FROM links WHERE src=? AND dst=?",
                             (c, lit)).fetchone()
    assert link["state"] == "proposed" and _n(w, c, "SOURCE_CHECK") == 0
    w.op("reject", {"target": link["handle"], "reason": "the table lists other numbers"})
    _both(w, lambda: _n(w, c, "SOURCE_CHECK") == 1 or pytest.fail("rejected link counts"))


def test_deprecated_source_reopens_the_source_check(w):
    c = _source_claim(w)
    lit = _lit(w)
    w.db.submit("support", {"target": c, "evidence": lit, "note": "table 2 lists the numbers"},
                actor=w.human, via=[w.claude])
    assert _n(w, c, "SOURCE_CHECK") == 0
    w.op("deprecate", {"target": lit, "reason": "the preprint was withdrawn by its authors"})
    _both(w, lambda: _n(w, c, "SOURCE_CHECK") == 1 or pytest.fail("deprecated source counts"))


def test_withdrawn_objection_reopens_the_source_check(w):
    c = _source_claim(w)
    o = w.db.submit("raise_objection", {"target": c, "kind": "evidence_gap", "severity": "major",
                                        "text": "the cited table is not in the source"},
                    actor=w.human, via=[w.claude]).handle
    assert _n(w, c, "SOURCE_CHECK") == 0
    w.db.submit("respond_objection", {"objection": o, "stance": "withdraw",
                                      "reason": "found the table in the appendix"},
                actor=w.human, via=[w.claude])
    _both(w, lambda: _n(w, c, "SOURCE_CHECK") == 1 or pytest.fail("withdrawn objection counts"))


def test_rejected_or_stale_evidence_does_not_locate_a_claim(w):
    bare = w.claim("a statement without a located passage", via=[w.gpt]).handle
    src = _source(w)
    ev = w.db.submit("create", {"type": "evidence", "source": src,
                                "locator": "https://example.org/manuscript.pdf#page=3"},
                     actor=w.human, via=[w.claude]).handle
    w.db.submit("link", {"src": bare, "rel": "HAS_EVIDENCE", "dst": ev}, actor=w.human,
                via=[w.claude])
    assert _n(w, bare, "EVIDENCE_LOCATION") == 0
    w.op("reject", {"target": ev, "reason": "page 3 does not state it"})
    _both(w, lambda: _n(w, bare, "EVIDENCE_LOCATION") == 1 or pytest.fail("stale evidence"))


def test_an_answer_from_a_withdrawn_claim_does_not_answer(w):
    q = w.op("create", {"type": "question", "text": "which filling realises the cone?"}).handle
    ans = w.claim("the cone is realised by the A1 filling").handle
    w.op("link", {"src": ans, "rel": "ANSWERS", "dst": q})

    def open_q():
        return [t for t in tasks.list_tasks(w.db.conn) if t["task_type"] == "OPEN_QUESTION"
                and t["status"] == "open" and t["research_question"].startswith(f"Work on {q}:")]
    assert open_q() == []
    w.op("deprecate", {"target": ans, "reason": "the filling misses four components"})
    _both(w, lambda: len(open_q()) == 1 or pytest.fail("withdrawn answer still answers"))


def test_deprecated_accepted_evidence_no_longer_locates_a_claim(w):
    """deprecate (unlike reject) keeps the link active: the evidence node's state decides."""
    bare = w.claim("a statement with a later withdrawn passage", via=[w.gpt]).handle
    ev = w.op("create", {"type": "evidence", "source": _source(w),
                         "locator": "https://example.org/manuscript.pdf#page=4"}).handle
    w.op("link", {"src": bare, "rel": "HAS_EVIDENCE", "dst": ev})
    assert _n(w, bare, "EVIDENCE_LOCATION") == 0
    w.op("deprecate", {"target": ev, "reason": "page 4 belongs to another version"})
    _both(w, lambda: _n(w, bare, "EVIDENCE_LOCATION") == 1 or pytest.fail("stale evidence"))
