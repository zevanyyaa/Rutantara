"""Pelacakan progres backfill (resume) memakai tabel sumber + metadata JSON."""

from __future__ import annotations

import json
from datetime import datetime

from app.config.settings import BACKEND_DIR


class BackfillProgress:
    """Simpan progres per sumber ke file JSON agar bisa resume."""

    def __init__(self, sumber: str) -> None:
        self.sumber = sumber
        self._path = BACKEND_DIR / ".backfill" / f"{sumber}.json"
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict:
        if self._path.exists():
            try:
                return json.loads(self._path.read_text(encoding="utf-8"))
            except ValueError:
                return {}
        return {}

    def save(self, data: dict) -> None:
        self._path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    def mark_done(self, window_label: str, events: int, last_end: datetime) -> None:
        data = self.load()
        done = set(data.get("selesai", []))
        done.add(window_label)
        data["selesai"] = sorted(done)
        data["last_end"] = last_end.isoformat()
        data["total_event"] = data.get("total_event", 0) + events
        self.save(data)

    def is_done(self, window_label: str) -> bool:
        return window_label in set(self.load().get("selesai", []))

    @property
    def last_end(self) -> datetime | None:
        raw = self.load().get("last_end")
        return datetime.fromisoformat(raw) if raw else None
