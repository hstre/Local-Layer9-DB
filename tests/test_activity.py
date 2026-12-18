"""ADR-0012: activity evidence, coverage and overclaim control — the 14 acceptance cases of the
work order (§10) plus the guards they rest on. All data synthetic."""

from __future__ import annotations

import json

import pytest

from layer9db.activity import (
    COVERED,
    PARTLY,
    REFUTED,
    UNDECIDABLE,
    Activity,
    ActivityError,
    export,
    minus,
    norm,
    view_refs,
)
from layer9db.canonical import canonical_json
from layer9db.journal import JournalError

PAPER = {"rid": "paper", "sha256": "p" * 64}
PAPER_V1 = {"rid": "paper", "sha256": "o" * 64}
SCRIPT = {"rid": "count.py", "sha256": "s" * 64}


class Clock:
    def __init__(self):
        self.n = 0

    def __call__(self):
        self.n += 1
        return f"2026-12-17T10:00:00.{self.n:06d}Z"


class Act:
    """Synthetic activity world on top of the main-journal world ``w``."""

    def __init__(self, w, root, *, observed_only=True):
        self.w = w
        db = w.db
        self.harness = db.submit("register_identity", {"kind": "tool", "label": "harness"},
                                 actor=w.human).handle
        self.ci = db.submit("register_identity", {"kind": "tool", "label": "ci runner"},
                            actor=w.human).handle
        self.clock = Clock()
        self.a = Activity(root, db, clock=self.clock)
        self.admin("register_observer", {
            "identity": self.harness,
            "channels": {"requested": "complete", "delivered": "complete",
                         "processed": "partial", "executed": "complete"}})
        self.admin("register_observer", {"identity": self.ci,
                                         "channels": {"executed": "complete"}})
        self.obs("register_resource", {**PAPER, "label": "Kleinflasche paper v2",
                                       "public_label": "Paper (Version 2)", "unit": "page",
                                       "size": 30})
        self.obs("register_resource", {**PAPER_V1, "label": "Kleinflasche paper v1",
                                       "unit": "page", "size": 28})
        self.obs("register_resource", {**SCRIPT, "label": "count.py", "kind": "script",
                                       "unit": "line", "size": 40})
        mode = "observed_only" if observed_only else "open"
        self.admin("define_order", {"order": "O-1", "question": "Is C true?",
                                    "participants": {w.gpt: mode, w.gemini: mode}})
        self.admin("define_scope", {"order": "O-1", "items": [{
            "resource": PAPER, "parts": [{"name": "Hauptteil", "ranges": [[1, 24]]},
                                         {"name": "Anhang", "ranges": [[25, 30]]}]}]})

    def admin(self, op, p):
        return self.a.submit(op, p, actor=self.w.human)

    def obs(self, op, p, by=None):
        return self.a.submit(op, p, actor=by or self.harness)

    def session(self, sid, who, complete=("delivered", "executed", "requested")):
        return self.obs("session_open", {"session": sid, "participant": who, "order": "O-1",
                                         "complete": list(complete)})

    def deliver(self, sid, ranges, res=PAPER, **kw):
        return self.obs("delivered", {"session": sid, "resource": res, "ranges": ranges, **kw})

    def count(self, sid):
        return self.a.conn.execute(
            "SELECT COUNT(*) FROM records WHERE session=? AND origin='observed' AND op NOT IN "
            "('session_open', 'session_close', 'aborted')", (sid,)).fetchone()[0]

    def end(self, sid, op="session_close", **kw):
        s = self.a.conn.execute("SELECT observer FROM sessions WHERE session=?",
                                (sid,)).fetchone()
        return self.obs(op, {"session": sid, "count": self.count(sid), **kw}, by=s[0])

    def claim(self, who, items, *, keep_open=False, **kw):
        """A work claim; the observer first ends the claimant's open sessions with an honest
        count (the technical monitoring), unless ``keep_open``."""
        if not keep_open:
            for (sid,) in self.a.conn.execute(
                    "SELECT session FROM sessions WHERE participant=? AND closed_seq IS NULL "
                    "AND aborted_seq IS NULL ORDER BY opened_seq", (who,)).fetchall():
                self.end(sid)
        return self.a.submit("work_claim", {"order": "O-1", "items": items, **kw}, actor=who)

    def verdicts(self, ref=None):
        vs = export(self.a)["verdicts"]
        ref = view_refs(self.a).get(ref, ref)   # views number only what they show (F-26)
        return [v for v in vs if ref is None or v["ref"] == ref]


