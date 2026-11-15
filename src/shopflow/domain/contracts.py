"""Абстрактні контракти (PEP 544 typing.Protocol) — точки інверсії залежностей.

Доменні сервіси залежать ЛИШЕ від цих протоколів. Конкретні класи інфраструктури
(TaxCalculator, CardPaymentGateway, EmailSender, SqliteOrderRepository, ...)
задовольняють їх структурно, тобто без успадкування й без змін у своєму коді;
зв'язування «контракт -> реалізація» відбувається в composition root (bootstrap.py).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional, Protocol, Tuple

from shopflow.dto.order_dto import CustomerDTO, OrderDTO


# ----------------------------------------------------------------- порти сценарію оформлення
class PriceCalculator(Protocol):
    def price(self, order: OrderDTO) -> OrderDTO: ...


class StockReservation(Protocol):
    def check(self, order: OrderDTO) -> None: ...

    def reserve(self, order: OrderDTO) -> None: ...

    def release(self, order: OrderDTO) -> None: ...


class PaymentProcessor(Protocol):
    def charge(self, order: OrderDTO) -> OrderDTO: ...

    def refund(self, order: OrderDTO) -> OrderDTO: ...


class OrderNotifier(Protocol):
    def order_placed(self, order: OrderDTO) -> None: ...

    def order_refunded(self, order: OrderDTO) -> None: ...


class OrderRepository(Protocol):
    def save(self, order: OrderDTO) -> None: ...

    def get(self, order_id: str) -> OrderDTO: ...


class AuditTrail(Protocol):
    def record(self, event: str, **details: object) -> None: ...


# ----------------------------------------------------------------- порти інфраструктури
class TaxPolicy(Protocol):
    def tax_for(self, amount: Decimal, country: str) -> Decimal: ...


class DiscountPolicy(Protocol):
    def describe(self, promo_code: str) -> Optional[Tuple[str, Decimal]]: ...


class ShippingPolicy(Protocol):
    def rate_for(self, country: str, items_count: int) -> Decimal: ...


class CurrencyRates(Protocol):
    def convert(self, amount: Decimal, source: str, target: str) -> Decimal: ...

    def to_base(self, amount: Decimal, currency: str) -> Decimal: ...


class StockStore(Protocol):
    def available(self, sku: str) -> int: ...

    def take(self, sku: str, qty: int) -> None: ...

    def put_back(self, sku: str, qty: int) -> None: ...


class GatewayReply(Protocol):
    @property
    def approved(self) -> bool: ...

    @property
    def reference(self) -> str: ...

    @property
    def message(self) -> str: ...


class PaymentGateway(Protocol):
    def charge(self, customer_id: str, amount: Decimal, currency: str) -> GatewayReply: ...

    def refund(self, reference: str, amount: Decimal) -> GatewayReply: ...


class FraudScreening(Protocol):
    def is_suspicious(self, customer_id: str, amount_eur: Decimal) -> bool: ...

    def record_refund(self, customer_id: str, amount_eur: Decimal) -> None: ...


class CustomerDirectory(Protocol):
    def get(self, customer_id: str) -> CustomerDTO: ...


class EmailChannel(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


class SmsChannel(Protocol):
    def send(self, phone: str, text: str) -> None: ...


class InvoiceFormatter(Protocol):
    def render(self, order: OrderDTO, customer: CustomerDTO) -> str: ...

    def credit_note(self, order: OrderDTO, customer: CustomerDTO) -> str: ...
