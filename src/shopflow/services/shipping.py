"""Сторонній сервіс тарифів доставки (тарифи в базовій валюті EUR)."""
from __future__ import annotations

from decimal import Decimal

from shopflow.utils.money import money

ZONES = {"UA": "domestic", "PL": "eu", "DE": "eu"}
ZONE_RATES = {"domestic": Decimal("3.50"), "eu": Decimal("9.90"), "world": Decimal("19.90")}
EXTRA_ITEM_FEE = Decimal("0.50")


class ShippingRateService:
    def __init__(self, zones: dict = None, rates: dict = None) -> None:
        self._zones = zones or ZONES
        self._rates = rates or ZONE_RATES

    def rate_for(self, country: str, items_count: int) -> Decimal:
        zone = self._zones.get(country.upper(), "world")
        extra = max(items_count - 1, 0) * EXTRA_ITEM_FEE
        return money(self._rates[zone] + extra)