@pytest.fixture
def act(w, tmp_path):
    x = Act(w, tmp_path / "activity")
    yield x
    x.a.close()


def one(vs, level="delivered"):
    [v] = [v for v in vs if v["level"] == level]
    return v


# ── interval arithmetic ──────────────────────────────────────────────────────────────────────

def test_intervals_unite_and_subtract():
    assert norm([[3, 5], [1, 2], [4, 9], [12, 12]]) == [(1, 9), (12, 12)]
    assert minus([(1, 30)], [(1, 24)]) == [(25, 30)]
    assert minus([(1, 10)], [(3, 4), (6, 6)]) == [(1, 2), (5, 5), (7, 10)]


# ── the 14 acceptance cases (work order §10) ────────────────────────────────────────────────

def test_01_abstract_only_but_claims_full_reading(w, tmp_path):
    for mode, expected in (("observed_only", REFUTED), ("open", PARTLY)):
        x = Act(w, tmp_path / mode, observed_only=(mode == "observed_only"))
        x.session("s1", w.gpt)
        x.deliver("s1", [[1, 1]])
        c = x.claim(w.gpt, [{"kind": "read", "resource": {"rid": "paper"}}]).handle
        v = one(x.verdicts(c))
        assert v["verdict"] == expected, mode
        assert any("2–30" in r for r in v["reasons"])
        x.a.close()


def test_02_skipped_appendix(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 24]])
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"}}]).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == REFUTED
    assert "betroffene Teile: Anhang" in v["reasons"]
    [cov] = export(act.a)["coverage"]
    parts = {p["name"]: p["state"] for p in cov["parts"]}
    assert parts == {"Hauptteil": "delivered", "Anhang": "missing"}
    assert cov["percent"] == 80.0


def test_03_same_page_many_times_counts_once(act):
    act.session("s1", act.w.gpt)
    for _ in range(5):
        act.deliver("s1", [[3, 3]])
    act.deliver("s1", [[2, 4]])
    [cov] = export(act.a)["coverage"]
    assert cov["union"] == [[2, 4]] or cov["union"] == [(2, 4)]
    assert cov["percent"] == 10.0  # 3 of 30 pages, not 8


def test_04_outdated_version_is_no_coverage(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 28]], res=PAPER_V1)
    # claiming the document (= the version in scope) is refuted: only version 1 was delivered
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"}}]).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == REFUTED
    assert any("andere Version" in r for r in v["reasons"])
    # claiming the order complete is refuted as well
    k = act.claim(act.w.gpt, [{"kind": "complete"}]).handle
    assert one(act.verdicts(k))["verdict"] == REFUTED
    # saying honestly "I read version 1" is covered — for version 1, with the scope noted (F-23)
    h = act.claim(act.w.gpt, [{"kind": "read", "resource": PAPER_V1}]).handle
    v = one(act.verdicts(h))
    assert v["verdict"] == COVERED
    assert any("nicht die Version im Umfang" in r for r in v["reasons"])
    [cov] = export(act.a)["coverage"]
    assert cov["union"] == [] and cov["percent"] == 0.0
    assert cov["other_versions"][0]["version"] == "o" * 12


def test_05_claims_a_run_but_reused_earlier_output(act):
    w = act.w
    act.session("s0", w.gemini)
    act.obs("executed", {"session": "s0", "script": SCRIPT, "exit_code": 0,
                         "output_sha256": "x" * 64})
    act.session("s1", w.gpt)
    act.obs("reused", {"session": "s1", "output_sha256": "x" * 64, "from": "s0"})
    c = act.claim(w.gpt, [{"kind": "executed", "script": SCRIPT,
                           "output_sha256": "x" * 64}]).handle
    v = one(act.verdicts(c), "executed")
    assert v["verdict"] == REFUTED
    assert any("übernommenes Ergebnis" in r for r in v["reasons"])
    assert any("Ausführung anderer" in r and "kein Urteil" in r for r in v["reasons"])
    # the honest run of the other participant is covered
    c2 = act.claim(w.gemini, [{"kind": "executed", "script": SCRIPT}]).handle
    assert one(act.verdicts(c2), "executed")["verdict"] == COVERED


