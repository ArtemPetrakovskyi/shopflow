"""Core Domain: обробка замовлень ShopFlow.

ЛР8 (baseline): OrderProcessor — клас-мутант (God Object). Він одночасно
рахує ціни, ПДВ, доставку та валюту, перевіряє і резервує склад, списує
кошти, викликає антифрод, надсилає e-mail/SMS, рендерить рахунки, формує
звіти та веде аудит, причому САМ створює всі конкретні залежності.
"""
from __future__ import annotations

import sqlite3
from dataclasses import replace
from decimal import Decimal
from typing import Iterable, List, Optional, Sequence, Tuple

from shopflow.domain.errors import OutOfStockError, PaymentDeclinedError
from shopflow.dto.order_dto import CustomerDTO, OrderDTO, OrderLineDTO
from shopflow.infrastructure.audit_log import AuditLogger
from shopflow.infrastructure.notifications import EmailSender, SmsSender
from shopflow.infrastructure.payment_gateway import CardPaymentGateway, PaymentResult
from shopflow.infrastructure.persistence import (CustomerRepository, InventoryRepository,
                                                 SqliteOrderRepository)
from shopflow.reporting.exporters import SalesCsvReportExporter
from shopflow.services.fraud import FraudChecker
from shopflow.services.invoice import InvoiceRenderer
from shopflow.services.pricing import CurrencyConverter, DiscountEngine, TaxCalculator
from shopflow.services.shipping import ShippingRateService
from shopflow.utils.money import money

FREE_SHIPPING_EUR = Decimal("150.00")


