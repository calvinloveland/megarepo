"""Content-addressed store mapping description -> derivation.

The store is what makes "same description, same code" mechanical: a
description hashes to one key, so two sections that share a description must
share a derivation. Sealing a section that disagrees with an already stored
one is a collision, not an overwrite.
"""

from __future__ import annotations

import json
from pathlib import Path

from slop.model import SlopError, desc_key


class CollisionError(SlopError):
    """Two different derivations claimed the same description."""

    def __init__(
        self,
        key: str,
        lang: str,
        level: int,
        description: str,
        existing: str,
        incoming: str,
        sources: list[str],
        new_source: str,
    ) -> None:
        self.key = key
        self.existing = existing
        self.incoming = incoming
        known = ", ".join(sources) or "unknown"
        super().__init__(
            f"description collision at {new_source} "
            f"(level {level}, {lang})\n"
            f"  description: {description!r}\n"
            f"  already implemented at: {known}\n"
            f"  same description, different derivation; "
            f"pick one wording or one implementation"
        )


class DerivationStore:
    """Filesystem store: one small JSON file per description."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def path_for(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def get(self, lang: str, level: int, description: str) -> dict | None:
        key = desc_key(lang, level, description)
        path = self.path_for(key)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def put(
        self,
        lang: str,
        level: int,
        description: str,
        derivation: str,
        source: str,
    ) -> str:
        """Record a derivation. Returns 'created' or 'reused'."""
        key = desc_key(lang, level, description)
        path = self.path_for(key)
        if path.exists():
            entry = json.loads(path.read_text(encoding="utf-8"))
            if entry["derivation"] != derivation:
                raise CollisionError(
                    key=key,
                    lang=lang,
                    level=level,
                    description=description,
                    existing=entry["derivation"],
                    incoming=derivation,
                    sources=entry.get("sources", []),
                    new_source=source,
                )
            if source not in entry.get("sources", []):
                entry.setdefault("sources", []).append(source)
                path.write_text(json.dumps(entry, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            return "reused"
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "lang": lang,
            "level": level,
            "description": description,
            "derivation": derivation,
            "sources": [source],
        }
        path.write_text(json.dumps(entry, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return "created"

    def entries(self) -> list[dict]:
        return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(self.root.glob("*/*.json"))]
