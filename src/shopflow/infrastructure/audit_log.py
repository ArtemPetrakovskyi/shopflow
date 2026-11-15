"""Infrastructure: журнал аудиту бізнес-подій."""
from __future__ import annotations

from typing import List


class AuditLogger:
    def __init__(self) -> None:
        self._entries: List[str] = []

    def record(self, event: str, **details: object) -> None:
        payload = " ".join(f"{k}={v}" for k, v in sorted(details.items()))
        self._entries.append(f"{event} {payload}".strip())

    def entries(self) -> List[str]:
        return list(self._entries)
