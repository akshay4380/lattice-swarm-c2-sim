"""Append-only JSONL decision logging and replay exports."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path


class DecisionLog:
    """Append-only JSON Lines decision audit."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: Mapping[str, object]) -> dict[str, object]:
        """Append one timestamped decision record."""
        entry = dict(record)
        entry.setdefault(
            "timestamp",
            datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        )
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry

    def read(self) -> list[dict[str, object]]:
        """Read every JSONL record."""
        if not self.path.exists():
            return []
        records: list[dict[str, object]] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    records.append(json.loads(line))
        return records

    def export_replay(self, destination: str | Path) -> Path:
        """Export the current audit stream as a compact replay JSON."""
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps({"decisions": self.read()}, sort_keys=True),
            encoding="utf-8",
        )
        return destination
