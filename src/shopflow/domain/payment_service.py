"""Бізнес-задача №3: оплата та повернення коштів з антифрод-перевіркою."""
from __future__ import annotations

from dataclasses import replace

from shopflow.domain.contracts import AuditTrail, CurrencyRates, FraudScreening, PaymentGateway
from shopflow.domain.errors import PaymentDeclinedError
from shopflow.dto.order_dto import OrderDTO


class PaymentService:
    """Реалізує контракт PaymentProcessor."""

    def __init__(self, gateway: PaymentGateway, fraud: FraudScreening,
                 rates: CurrencyRates, audit: AuditTrail) -> None:
        self._gateway = gateway
        self._fraud = fraud
        self._rates = rates
        self._audit = audit

    def charge(self, order: OrderDTO) -> OrderDTO:
        if self._fraud.is_suspicious(order.customer_id, self._rates.to_base(order.total, order.currency)):
            self._audit.record("payment.blocked", order_id=order.order_id, reason="fraud")
            raise PaymentDeclinedError(f"{order.order_id}: blocked by fraud screening")
        reply = self._gateway.charge(order.customer_id, order.total, order.currency)
        if not reply.approved:
            self._audit.record("payment.declined", order_id=order.order_id, reason=reply.message)
            raise PaymentDeclinedError(f"{order.order_id}: {reply.message}")
        return replace(order, payment_ref=reply.reference)

    def refund(self, order: OrderDTO) -> OrderDTO:
        reply = self._gateway.refund(order.payment_ref, order.total)
        if not reply.approved:
            self._audit.record("payment.declined", order_id=order.order_id, reason=reply.message)
            raise PaymentDeclinedError(f"{order.order_id}: {reply.message}")
        self._fraud.record_refund(order.customer_id, self._rates.to_base(order.total, order.currency))
        return order
