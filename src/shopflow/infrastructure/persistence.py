"""Infrastructure: SQLite-репозиторії (stdlib sqlite3, без зовнішніх залежностей)."""
from __future__ import annotations

import json
import sqlite3
from decimal import Decimal
from typing import List

from shopflow.domain.errors import OrderNotFoundError, UnknownCustomerError
from shopflow.dto.order_dto import CustomerDTO, OrderDTO, OrderLineDTO

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (id TEXT PRIMARY KEY, name TEXT, email TEXT, phone TEXT, country TEXT);
CREATE TABLE IF NOT EXISTS products  (sku TEXT PRIMARY KEY, title TEXT, price TEXT, qty INTEGER);
CREATE TABLE IF NOT EXISTS orders    (id TEXT PRIMARY KEY, payload TEXT, status TEXT);
"""


def open_database(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


class CustomerRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, customer: CustomerDTO) -> None:
        self._conn.execute("INSERT OR REPLACE INTO customers VALUES (?,?,?,?,?)",
                           (customer.customer_id, customer.name, customer.email,
                            customer.phone, customer.country))

    def get(self, customer_id: str) -> CustomerDTO:
        row = self._conn.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        if row is None:
            raise UnknownCustomerError(customer_id)
        return CustomerDTO(*row)


class InventoryRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add_product(self, sku: str, title: str, price: str, qty: int) -> None:
        self._conn.execute("INSERT OR REPLACE INTO products VALUES (?,?,?,?)", (sku, title, price, qty))

    def price_of(self, sku: str) -> Decimal:
        return Decimal(self._conn.execute("SELECT price FROM products WHERE sku=?", (sku,)).fetchone()[0])

    def available(self, sku: str) -> int:
        row = self._conn.execute("SELECT qty FROM products WHERE sku=?", (sku,)).fetchone()
        return int(row[0]) if row else 0

    def take(self, sku: str, qty: int) -> None:
        self._conn.execute("UPDATE products SET qty = qty - ? WHERE sku=?", (qty, sku))

    def put_back(self, sku: str, qty: int) -> None:
        self._conn.execute("UPDATE products SET qty = qty + ? WHERE sku=?", (qty, sku))


class SqliteOrderRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def next_id(self) -> str:
        count = self._conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        return f"ORD-{count + 1:04d}"

    def save(self, order: OrderDTO) -> None:
        payload = dict(vars(order))
        payload["lines"] = [[ln.sku, ln.quantity, str(ln.unit_price)] for ln in order.lines]
        self._conn.execute("INSERT OR REPLACE INTO orders VALUES (?,?,?)",
                           (order.order_id, json.dumps(payload, default=str), order.status))

    def get(self, order_id: str) -> OrderDTO:
        row = self._conn.execute("SELECT payload FROM orders WHERE id=?", (order_id,)).fetchone()
        if row is None:
            raise OrderNotFoundError(order_id)
        return self._decode(row[0])

    def list_by_status(self, status: str) -> List[OrderDTO]:
        rows = self._conn.execute("SELECT payload FROM orders WHERE status=? ORDER BY id", (status,))
        return [self._decode(r[0]) for r in rows.fetchall()]

    def _decode(self, payload: str) -> OrderDTO:
        data = json.loads(payload)
        data["lines"] = [OrderLineDTO(s, int(q), Decimal(p)) for s, q, p in data["lines"]]
        for key in ("subtotal", "discount", "tax", "shipping", "total"):
            data[key] = Decimal(data[key])
        return OrderDTO(**data)
