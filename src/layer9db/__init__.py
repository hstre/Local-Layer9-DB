"""Local Layer-9 DB: a claim-native epistemic store for LLM-driven research.

Write path: :class:`Layer9.submit` (journal → SQLite). Read path: :mod:`layer9db.query`.
"""

from .engine import Layer9, OpError, Result
from .journal import JournalError

__all__ = ["Layer9", "OpError", "Result", "JournalError"]
__version__ = "0.1.0"
