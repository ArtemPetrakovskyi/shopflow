"""Composition root + фасад застосунку (стабільний API для тестів і демо).

ЛР8 (PASS): єдине місце, яке знає конкретні класи. Тут контракти з domain/contracts.py
зв'язуються з реалізаціями інфраструктури через впровадження залежностей у конструктори.
"""
from __future__ import annotations

import sqlite3
from decimal import Decimal
from types import SimpleNamespace
from typing import Iterable, List, Optional, Tuple

from shopflow.domain.checkout_service import CheckoutService
from shopflow.domain.inventory_service import InventoryService
from shopflow.domain.notification_service import NotificationService
from shopflow.domain.payment_service import PaymentService
from shopflow.domain.pricing_service import PricingService, estimate_shipping
from shopflow.dto.order_dto import CustomerDTO, OrderDTO, OrderLineDTO
from shopflow.infrastructure.audit_log import AuditLogger
from shopflow.infrastructure.notifications import EmailSender, SmsSender
from shopflow.infrastructure.payment_gateway import CardPaymentGateway
from shopflow.infrastructure.persistence import (CustomerRepository, InventoryRepository,
                                                 SqliteOrderRepository, open_database)
from shopflow.reporting.sales_report import SalesLedger, SalesReportExporter
from shopflow.reporting.table_renderer import CsvTableRenderer
from shopflow.services.fraud import FraudChecker
from shopflow.services.invoice import InvoiceRenderer
from shopflow.services.pricing import CurrencyConverter, DiscountEngine, TaxCalculator
from shopflow.services.shipping import ShippingRateService

CUSTOMERS = [
    CustomerDTO("C-001", "Olena Kovalenko", "olena@example.com", "+380501112233", "UA"),
    CustomerDTO("C-002", "Jan Nowak", "jan@example.com", "+48600111222", "PL"),
    CustomerDTO("C-003", "Anna Schmidt", "anna@example.com", "+4915112345678", "DE"),
    CustomerDTO("C-666", "Mallory Black", "mallory@example.com", "+10000000000", "US"),
]
PRODUCTS = [
    ("KB-01", "Mechanical keyboard", "89.90", 25),
    ("MS-02", "Wireless mouse", "34.50", 40),
    ("MN-27", "27-inch monitor", "279.00", 8),
    ("HB-07", "USB-C hub", "45.00", 15),
    ("CB-10", "USB-C cable", "9.90", 100),
]


def seed_demo_data(conn: sqlite3.Connection) -> None:
    customers, inventory = CustomerRepository(conn), InventoryRepository(conn)
    for customer in CUSTOMERS:
        customers.add(customer)
    for sku, title, price, qty in PRODUCTS:
        inventory.add_product(sku, title, price, qty)


def build_application(db_path: str = ":memory:") -> SimpleNamespace:
    conn = open_database(db_path)
    seed_demo_data(conn)
    app = SimpleNamespace(
        orders=SqliteOrderRepository(conn), customers=CustomerRepository(conn),
        catalog=InventoryRepository(conn), rates=CurrencyConverter(), shipping=ShippingRateService(),
        email=EmailSender(), sms=SmsSender(), audit=AuditLogger(), documents=InvoiceRenderer(),
    )
    app.pricing = PricingService(TaxCalculator(), DiscountEngine(), app.shipping, app.rates)
    app.checkout = CheckoutService(
        pricing=app.pricing,
        stock=InventoryService(app.catalog),
        payments=PaymentService(CardPaymentGateway(), FraudChecker(), app.rates, app.audit),
        orders=app.orders,
        notifier=NotificationService(app.customers, app.email, app.sms, app.documents),
        audit=app.audit,
    )
    return app


def _draft(app: SimpleNamespace, customer_id: str, items: Iterable[Tuple[str, int]], ship_to: str,
           currency: str, promo_code: Optional[str]) -> OrderDTO:
    app.customers.get(customer_id)                       # невідомий клієнт -> UnknownCustomerError
    lines = [OrderLineDTO(sku, qty, app.catalog.price_of(sku)) for sku, qty in items]
    return OrderDTO(order_id=app.orders.next_id(), customer_id=customer_id, ship_to=ship_to.upper(),
                    lines=lines, currency=currency, promo_code=promo_code)


def quote(app: SimpleNamespace, customer_id: str, items: Iterable[Tuple[str, int]], ship_to: str,
          currency: str = "EUR", promo_code: Optional[str] = None) -> OrderDTO:
    return app.pricing.price(_draft(app, customer_id, items, ship_to, currency, promo_code))


def place_order(app: SimpleNamespace, customer_id: str, items: Iterable[Tuple[str, int]], ship_to: str,
                currency: str = "EUR", promo_code: Optional[str] = None) -> OrderDTO:
    return app.checkout.place_order(_draft(app, customer_id, items, ship_to, currency, promo_code))


def refund(app: SimpleNamespace, order_id: str) -> OrderDTO:
    return app.checkout.refund_order(order_id)


def invoice(app: SimpleNamespace, order_id: str) -> str:
    order = app.orders.get(order_id)
    return app.documents.render(order, app.customers.get(order.customer_id))


def sales_report(app: SimpleNamespace, locale: str = "en") -> str:
    exporter = SalesReportExporter(CsvTableRenderer(delimiter=";", locale=locale))
    return exporter.render(SalesLedger(app.orders.list_by_status("PAID")))


def shipping_estimate(app: SimpleNamespace, country: str, items_count: int, currency: str = "EUR") -> Decimal:
    return estimate_shipping(app.shipping, app.rates, country, items_count, currency)


def stock_level(app: SimpleNamespace, sku: str) -> int:
    return app.catalog.available(sku)


def sent_emails(app: SimpleNamespace) -> List[Tuple[str, str, str]]:
    return app.email.sent()


def sent_sms(app: SimpleNamespace) -> List[Tuple[str, str]]:
    return app.sms.sent()


def audit_trail(app: SimpleNamespace) -> List[str]:
    return app.audit.entries()
