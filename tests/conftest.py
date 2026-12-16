from __future__ import annotations

import itertools

import pytest

from layer9db import Layer9


def make_clock():
    counter = itertools.count(1)
    return lambda: f"2026-12-16T10:00:00.{next(counter):06d}Z"


class World:
    """A Layer9 instance with one human (I-1) and two LLM identities (I-2 claude, I-3 gpt)."""

    def __init__(self, root):
        self.root = root
        self.db = Layer9(root, clock=make_clock())
        self.human = self.db.submit(
            "register_identity", {"kind": "human", "label": "hstre"}, actor=None
        ).handle
        self.claude = self.db.submit(
            "register_identity",
            {"kind": "llm", "label": "claude @ claude.ai", "model_family": "anthropic-claude",
             "declared_model": "claude-opus-5-5"},
            actor=self.human,
        ).handle
        self.gpt = self.db.submit(
            "register_identity",
            {"kind": "llm", "label": "gpt @ chatgpt", "model_family": "openai-gpt",
             "declared_model": "gpt-x"},
            actor=self.human,
        ).handle

    def op(self, op, payload=None, *, via=()):
        return self.db.submit(op, payload or {}, actor=self.human, via=via)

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
