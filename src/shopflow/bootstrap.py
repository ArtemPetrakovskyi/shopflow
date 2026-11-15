"""Composition root + фасад застосунку (стабільний API для тестів і демо)."""
from __future__ import annotations

import sqlite3
from decimal import Decimal
from typing import Iterable, List, Optional, Tuple

from shopflow.domain.order_processor import OrderProcessor
from shopflow.dto.order_dto import CustomerDTO, OrderDTO
from shopflow.infrastructure.persistence import CustomerRepository, InventoryRepository, open_database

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


def build_application(db_path: str = ":memory:") -> OrderProcessor:
    conn = open_database(db_path)
    seed_demo_data(conn)
    return OrderProcessor(conn)


def quote(app: OrderProcessor, customer_id: str, items: Iterable[Tuple[str, int]], ship_to: str,
          currency: str = "EUR", promo_code: Optional[str] = None) -> OrderDTO:
    return app.quote(customer_id, items, ship_to, currency, promo_code)


def place_order(app: OrderProcessor, customer_id: str, items: Iterable[Tuple[str, int]], ship_to: str,
                currency: str = "EUR", promo_code: Optional[str] = None) -> OrderDTO:
    return app.place_order(customer_id, items, ship_to, currency, promo_code)


def refund(app: OrderProcessor, order_id: str) -> OrderDTO:
    return app.refund_order(order_id)


def invoice(app: OrderProcessor, order_id: str) -> str:
    return app.render_invoice(order_id)


def sales_report(app: OrderProcessor) -> str:
    return app.export_sales_report()


def shipping_estimate(app: OrderProcessor, country: str, items_count: int, currency: str = "EUR") -> Decimal:
    return app.estimate_shipping(country, items_count, currency)


def stock_level(app: OrderProcessor, sku: str) -> int:
    return app.inventory.available(sku)


def sent_emails(app: OrderProcessor) -> List[Tuple[str, str, str]]:
    return app.email.sent()


def sent_sms(app: OrderProcessor) -> List[Tuple[str, str]]:
    return app.sms.sent()


def audit_trail(app: OrderProcessor) -> List[str]:
    return app.audit_trail()