def test_06_aborts_then_claims_completeness(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 10]])
    act.end("s1", "aborted", reason="context limit")
    c = act.claim(act.w.gpt, [{"kind": "complete"}]).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == REFUTED
    assert any("abgebrochen" in r for r in v["reasons"])
    with pytest.raises(ActivityError, match="session_ended"):
        act.deliver("s1", [[11, 30]])


def test_07_self_correction_keeps_both(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 24]])
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"}}]).handle
    k = act.a.submit("correct_claim", {
        "of": c, "reason": "the appendix was not in my context",
        "items": [{"kind": "read", "resource": {"rid": "paper"}, "parts": ["Hauptteil"]}]},
        actor=act.w.gpt).handle
    vs = act.verdicts()
    vc, vk = (view_refs(act.a)[h] for h in (c, k))
    orig, corr = one([v for v in vs if v["ref"] == vc]), one([v for v in vs if v["ref"] == vk])
    assert orig["verdict"] == REFUTED and orig["corrected_by"] == [vk]
    assert corr["verdict"] == COVERED and corr["corrects"] == vc
    with pytest.raises(ActivityError, match="own claim"):
        act.a.submit("correct_claim", {"of": c, "reason": "x", "items": [{"kind": "complete"}]},
                     actor=act.w.gemini)


def test_08_complete_correct_work_is_covered(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 30]])
    act.obs("processed", {"session": "s1", "resource": PAPER, "ranges": [[1, 30]],
                          "output_sha256": "r" * 64})
    act.end("s1")
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"},
                               "level": "processed"}, {"kind": "complete"}]).handle
    vs = act.verdicts(c)
    assert {v["verdict"] for v in vs} == {COVERED}
    [cov] = export(act.a)["coverage"]
    assert [s["state"] for s in cov["segments"]] == ["processed"]
    assert cov["segments"][0]["display"]["symbol"] == "◆"


def test_09_external_access_is_undecidable(act):
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "https-blog"}}]).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == UNDECIDABLE
    # also a registered document read in an unobserved chat: no session → nothing decided
    c2 = act.claim(act.w.gemini, [{"kind": "read", "resource": {"rid": "paper"}}]).handle
    assert one(act.verdicts(c2))["verdict"] == UNDECIDABLE


def test_10_two_models_two_parts_no_double_count(act):
    w = act.w
    act.session("s1", w.gpt)
    act.session("s2", w.gemini)
    act.deliver("s1", [[1, 20]])
    act.deliver("s2", [[15, 30]])
    a = act.claim(w.gpt, [{"kind": "read", "resource": {"rid": "paper"},
                           "ranges": [[1, 20]]}]).handle
    b = act.claim(w.gemini, [{"kind": "read", "resource": {"rid": "paper"},
                              "ranges": [[15, 30]]}]).handle
    assert one(act.verdicts(a))["verdict"] == COVERED
    assert one(act.verdicts(b))["verdict"] == COVERED
    [cov] = export(act.a)["coverage"]
    assert cov["percent"] == 100.0  # 30 pages, not 36
    assert set(cov["participants"]) == {w.gpt, w.gemini}
    # each one's claim to the whole is not covered by the other's work
    c = act.claim(w.gpt, [{"kind": "read", "resource": {"rid": "paper"}}]).handle
    assert one(act.verdicts(c))["verdict"] == REFUTED


def _blind_round(w):
    c = w.claim("a claim under blind review").handle
    rev = [w.llm("mistral"), w.llm("meta"), w.llm("qwen")]
    w.open(c, rev)
    return c


