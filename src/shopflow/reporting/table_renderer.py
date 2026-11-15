"""Reporting: рендеринг таблиць (колишні BaseReportExporter + CsvReportExporter).

ЛР8, завдання 3 (PASS): ієрархію успадкування розібрано. Батьківська логіка
перетворена на звичайний клас-помічник без `extends` (DIT = 1), який ін'єктується
в експортер через конструктор і отримує делеговані виклики.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Protocol, Sequence


class TableRenderer(Protocol):
    """Контракт помічника-рендерера (структурна типізація, PEP 544)."""

    @property
    def extension(self) -> str: ...

    def render(self, header: Sequence[str], rows: Iterable[Sequence[object]],
               footer: Iterable[Sequence[object]] = ()) -> str: ...


class CsvTableRenderer:
    extension = "csv"

    def __init__(self, delimiter: str = ";", locale: str = "en") -> None:
        self._delimiter = delimiter
        self._locale = locale

    def render(self, header: Sequence[str], rows: Iterable[Sequence[object]],
               footer: Iterable[Sequence[object]] = ()) -> str:
        lines = [list(header), *rows, *footer]
        rendered = (self._delimiter.join(format_cell(v, self._delimiter, self._locale) for v in line)
                    for line in lines)
        return "\n".join(text for text in rendered if text)


def format_cell(value: object, delimiter: str, locale: str = "en") -> str:
    """Чиста функція форматування комірки: Decimal -> 0.00 (або 0,00 для uk), CSV-екранування."""
    text = f"{value:.2f}" if isinstance(value, Decimal) else str(value)
    if locale == "uk" and isinstance(value, Decimal):
        text = text.replace(".", ",")
    if delimiter in text or '"' in text:
        text = '"' + text.replace('"', '""') + '"'
    return text
