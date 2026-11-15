"""Бізнес-задача №2: перевірка наявності та резервування товару на складі."""
from __future__ import annotations

from shopflow.domain.contracts import StockStore
from shopflow.domain.errors import OutOfStockError
from shopflow.dto.order_dto import OrderDTO


class InventoryService:
    """Реалізує контракт StockReservation поверх порту StockStore."""

    def __init__(self, store: StockStore) -> None:
        self._store = store

    def check(self, order: OrderDTO) -> None:
        for ln in order.lines:
            left = self._store.available(ln.sku)
            if left < ln.quantity:
                raise OutOfStockError(f"{ln.sku}: requested {ln.quantity}, only {left} left")

    def reserve(self, order: OrderDTO) -> None:
        for ln in order.lines:
            self._store.take(ln.sku, ln.quantity)

    def release(self, order: OrderDTO) -> None:
        for ln in order.lines:
            self._store.put_back(ln.sku, ln.quantity)
