"""Reporting: звіт продажів через КОМПОЗИЦІЮ (Replace Inheritance with Composition).

Було:  SalesCsvReportExporter -> CsvReportExporter -> BaseReportExporter  (DIT=3, PIM=21, NMO=5)
Стало: SalesReportExporter --has-a--> TableRenderer (DI)  +  SalesLedger (агрегати)  (DIT=1, NMO=0)
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from shopflow.dto.order_dto import OrderDTO
from shopflow.reporting.table_renderer import TableRenderer

HEADER = ("order_id", "customer", "items", "currency", "total")


class SalesLedger:
    """Агрегати продажів (колишні «додані» методи SalesCsvReportExporter)."""

    def __init__(self, orders: Iterable[OrderDTO] = ()) -> None:
        self._orders: List[OrderDTO] = list(orders)

    def add(self, order: OrderDTO) -> None:
        self._orders.append(order)

    def rows(self) -> List[List[object]]:
        return [[o.order_id, o.customer_id, sum(ln.quantity for ln in o.lines), o.currency, o.total]
                for o in self._orders]

    def footer(self) -> List[List[object]]:
        totals: Dict[str, Tuple[int, Decimal]] = {}
        for o in self._orders:
            count, amount = totals.get(o.currency, (0, Decimal("0.00")))
            totals[o.currency] = (count + 1, amount + o.total)
        return [["TOTAL", cur, f"{n} orders", "-", amount] for cur, (n, amount) in sorted(totals.items())]

    def revenue_by_currency(self) -> Dict[str, Decimal]:
        revenue: Dict[str, Decimal] = {}
        for o in self._orders:
            revenue[o.currency] = revenue.get(o.currency, Decimal("0.00")) + o.total
        return dict(sorted(revenue.items()))

    def top_products(self, limit: int = 3) -> List[Tuple[str, int]]:
        sold: Counter = Counter()
        for o in self._orders:
            for ln in o.lines:
                sold[ln.sku] += ln.quantity
        return sold.most_common(limit)

    def average_order_value(self, currency: str) -> Decimal:
        totals = [o.total for o in self._orders if o.currency == currency]
        return (sum(totals, Decimal("0")) / len(totals)).quantize(Decimal("0.01")) if totals else Decimal("0.00")


class SalesReportExporter:
    """Колишній нащадок: жодного успадкування; колишній «батько» — приватне поле _renderer."""

    def __init__(self, renderer: TableRenderer) -> None:
        self._renderer = renderer

    def render(self, ledger: SalesLedger) -> str:
        return self._renderer.render(HEADER, ledger.rows(), ledger.footer())

    def export(self, ledger: SalesLedger, directory: str) -> Path:
        path = Path(directory) / f"sales-report.{self._renderer.extension}"
        path.write_text(self._renderer.render(HEADER, ledger.rows(), ledger.footer()), encoding="utf-8")
        return path