class OrderProcessor:
    """Робить УСЕ, що стосується замовлень (антипатерн God Object)."""

    def __init__(self, conn: sqlite3.Connection, base_currency: str = "EUR") -> None:
        self.base_currency = base_currency
        self.orders = SqliteOrderRepository(conn)
        self.customers = CustomerRepository(conn)
        self.inventory = InventoryRepository(conn)
        self.gateway = CardPaymentGateway()
        self.fraud = FraudChecker()
        self.email = EmailSender()
        self.sms = SmsSender()
        self.audit_log = AuditLogger()
        self.tax = TaxCalculator()
        self.discounts = DiscountEngine()
        self.fx = CurrencyConverter()
        self.shipping = ShippingRateService()
        self.invoices = InvoiceRenderer()
        self.notifications_enabled = True
        self.last_report = ""

    # ------------------------------------------------------------------ checkout
    def place_order(self, customer_id: str, items: Iterable[Tuple[str, int]], ship_to: str,
                    currency: str = "EUR", promo_code: Optional[str] = None) -> OrderDTO:
        customer: CustomerDTO = self.customers.get(customer_id)
        order = self.quote(customer_id, items, ship_to, currency, promo_code)
        self._check_stock(order.lines)
        self._charge(order)
        self._reserve_stock(order.lines)
        order.status = "PAID"
        self.orders.save(order)
        self.send_confirmation(order, customer)
        self.audit("order.placed", order_id=order.order_id, total=order.total, currency=currency)
        return order

    def quote(self, customer_id: str, items: Iterable[Tuple[str, int]], ship_to: str,
              currency: str = "EUR", promo_code: Optional[str] = None) -> OrderDTO:
        lines = [OrderLineDTO(sku, qty, self.inventory.price_of(sku)) for sku, qty in items]
        order = OrderDTO(order_id=self.orders.next_id(), customer_id=customer_id,
                         ship_to=ship_to.upper(), lines=lines, currency=currency,
                         promo_code=promo_code)
        self._price(order)
        return order

    def _price(self, order: OrderDTO) -> None:
        order.lines = [replace(ln, unit_price=self.fx.convert(ln.unit_price, order.currency))
                       for ln in order.lines]
        order.subtotal = self.calculate_subtotal(order.lines)
        order.discount = self.apply_discount(order.subtotal, order.promo_code, order.currency)
        taxable = order.subtotal - order.discount
        order.tax = self.calculate_tax(taxable, order.ship_to)
        order.shipping = self.calculate_shipping(order.ship_to, order.lines, taxable, order.currency)
        order.total = money(taxable + order.tax + order.shipping)

    def calculate_subtotal(self, lines: Sequence[OrderLineDTO]) -> Decimal:
        return money(sum((ln.unit_price * ln.quantity for ln in lines), Decimal("0")))

    def apply_discount(self, subtotal: Decimal, promo_code: Optional[str], currency: str) -> Decimal:
        rule = self.discounts.describe(promo_code) if promo_code else None
        if rule is None:
            return Decimal("0.00")
        kind, value = rule
        if kind == "percent":
            return money(subtotal * value / 100)
        return min(self.fx.convert(value, currency), subtotal)

    def calculate_tax(self, amount: Decimal, country: str) -> Decimal:
        return self.tax.tax_for(amount, country)

    def calculate_shipping(self, country: str, lines: Sequence[OrderLineDTO],
                           order_value: Decimal, currency: str) -> Decimal:
        if order_value >= self.fx.convert(FREE_SHIPPING_EUR, currency):
            return Decimal("0.00")
        items = sum(ln.quantity for ln in lines)
        return self.fx.convert(self.shipping.rate_for(country, items), currency)

    def estimate_shipping(self, country: str, items_count: int, currency: str = "EUR") -> Decimal:
        return self.fx.convert(self.shipping.rate_for(country, items_count), currency)

    # ------------------------------------------------------------------ stock
    def _check_stock(self, lines: Sequence[OrderLineDTO]) -> None:
        for ln in lines:
            left = self.inventory.available(ln.sku)
            if left < ln.quantity:
                raise OutOfStockError(f"{ln.sku}: requested {ln.quantity}, only {left} left")

    def _reserve_stock(self, lines: Sequence[OrderLineDTO]) -> None:
        for ln in lines:
            self.inventory.take(ln.sku, ln.quantity)

    def release_stock(self, lines: Sequence[OrderLineDTO]) -> None:
        for ln in lines:
            self.inventory.put_back(ln.sku, ln.quantity)

    # ------------------------------------------------------------------ payments
    def _charge(self, order: OrderDTO) -> None:
        if self.fraud.is_suspicious(order.customer_id, self.fx.to_base(order.total, order.currency)):
            self.audit("payment.blocked", order_id=order.order_id, reason="fraud")
            raise PaymentDeclinedError(f"{order.order_id}: blocked by fraud screening")
        result: PaymentResult = self.gateway.charge(order.customer_id, order.total, order.currency)
        if not result.approved:
            self.audit("payment.declined", order_id=order.order_id, reason=result.message)
            raise PaymentDeclinedError(f"{order.order_id}: {result.message}")
        order.payment_ref = result.reference

    def refund_order(self, order_id: str) -> OrderDTO:
        order = self.orders.get(order_id)
        if order.status != "PAID":
            raise ValueError(f"{order_id} is {order.status}, only PAID orders can be refunded")
        result = self.gateway.refund(order.payment_ref, order.total)
        if not result.approved:
            raise PaymentDeclinedError(f"{order_id}: {result.message}")
        self.fraud.record_refund(order.customer_id, self.fx.to_base(order.total, order.currency))
        self.release_stock(order.lines)
        order.status = "REFUNDED"
        self.orders.save(order)
        customer = self.customers.get(order.customer_id)
        if self.notifications_enabled:
            self.email.send(customer.email, f"Order {order.order_id} refunded",
                            self.invoices.credit_note(order, customer))
            self.sms.send(customer.phone, f"ShopFlow: refund {order.total} {order.currency} "
                                          f"for {order.order_id}")
        self.audit("order.refunded", order_id=order_id, total=order.total)
        return order

    # ------------------------------------------------------------------ notifications & documents
    def send_confirmation(self, order: OrderDTO, customer: CustomerDTO) -> None:
        if not self.notifications_enabled:
            return
        self.email.send(customer.email, f"Order {order.order_id} confirmed",
                        self.invoices.render(order, customer))
        self.sms.send(customer.phone, f"ShopFlow: order {order.order_id} paid, "
                                      f"total {order.total} {order.currency}")

    def render_invoice(self, order_id: str) -> str:
        order = self.orders.get(order_id)
        return self.invoices.render(order, self.customers.get(order.customer_id))

    def disable_notifications(self) -> None:
        self.notifications_enabled = False

    # ------------------------------------------------------------------ reporting & audit
    def export_sales_report(self) -> str:
        exporter = SalesCsvReportExporter()
        exporter.add_orders(self.orders.list_by_status("PAID"))
        self.last_report = exporter.render()
        return self.last_report

    def audit(self, event: str, **details: object) -> None:
        self.audit_log.record(event, **details)

    def audit_trail(self) -> List[str]:
        return self.audit_log.entries()

    def get_order(self, order_id: str) -> OrderDTO:
        return self.orders.get(order_id)