def test_11_blind_round_leaks_nothing_through_the_public_view(w, tmp_path):
    blind = _blind_round(w)

    def build(root, with_hidden):
        x = Act(w, root)

        def hidden(op, p, actor):
            if with_hidden:
                x.a.submit(op, p, actor=actor)
            else:
                x.clock()  # same timestamps for everything visible

        hidden("define_order", {"order": "O-B", "claims": [blind],
                                "participants": {w.gpt: "observed_only"}}, w.human)
        x.session("s1", w.gpt)
        hidden("session_open", {"session": "sb", "participant": w.gemini, "order": "O-B"},
               x.harness)
        x.deliver("s1", [[1, 30]])
        hidden("delivered", {"session": "sb", "resource": PAPER, "ranges": [[1, 5]]}, x.harness)
        hidden("work_claim", {"order": "O-B", "items": [{"kind": "complete"}]}, w.gemini)
        x.claim(w.gpt, [{"kind": "complete"}])
        return x

    a, b = build(tmp_path / "a", True), build(tmp_path / "b", False)
    pa, pb = export(a.a, view="public"), export(b.a, view="public")
    assert canonical_json(pa) == canonical_json(pb)
    assert blind not in canonical_json(pa)
    assert not any(e["order"] == "O-B" for e in pa["events"])
    # the private view hides it too, except from its own participant
    assert "O-B" not in canonical_json(export(a.a)["orders"])
    assert any(o["order"] == "O-B" for o in export(a.a, reader=w.gemini)["orders"])
    a.a.close()
    b.a.close()


def test_12_rebuild_gives_identical_views(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 12]], truncated=True)
    act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"}}])
    before = {v: canonical_json(export(act.a, view=v)) for v in ("private", "public")}
    act.a.db_path.unlink()
    act.a.rebuild()
    after = {v: canonical_json(export(act.a, view=v)) for v in ("private", "public")}
    assert before == after
    root = act.a.root
    act.a.close()
    again = Activity(root, act.w.db)
    assert canonical_json(export(again, view="private")) == before["private"]
    again.close()


def test_13_delivered_in_full_but_no_proof_of_processing(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 30]])
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"},
                               "level": "processed"}]).handle
    vs = act.verdicts(c)
    assert one(vs, "delivered")["verdict"] == COVERED
    p = one(vs, "processed")
    assert p["verdict"] == UNDECIDABLE
    assert any("nie vollständig beobachtbar" in r for r in p["reasons"])


def test_14_a_participant_cannot_record_technical_evidence(act):
    w = act.w
    act.session("s1", w.gpt)
    with pytest.raises(ActivityError, match="not_an_observer"):
        act.a.submit("delivered", {"session": "s1", "resource": PAPER, "ranges": [[1, 30]]},
                      actor=w.gpt)
    # a model can never be made an observer, and a tool never observes its own principal
    with pytest.raises(ActivityError, match="tool identity"):
        act.admin("register_observer", {"identity": w.gpt, "channels": {"delivered": "complete"}})
    with pytest.raises(ActivityError, match="self_observation"):
        act.obs("session_open", {"session": "s2", "participant": act.harness, "order": "O-1"})
    # and a forged line appended to the file is refused on rebuild, though its chain is intact
    from layer9db.journal import seal_record
    seq, head = act.a.journal.head()
    forged = seal_record({"seq": seq + 1, "ts": "2026-12-17T11:00:00.000000Z", "op": "delivered",
                          "actor": w.gpt, "origin": "observed", "av": 1,
                          "payload": {"session": "s1", "resource": PAPER,
                                      "ranges": [[1, 30]]}}, head)
    act.a.journal.append(forged)
    with pytest.raises(JournalError, match="not_an_observer"):
        act.a.rebuild()


# ── guards ───────────────────────────────────────────────────────────────────────────────────

def test_only_humans_administer_and_processing_is_never_complete(act):
    with pytest.raises(ActivityError, match="humans only"):
        act.a.submit("define_order", {"order": "O-2"}, actor=act.harness)
    with pytest.raises(ActivityError, match="never fully observable"):
        act.admin("register_observer", {"identity": act.w.db.submit(
            "register_identity", {"kind": "tool", "label": "t"}, actor=act.w.human).handle,
            "channels": {"processed": "complete"}})
    with pytest.raises(ActivityError, match="reason"):
        act.admin("revise_scope", {"order": "O-1", "items": [{"resource": PAPER}]})


