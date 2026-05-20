"""Append-only JSONL writer with URL-level deduplication."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

import orjson

from finnews.schema import NormalizedNews

log = logging.getLogger(__name__)


class JsonlStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._seen: set[str] = self._load_seen_ids()

    def _load_seen_ids(self) -> set[str]:
        if not self.path.exists():
            return set()
        seen: set[str] = set()
        with self.path.open("rb") as f:
            for line in f:
                try:
                    seen.add(orjson.loads(line)["id"])
                except (KeyError, orjson.JSONDecodeError):
                    continue
        return seen

    def write_many(self, items: Iterable[NormalizedNews]) -> int:
        """Append items not already in the file. Returns number written."""
        written = 0
        with self.path.open("ab") as f:
            for item in items:
                if item.id in self._seen:
                    continue
                f.write(
                    orjson.dumps(
                        item.model_dump(mode="json"),
                        option=orjson.OPT_APPEND_NEWLINE,
                    )
                )
                self._seen.add(item.id)
                written += 1
        log.info("Wrote %d new items to %s (skipped %d dupes)", written, self.path, len(self._seen) - written)
        return written
