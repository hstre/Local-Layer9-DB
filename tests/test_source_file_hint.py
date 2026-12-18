"""ADR-0015 E1 (from the Claude-Conjectures comparison): a source without DOI or arXiv id that
names the file hash or URL of an existing source gets a hint, never a merge. The hint is not
stored, so the journal and the derived state are those of the previous engine."""

from __future__ import annotations

SHA = "ab" * 32


def _source(w, title, **kw):
    return w.op("create", {"type": "source", "kind": "preprint", "title": title, **kw})


def test_same_file_hash_is_pointed_out_and_not_merged(w):
    a = _source(w, "A paper", sha256=SHA, url="https://example.org/a.pdf")
    b = _source(w, "The same paper, other title", sha256=SHA.upper())
    assert a.handles[0] != b.handles[0]
    assert any("same file hash" in n and a.handles[0] in n and "NOT merged" in n
               for n in b.notes)
    c = _source(w, "Mirror", url="https://example.org/a.pdf")
    assert c.handles[0] not in (a.handles[0], b.handles[0])
    assert any("same URL" in n and a.handles[0] in n for n in c.notes)
    d = _source(w, "Unrelated", sha256="cd" * 32)
    assert not any("possible duplicate source" in n for n in d.notes)


def test_doi_deduplication_is_unchanged(w):
    a = _source(w, "DOI paper", doi="10.1/x")
    b = _source(w, "DOI paper again", doi="10.1/X")
    assert b.handles == a.handles
    assert any("already exists" in n for n in b.notes)


def test_the_hint_leaves_journal_and_state_unchanged(w):
    _source(w, "A", sha256=SHA)
    _source(w, "B", sha256=SHA)
    before = w.db.conn.execute("SELECT handle, data_json FROM nodes ORDER BY handle").fetchall()
    w.db.rebuild()
    assert w.db.conn.execute("SELECT handle, data_json FROM nodes ORDER BY handle"
                             ).fetchall() == before