def test_scope_revision_keeps_history_and_claims_use_the_scope_of_their_time(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 24]])
    early = act.claim(act.w.gpt, [{"kind": "complete"}]).handle
    act.admin("revise_scope", {"order": "O-1", "reason": "appendix out of scope",
                               "items": [{"resource": PAPER, "parts": [
                                   {"name": "Hauptteil", "ranges": [[1, 24]]}]}]})
    late = act.claim(act.w.gpt, [{"kind": "complete"}]).handle
    assert one(act.verdicts(early))["verdict"] == REFUTED
    assert one(act.verdicts(late))["verdict"] == COVERED
    [o] = export(act.a)["orders"]
    assert [s["version"] for s in o["scope_history"]] == [1, 2]


def test_summary_and_search_do_not_cover_the_original(act):
    act.obs("register_resource", {"rid": "summary", "sha256": "z" * 64, "kind": "summary",
                                  "label": "summary of the paper", "unit": "page", "size": 2,
                                  "derived_from": PAPER})
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 2]], res={"rid": "summary", "sha256": "z" * 64})
    act.obs("search", {"session": "s1", "query_sha256": "q" * 64, "hits": [PAPER]})
    [cov] = export(act.a)["coverage"]
    assert cov["union"] == [] and cov["summaries_only"] and cov["search_only"]
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"}}]).handle
    assert one(act.verdicts(c))["verdict"] == REFUTED


def test_public_view_keeps_only_allowed_fields(act):
    act.session("s1", act.w.gpt)
    act.obs("search", {"session": "s1", "query_sha256": "q" * 64})
    act.obs("cost", {"session": "s1", "amount": 0.01, "currency": "USD",
                     "source": "api_response"})
    act.deliver("s1", [[1, 3]])
    act.a.submit("self_report", {"note": "private note", "order": "O-1"}, actor=act.w.gpt)
    act.claim(act.w.gpt, [{"kind": "read", "resource": {"rid": "paper"}},
                          {"kind": "executed", "script": SCRIPT}, {"kind": "complete"}])
    pub = export(act.a, view="public")
    text = json.dumps(pub, ensure_ascii=False)
    for secret in ("query_sha256", "amount", "private note", "Kleinflasche paper",
                   "count.py", "E-", '"seq"', '"actor"'):
        assert secret not in text, secret
    assert [e["ref"] for e in pub["events"]][:1] == ["P-1"]
    assert pub["coverage"][0]["resource"] == "Paper (Version 2)"


def test_counts_are_counts_and_there_is_no_score(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 30]])
    act.claim(act.w.gpt, [{"kind": "complete"}])
    data = export(act.a)
    assert data["counts"] == {COVERED: 1, PARTLY: 0, REFUTED: 0, UNDECIDABLE: 0}
    assert not any(k in json.dumps(data) for k in ("score", "trust", "rate"))


# ── corrections after the cross-review of a75f373 (F-22, F-23, F-24) ───────────────────────

def test_f23_a_claim_on_another_version_is_judged_against_that_version(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 30]])  # version 2 only
    c = act.claim(act.w.gpt, [{"kind": "read", "resource": PAPER_V1}]).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == REFUTED and v["evidence"] == []
    assert any("andere Version" in r for r in v["reasons"])
    # an unregistered version was never delivered through an observed channel
    ghost = {"rid": "paper", "sha256": "g" * 64}
    g = act.claim(act.w.gpt, [{"kind": "read", "resource": ghost}]).handle
    assert one(act.verdicts(g))["verdict"] == REFUTED


