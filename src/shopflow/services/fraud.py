"""Сторонній антифрод-сервіс (ліміти в базовій валюті EUR)."""
from __future__ import annotations

from decimal import Decimal
from typing import Dict, Iterable


class FraudChecker:
    def __init__(self, limit: str = "3000", blocked: Iterable[str] = ("C-666",), max_refunds: int = 3) -> None:
        self._limit = Decimal(limit)
        self._blocked = set(blocked)
        self._max_refunds = max_refunds
        self._refunds: Dict[str, int] = {}

    def is_suspicious(self, customer_id: str, amount_eur: Decimal) -> bool:
        too_many_refunds = self._refunds.get(customer_id, 0) >= self._max_refunds
        return customer_id in self._blocked or amount_eur > self._limit or too_many_refunds

    def record_refund(self, customer_id: str, amount_eur: Decimal) -> None:
        if amount_eur > 0:
            self._refunds[customer_id] = self._refunds.get(customer_id, 0) + 1
