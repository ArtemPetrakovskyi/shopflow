"""Infrastructure: шлюз еквайрингу (sandbox-банк)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict


@dataclass(frozen=True)
class PaymentResult:
    approved: bool
    reference: str
    message: str = ""


class CardPaymentGateway:
    def __init__(self, decline_above: str = "250000") -> None:
        self._decline_above = Decimal(decline_above)
        self._ledger: Dict[str, Decimal] = {}

    def charge(self, customer_id: str, amount: Decimal, currency: str) -> PaymentResult:
        if amount > self._decline_above:
            return PaymentResult(False, "", f"card limit exceeded for {customer_id} ({currency})")
        reference = f"PAY-{len(self._ledger) + 1:05d}"
        self._ledger[reference] = amount
        return PaymentResult(True, reference, "approved")

    def refund(self, reference: str, amount: Decimal) -> PaymentResult:
        if self._ledger.get(reference, Decimal("0")) < amount:
            return PaymentResult(False, reference, "nothing to refund")
        self._ledger[reference] -= amount
        return PaymentResult(True, f"RF-{reference}", "refunded")