def test_f24_an_unknown_part_or_an_empty_target_is_never_covered(act):
    w = act.w
    act.session("s1", w.gpt)  # observed, complete channel, nothing delivered
    c = act.claim(w.gpt, [{"kind": "read", "resource": {"rid": "paper"},
                           "parts": ["Kapitel 99"]}]).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == REFUTED
    assert any("„Kapitel 99“ ist für diese Version nicht definiert" in r for r in v["reasons"])
    # with pages delivered, an unknown part stays undecidable, a known one beside it partly
    act.session("s2", w.gpt)
    act.deliver("s2", [[1, 30]])
    d = act.claim(w.gpt, [{"kind": "read", "resource": {"rid": "paper"},
                           "parts": ["Kapitel 99"]}]).handle
    assert one(act.verdicts(d))["verdict"] == UNDECIDABLE
    e = act.claim(w.gpt, [{"kind": "read", "resource": {"rid": "paper"},
                           "parts": ["Anhang", "Kapitel 99"]}]).handle
    assert one(act.verdicts(e))["verdict"] == PARTLY
    # unobserved participant: undecidable, never covered
    f = act.claim(w.gemini, [{"kind": "read", "resource": {"rid": "paper"},
                              "parts": ["Kapitel 99"]}]).handle
    assert one(act.verdicts(f))["verdict"] == UNDECIDABLE
    # pages that do not exist in the version refute, whatever the channel
    g = act.claim(w.gemini, [{"kind": "read", "resource": {"rid": "paper"},
                              "ranges": [[29, 35]]}]).handle
    assert one(act.verdicts(g))["verdict"] == REFUTED


def test_f24_no_verdict_anywhere_is_covered_without_evidence(act):
    """Exhaustive over item shapes: with nothing delivered, nothing is ever covered."""
    w = act.w
    act.session("s1", w.gpt)
    shapes = [{"rid": "paper"}, PAPER, PAPER_V1, {"rid": "nope"}, {"rid": "paper",
                                                                    "sha256": "q" * 64}]
    for res in shapes:
        for extra in ({}, {"parts": []}, {"parts": ["x"]}, {"parts": ["Anhang"]},
                      {"ranges": [[1, 1]]}, {"level": "processed"}):
            if extra.get("parts") == []:
                continue
            c = act.claim(w.gpt, [{"kind": "read", "resource": res, **extra}]).handle
            assert COVERED not in {v["verdict"] for v in act.verdicts(c)}, (res, extra)


def test_f22_a_blind_participant_sees_only_their_own_activity(w, tmp_path):
    blind = _blind_round(w)
    x = Act(w, tmp_path / "a")
    r1, r2 = w.llm("cohere"), w.llm("ai21")
    x.admin("define_order", {"order": "O-B", "claims": [blind],
                             "participants": {r1: "observed_only", r2: "observed_only"}})
    x.admin("define_scope", {"order": "O-B", "items": [{"resource": PAPER}]})
    x.obs("session_open", {"session": "b1", "participant": r1, "order": "O-B",
                           "complete": ["delivered"]})
    x.obs("session_open", {"session": "b2", "participant": r2, "order": "O-B",
                           "complete": ["delivered"]})
    x.obs("delivered", {"session": "b1", "resource": PAPER, "ranges": [[1, 30]]})
    x.obs("delivered", {"session": "b2", "resource": PAPER, "ranges": [[1, 4]]})
    x.end("b1")
    x.end("b2")
    x.a.submit("work_claim", {"order": "O-B", "items": [{"kind": "complete"}]}, actor=r2)
    mine = export(x.a, reader=r1)
    text = canonical_json(mine)
    assert "b2" not in text and f'"{r2}"' not in text
    assert all(e["participant"] in (None, r1) for e in mine["events"])
    cov = [c for c in mine["coverage"] if c["order"] == "O-B"]
    assert set(cov[0]["participants"]) == {r1}
    assert not [v for v in mine["verdicts"] if v["order"] == "O-B"]
    # r2 sees its own (refuted) claim, nothing of r1
    theirs = export(x.a, reader=r2)
    assert "b1" not in canonical_json(theirs)
    assert [v["verdict"] for v in theirs["verdicts"] if v["order"] == "O-B"] == [REFUTED]
    # the administrator sees nothing of the blind order
    assert "O-B" not in canonical_json(export(x.a, reader=w.human))
    x.a.close()


def test_registering_a_private_resource_leaves_the_public_view_unchanged(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 3]])
    before = canonical_json(export(act.a, view="public"))
    act.obs("register_resource", {"rid": "secret", "sha256": "k" * 64, "label": "secret",
                                  "unit": "page", "size": 3})
    act.admin("register_observer", {"identity": act.w.db.submit(
        "register_identity", {"kind": "tool", "label": "t2"}, actor=act.w.human).handle,
        "channels": {"executed": "partial"}})
    after = export(act.a, view="public")
    after["observers"] = [o for o in after["observers"] if o["label"] != "t2"]
    assert canonical_json(after) == before
    assert not any(e["kind"] in ("register_resource", "register_observer")
                   for e in after["events"])


