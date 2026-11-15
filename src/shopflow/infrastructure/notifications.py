"""Infrastructure: канали сповіщень (sandbox-реалізації складають повідомлення у outbox)."""
from __future__ import annotations

from typing import List, Tuple


class EmailSender:
    def __init__(self, sender: str = "no-reply@shopflow.local") -> None:
        self._sender = sender
        self._outbox: List[Tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        self._outbox.append((to, subject, f"From: {self._sender}\n\n{body}"))

    def sent(self) -> List[Tuple[str, str, str]]:
        return list(self._outbox)


class SmsSender:
    def __init__(self, max_length: int = 160) -> None:
        self._max_length = max_length
        self._outbox: List[Tuple[str, str]] = []

    def send(self, phone: str, text: str) -> None:
        self._outbox.append((phone, text[: self._max_length]))

    def sent(self) -> List[Tuple[str, str]]:
        return list(self._outbox)
