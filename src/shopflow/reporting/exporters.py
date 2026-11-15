"""Reporting: ієрархія експортерів звітів.

ЛР8, завдання 3 (baseline): трирівневий ланцюжок успадкування
BaseReportExporter -> CsvReportExporter -> SalesCsvReportExporter,
де нащадки масово перевизначають логіку батьківських методів.
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

from shopflow.dto.order_dto import OrderDTO


class BaseReportExporter:
    """Рівень 1: універсальний табличний звіт (текстовий формат)."""

    def __init__(self, title: str, locale: str = "en") -> None:
        self.title = title
        self.locale = locale
        self.rows: List[List[object]] = []

    def header(self) -> List[str]:
        return []

    def add_row(self, row: Sequence[object]) -> None:
        self.rows.append(list(row))

    def add_rows(self, rows: Iterable[Sequence[object]]) -> None:
        for row in rows:
            self.add_row(row)

    def clear(self) -> None:
        self.rows.clear()

    def row_count(self) -> int:
        return len(self.rows)

    def format_value(self, value: object) -> str:
        return str(value)

    def format_row(self, row: Sequence[object], *, locale: str = "en") -> str:
        cells = [self.format_value(v) for v in row]
        if locale == "uk":                       # десяткова кома для українських звітів
            cells = [c.replace(".", ",") if c.replace(".", "", 1).isdigit() else c for c in cells]
        return " | ".join(cells)

    def render_header(self) -> str:
        return " | ".join(self.header())

    def render_body(self) -> str:
        return "\n".join(self.format_row(r, locale=self.locale) for r in self.rows)

    def render_footer(self) -> str:
        return f"rows: {self.row_count()}"

    def render(self) -> str:
        parts = [self.title, self.render_header(), self.render_body(), self.render_footer()]
        return "\n".join(p for p in parts if p)

    def file_extension(self) -> str:
        return "txt"

    def export(self, directory: str) -> Path:
        path = Path(directory) / f"{self.title}.{self.file_extension()}"
        path.write_text(self.render(), encoding="utf-8")
        return path


class CsvReportExporter(BaseReportExporter):
    """Рівень 2: CSV-формат — перевизначає половину логіки батька."""

    def __init__(self, title: str, delimiter: str = ",") -> None:
        super().__init__(title)
        self.delimiter = delimiter

    def escape(self, text: str) -> str:
        if self.delimiter in text or '"' in text:
            return '"' + text.replace('"', '""') + '"'
        return text

    def set_delimiter(self, delimiter: str) -> None:
        self.delimiter = delimiter

    def format_value(self, value: object) -> str:
        return self.escape(super().format_value(value))

    def format_row(self, row: Sequence[object]) -> str:
        return self.delimiter.join(self.format_value(v) for v in row)

    def render_header(self) -> str:
        return self.delimiter.join(self.escape(h) for h in self.header())

    def render_footer(self) -> str:
        return ""

    def render(self) -> str:
        parts = [self.render_header(), self.render_body(), self.render_footer()]
        return "\n".join(p for p in parts if p)

    def file_extension(self) -> str:
        return "csv"


class SalesCsvReportExporter(CsvReportExporter):
    """Рівень 3: звіт продажів — знову перевизначає логіку обох предків."""

    def __init__(self) -> None:
        super().__init__("sales-report", delimiter=";")
        self.orders: List[OrderDTO] = []

    def header(self) -> List[str]:
        return ["order_id", "customer", "items", "currency", "total"]

    def add_order(self, order: OrderDTO) -> None:
        self.orders.append(order)
        items = sum(line.quantity for line in order.lines)
        self.add_row([order.order_id, order.customer_id, items, order.currency, order.total])

    def add_orders(self, orders: Iterable[OrderDTO]) -> None:
        for order in orders:
            self.add_order(order)

    def order_count(self) -> int:
        return len(self.orders)

    def revenue_by_currency(self) -> Dict[str, Decimal]:
        revenue: Dict[str, Decimal] = {}
        for order in self.orders:
            revenue[order.currency] = revenue.get(order.currency, Decimal("0.00")) + order.total
        return dict(sorted(revenue.items()))

    def top_products(self, limit: int = 3) -> List[Tuple[str, int]]:
        sold: Counter = Counter()
        for order in self.orders:
            for line in order.lines:
                sold[line.sku] += line.quantity
        return sold.most_common(limit)

    def average_order_value(self, currency: str) -> Decimal:
        totals = [o.total for o in self.orders if o.currency == currency]
        return (sum(totals, Decimal("0")) / len(totals)).quantize(Decimal("0.01")) if totals else Decimal("0.00")

    def clear(self) -> None:
        super().clear()
        self.orders.clear()

    def format_value(self, value: object) -> str:
        if isinstance(value, Decimal):
            return f"{value:.2f}"
        return super().format_value(value)

    def format_row(self, row: Sequence[object]) -> str:
        return super().format_row(["-" if v == "" else v for v in row])

    def render_footer(self) -> str:
        lines = []
        for currency, total in self.revenue_by_currency().items():
            count = sum(1 for o in self.orders if o.currency == currency)
            lines.append(self.format_row(["TOTAL", currency, f"{count} orders", "", total]))
        return "\n".join(lines)
