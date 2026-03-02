"""Digest state management for deduplication."""

import json
from pathlib import Path


class DigestState:
    def __init__(self, config_dir: Path):
        self._path = config_dir / "digest-state.json"
        self._data = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            return json.loads(self._path.read_text(encoding="utf-8"))
        return {"processed": {}}

    def _save(self):
        self._path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def is_processed(self, key: str) -> bool:
        return key in self._data["processed"]

    def mark_processed(self, key: str, info: str = ""):
        from datetime import datetime, timezone

        self._data["processed"][key] = {
            "at": datetime.now(timezone.utc).isoformat(),
            "info": info,
        }
        self._save()
