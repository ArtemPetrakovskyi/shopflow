"""Core Domain: тонкий координатор сценаріїв «оформити» та «повернути» замовлення.

Не створює жодної залежності сам — усі 6 співпрацівників приходять через конструктор
як абстрактні контракти з domain/contracts.py (DIP / DI). Обґрунтування: docs/architecture/adr/0002.
"""
from __future__ import annotations

from shopflow.domain.contracts import (AuditTrail, OrderNotifier, OrderRepository, PaymentProcessor,
                                       PriceCalculator, StockReservation)
from shopflow.dto.order_dto import OrderDTO


class CheckoutService:
    def __init__(self, pricing: PriceCalculator, stock: StockReservation, payments: PaymentProcessor,
                 orders: OrderRepository, notifier: OrderNotifier, audit: AuditTrail) -> None:
        self._pricing = pricing
        self._stock = stock
        self._payments = payments
        self._orders = orders
        self._notifier = notifier
        self._audit = audit

    def place_order(self, draft: OrderDTO) -> OrderDTO:
        order = self._pricing.price(draft)
        self._stock.check(order)
        order = self._payments.charge(order)
        self._stock.reserve(order)
        order.status = "PAID"
        self._orders.save(order)
        self._notifier.order_placed(order)
        self._audit.record("order.placed", order_id=order.order_id, total=order.total, currency=order.currency)
        return order

    def refund_order(self, order_id: str) -> OrderDTO:
        order = self._orders.get(order_id)
        if order.status != "PAID":
            raise ValueError(f"{order_id} is {order.status}, only PAID orders can be refunded")
        order = self._payments.refund(order)
        self._stock.release(order)
        order.status = "REFUNDED"
        self._orders.save(order)
        self._notifier.order_refunded(order)
        self._audit.record("order.refunded", order_id=order_id, total=order.total)
        return order
