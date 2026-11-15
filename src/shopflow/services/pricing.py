"""Сторонні (third-party) сервіси ціноутворення: ПДВ, промокоди, валюти."""
from __future__ import annotations

from decimal import Decimal
from typing import Dict, Optional, Tuple

from shopflow.utils.money import money

DEFAULT_VAT = {"UA": "0.20", "PL": "0.23", "DE": "0.19", "US": "0.00"}
DEFAULT_PROMO = {"WELCOME10": ("percent", "10"), "MINUS15": ("fixed", "15")}
DEFAULT_FX = {"EUR": "1", "USD": "1.08", "UAH": "45.20", "PLN": "4.32"}


class TaxCalculator:
    """ПДВ за країною доставки (destination-based VAT)."""

    def __init__(self, rates: Optional[Dict[str, str]] = None, default_rate: str = "0.20") -> None:
        self._rates = {k: Decimal(v) for k, v in (rates or DEFAULT_VAT).items()}
        self._default = Decimal(default_rate)

    def rate_for(self, country: str) -> Decimal:
        return self._rates.get(country.upper(), self._default)

    def tax_for(self, amount: Decimal, country: str) -> Decimal:
        return money(amount * self._rates.get(country.upper(), self._default))


class DiscountEngine:
    """Довідник промокодів: відсоткові або фіксовані (у базовій валюті EUR)."""

    def __init__(self, codes: Optional[Dict[str, Tuple[str, str]]] = None) -> None:
        self._codes = {k: (kind, Decimal(v)) for k, (kind, v) in (codes or DEFAULT_PROMO).items()}

    def describe(self, promo_code: str) -> Optional[Tuple[str, Decimal]]:
        return self._codes.get(promo_code.upper())


class CurrencyConverter:
    """Конвертер валют. Курси задані відносно базової валюти EUR."""

    def __init__(self, rates: Optional[Dict[str, str]] = None) -> None:
        self._rates = {k: Decimal(v) for k, v in (rates or DEFAULT_FX).items()}

    def convert(self, amount: Decimal, source: str, target: str) -> Decimal:
        """Конвертує суму з валюти `source` у валюту `target`.

        Бізнес-зміна (multi-currency price lists): ціни більше не обов'язково
        зберігаються в EUR, тому валюту-джерело тепер треба вказувати явно.
        """
        return money(Decimal(amount) / self._rates[source] * self._rates[target])

    def to_base(self, amount: Decimal, currency: str) -> Decimal:
        """Конвертує суму з валюти `currency` у базову валюту (EUR)."""
        return money(Decimal(amount) / self._rates[currency])
