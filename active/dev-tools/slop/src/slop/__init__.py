"""slop: descriptions are the source, code is a derivation."""

from slop.model import Document, SlopError, load, parse
from slop.store import CollisionError, DerivationStore

__all__ = [
    "CollisionError",
    "DerivationStore",
    "Document",
    "SlopError",
    "load",
    "parse",
]