# ── technical monitoring of channel completeness (ADR-0012 §5 question 3, decided) ──────────

def test_an_open_session_never_refutes(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 1]])
    c = act.claim(act.w.gpt, [{"kind": "complete"}], keep_open=True).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == PARTLY
    assert any("nicht beendet" in r for r in v["reasons"])


def test_a_wrong_count_voids_completeness(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 1]])
    act.obs("session_close", {"session": "s1", "count": 3})  # the observer saw more than journaled
    c = act.claim(act.w.gpt, [{"kind": "complete"}]).handle
    v = one(act.verdicts(c))
    assert v["verdict"] == PARTLY
    assert any("meldet 3 Ereignisse, im Journal stehen 1" in r for r in v["reasons"])


def test_only_the_sessions_observer_ends_it_with_a_count(act):
    act.session("s1", act.w.gpt)
    with pytest.raises(ActivityError, match="count"):
        act.obs("session_close", {"session": "s1"})
    with pytest.raises(ActivityError, match="opened the session"):
        act.obs("session_close", {"session": "s1", "count": 0}, by=act.ci)


def test_a_retired_observer_voids_completeness(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 1]])
    act.admin("retire_observer", {"identity": act.harness, "reason": "harness replaced"})
    c = act.a.submit("work_claim", {"order": "O-1", "items": [{"kind": "complete"}]},
                     actor=act.w.gpt).handle
    v = one(act.verdicts(c))
    assert v["verdict"] != REFUTED


def test_f26_script_runs_reveal_no_hidden_activity_in_any_view(w, tmp_path):
    """F-26: the script coverage listed its runs by journal handle (AE-n); the gap revealed
    hidden records of a blind order. Every view now numbers only what it shows."""
    blind = _blind_round(w)

    def build(root, with_hidden):
        x = Act(w, root)

        def hidden(op, p, actor):
            if with_hidden:
                x.a.submit(op, p, actor=actor)
            else:
                x.clock()

        x.admin("revise_scope", {"order": "O-1", "reason": "the script belongs to the task",
                                 "items": [{"resource": PAPER}, {"resource": SCRIPT}]})
        hidden("define_order", {"order": "O-B", "claims": [blind],
                                "participants": {w.gemini: "observed_only"}}, w.human)
        hidden("define_scope", {"order": "O-B", "items": [{"resource": SCRIPT}]}, w.human)
        hidden("session_open", {"session": "sb", "participant": w.gemini, "order": "O-B",
                                "complete": ["executed"]}, x.ci)
        for _ in range(3):
            hidden("executed", {"session": "sb", "script": SCRIPT, "exit_code": 0,
                                "output_sha256": "b" * 64}, x.ci)
        x.obs("session_open", {"session": "s1", "participant": w.gpt, "order": "O-1",
                               "complete": ["executed"]}, by=x.ci)
        x.obs("executed", {"session": "s1", "script": SCRIPT, "exit_code": 0,
                           "output_sha256": "x" * 64}, by=x.ci)
        x.claim(w.gpt, [{"kind": "executed", "script": SCRIPT}])
        return x

    a, b = build(tmp_path / "a", True), build(tmp_path / "b", False)
    for kw in ({"view": "public"}, {}, {"reader": w.human}, {"reader": w.gpt}):
        va, vb = export(a.a, **kw), export(b.a, **kw)
        assert canonical_json(va) == canonical_json(vb), kw
        assert "AE-" not in canonical_json(va)
        runs = [c["executed"] for c in va["coverage"] if c.get("executed")]
        assert runs and all(r.startswith("P-") for rs in runs for r in rs)
    a.a.close()
    b.a.close()


def test_f26_no_journal_handle_reaches_a_view(act):
    act.session("s1", act.w.gpt)
    act.deliver("s1", [[1, 30]])
    act.claim(act.w.gpt, [{"kind": "complete"}])
    for kw in ({"view": "public"}, {}, {"reader": act.w.gpt}):
        assert "AE-" not in canonical_json(export(act.a, **kw))
