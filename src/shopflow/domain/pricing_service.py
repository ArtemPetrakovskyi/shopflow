"""Бізнес-задача №1: ціноутворення замовлення (валюта, знижка, ПДВ, доставка)."""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import Optional, Tuple

from shopflow.domain.contracts import CurrencyRates, DiscountPolicy, ShippingPolicy, TaxPolicy
from shopflow.dto.order_dto import OrderDTO
from shopflow.utils.money import money

BASE_CURRENCY = "EUR"
FREE_SHIPPING_EUR = Decimal("150.00")


class PricingService:
    """Реалізує контракт PriceCalculator. Залежить лише від 4 протоколів (DI через конструктор)."""

    def __init__(self, tax: TaxPolicy, discounts: DiscountPolicy,
                 shipping: ShippingPolicy, rates: CurrencyRates) -> None:
        self._tax = tax
        self._discounts = discounts
        self._shipping = shipping
        self._rates = rates

    def price(self, order: OrderDTO) -> OrderDTO:
        currency = order.currency
        lines = [replace(ln, unit_price=self._rates.convert(ln.unit_price, BASE_CURRENCY, currency))
                 for ln in order.lines]
        subtotal = money(sum((ln.unit_price * ln.quantity for ln in lines), Decimal("0")))
        rule = self._discounts.describe(order.promo_code) if order.promo_code else None
        discount = discount_amount(rule, subtotal, self._rates, currency)
        taxable = subtotal - discount
        tax = self._tax.tax_for(taxable, order.ship_to)
        shipping = Decimal("0.00")
        if taxable < self._rates.convert(FREE_SHIPPING_EUR, BASE_CURRENCY, currency):
            items = sum(ln.quantity for ln in lines)
            shipping = estimate_shipping(self._shipping, self._rates, order.ship_to, items, currency)
        return replace(order, lines=lines, subtotal=subtotal, discount=discount, tax=tax,
                       shipping=shipping, total=money(taxable + tax + shipping))


def discount_amount(rule: Optional[Tuple[str, Decimal]], subtotal: Decimal,
                    rates: CurrencyRates, currency: str) -> Decimal:
    """Чиста функція: розмір знижки за правилом промокоду (фіксовані знижки задані в EUR)."""
    if rule is None:
        return Decimal("0.00")
    kind, value = rule
    if kind == "percent":
        return money(subtotal * value / 100)
    return min(rates.convert(value, BASE_CURRENCY, currency), subtotal)


def estimate_shipping(shipping: ShippingPolicy, rates: CurrencyRates, country: str,
                      items_count: int, currency: str) -> Decimal:
    """Чиста функція: тариф доставки (EUR) у валюті замовлення."""
    return rates.convert(shipping.rate_for(country, items_count), BASE_CURRENCY, currency)
