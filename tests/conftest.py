from __future__ import annotations

import itertools

import pytest

from layer9db import Layer9


def make_clock():
    counter = itertools.count(1)
    return lambda: f"2026-12-16T10:00:00.{next(counter):06d}Z"


class World:
    """Synthetic world: human I-1, LLMs I-2 claude (anthropic), I-3 gpt (openai),
    I-4 gemini (google), and a second human I-5 (a reviewer, not the administrator)."""

    def __init__(self, root):
        self.root = root
        self.db = Layer9(root, clock=make_clock())
        self.human = self.db.submit(
            "register_identity", {"kind": "human", "label": "hstre"}, actor=None
        ).handle
        self.claude = self.db.submit(
            "register_identity",
            {"kind": "llm", "label": "claude @ claude.ai", "model_family": "anthropic",
             "declared_model": "claude-opus-5-5"},
            actor=self.human,
        ).handle
        self.gpt = self.db.submit(
            "register_identity",
            {"kind": "llm", "label": "gpt @ chatgpt", "model_family": "openai",
             "declared_model": "gpt-x"},
            actor=self.human,
        ).handle
        self.gemini = self.db.submit(
            "register_identity",
            {"kind": "llm", "label": "gemini @ app", "model_family": "google",
             "declared_model": "gemini-x"},
            actor=self.human,
        ).handle
        self.expert = self.db.submit(
            "register_identity", {"kind": "human", "label": "reviewer-b"}, actor=self.human
        ).handle

    def llm(self, family, label=None):
        """Register a fresh LLM identity of ``family`` (a reviewer without prior involvement)."""
        n = self.db.conn.execute("SELECT COUNT(*) FROM identities").fetchone()[0] + 1
        return self.db.submit(
            "register_identity",
            {"kind": "llm", "label": label or f"{family} reviewer #{n}", "model_family": family,
             "declared_model": f"{family}-synthetic"},
            actor=self.human,
        ).handle

    def op(self, op, payload=None, *, via=()):
        return self.db.submit(op, payload or {}, actor=self.human, via=via)

    def open(self, claim, reviewers, **config):
        """Open a round with a binding configuration (ADR-0002 §2)."""
        return self.op("open_review", {"target": claim, "reviewers": list(reviewers), **config})

    def review(self, rnd, who, verdict="support", *, stage="initial", **body):
        """Submit a review authored by ``who`` (an LLM is relayed by the human).

        Defaults model a *complete* synthetic review: a non-bare rationale, a documented own
        derivation (steps unique per reviewer) and an independence statement."""
        via = [] if who in (self.human, self.expert) else [who]
        actor = who if who in (self.human, self.expert) else self.human
        payload = {"round": rnd, "stage": stage, "verdict": verdict, **body}
        if stage == "initial":
            payload.setdefault("packet_hash", self.packet_hash(rnd))
            payload.setdefault("derivation", {"kind": "own", "steps": [
                f"{who}: synthetic step 1, restate the premises",
                f"{who}: synthetic step 2, derive the statement from them"]})
            payload.setdefault("rationale", f"{who} derives it independently from the premises")
            payload.setdefault("independence_statement",
                               "synthetic: fresh context, only the packet was shown")
        return self.db.submit("submit_review", payload, actor=actor, via=via)

    def packet_hash(self, rnd):
        return self.db.conn.execute(
            "SELECT packet_hash FROM rounds WHERE handle=?", (rnd,)).fetchone()[0]

    def latest(self, rnd, reviewer):
        return self.db.conn.execute(
            "SELECT handle FROM reviews WHERE round=? AND reviewer=? ORDER BY seq DESC LIMIT 1",
            (rnd, reviewer)).fetchone()[0]

    def cross_examination(self, rnd, reviewer, finding="holds"):
        others = [r[0] for r in self.db.conn.execute(
            "SELECT handle FROM reviews WHERE round=? AND stage='initial' AND reviewer!=? "
            "ORDER BY seq", (rnd, reviewer))]
        return {
            "examined": [{"review": v, "finding": finding,
                          "note": f"{reviewer} re-traced the steps of {v}"} for v in others],
            "weaknesses_sought": ["synthetic: checked the use of each premise"],
            "counterarguments_considered": ["synthetic: tried the boundary case"],
            "common_failure_modes": ["synthetic: same misreading of the scope by all"],
            "remaining_objections": [],
            "verdict_reason": "synthetic: no error found in own or others' derivations",
        }

    def revise(self, rnd, reviewer, verdict="support", **body):
        body.setdefault("rationale",
                        self.db.conn.execute(
                            "SELECT json_extract(body_json, '$.rationale') FROM reviews "
                            "WHERE handle=?", (self.latest(rnd, reviewer),)).fetchone()[0])
        if "cross_examination" not in body:
            body["cross_examination"] = self.cross_examination(rnd, reviewer)
        elif body["cross_examination"] is None:
            del body["cross_examination"]
        return self.review(rnd, reviewer, verdict, stage="revision",
                           revises=self.latest(rnd, reviewer), **body)

    def status(self, handle):
        return self.db.conn.execute(
            "SELECT epistemic_status FROM nodes WHERE handle=?", (handle,)).fetchone()[0]

    def flags(self, handle):
        from layer9db import query
        return set(query.get(self.db.conn, handle)["flags"])

    def assumption(self, text="the surface is closed"):
        return self.op("create", {"type": "assumption", "statement": text}).handle

    def claim(self, statement="the model has no inside", *, via=(), **fields):
        payload = {"statement": statement, "category": "MODEL", "modality": "hypothesis",
                   **fields}
        return self.op("claim", payload, via=via)


@pytest.fixture
def w(tmp_path):
    world = World(tmp_path / "l9")
    yield world
    world.db.close()


def run_round(w, claim, reviews, *, revisions=None, close=True):
    """Open a round, submit initial reviews {reviewer: kwargs}, disclose, revise, close.

    ``revisions`` maps reviewer → kwargs for its revision; reviewers without an entry revise
    with an unchanged verdict (the anti-Delphi phase also runs when everyone agrees)."""
    rnd = w.open(claim, list(reviews)).handle
    verdicts = {}
    for reviewer, kw in reviews.items():
        kw = dict(kw)
        verdicts[reviewer] = kw.pop("verdict", "support")
        w.review(rnd, reviewer, verdicts[reviewer], **kw)
    w.op("advance_review", {"round": rnd, "to": "anti_delphi"})
    revisions = revisions or {}
    for reviewer in reviews:
        kw = dict(revisions.get(reviewer, {}))
        w.revise(rnd, reviewer, kw.pop("verdict", verdicts[reviewer]), **kw)
    if close:
        w.op("advance_review", {"round": rnd, "to": "closed"})
    return rnd
