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

    def op(self, op, payload=None, *, via=()):
        return self.db.submit(op, payload or {}, actor=self.human, via=via)

    def review(self, rnd, who, verdict="support", *, stage="initial", **body):
        """Submit a review authored by ``who`` (an LLM is relayed by the human)."""
        via = [] if who in (self.human, self.expert) else [who]
        actor = who if who in (self.human, self.expert) else self.human
        payload = {"round": rnd, "stage": stage, "verdict": verdict, **body}
        if stage == "initial":
            payload.setdefault("packet_hash", self.packet_hash(rnd))
            payload.setdefault("derivation", {"kind": "own"})
            payload.setdefault("rationale", f"{who} derives it independently")
        return self.db.submit("submit_review", payload, actor=actor, via=via)

    def packet_hash(self, rnd):
        return self.db.conn.execute(
            "SELECT packet_hash FROM rounds WHERE handle=?", (rnd,)).fetchone()[0]

    def latest(self, rnd, reviewer):
        return self.db.conn.execute(
            "SELECT handle FROM reviews WHERE round=? AND reviewer=? ORDER BY seq DESC LIMIT 1",
            (rnd, reviewer)).fetchone()[0]

    def revise(self, rnd, reviewer, verdict="support", **body):
        body.setdefault("rationale", f"{reviewer} derives it independently")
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
    rnd = w.op("open_review", {"target": claim}).handle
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
