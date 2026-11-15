"""Utility/DTO layer: об'єкти перенесення даних між шарами системи."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional


@dataclass(frozen=True)
class OrderLineDTO:
    sku: str
    quantity: int
    unit_price: Decimal


@dataclass(frozen=True)
class CustomerDTO:
    customer_id: str
    name: str
    email: str
    phone: str
    country: str


@dataclass
class OrderDTO:
    order_id: str
    customer_id: str
    ship_to: str
    lines: List[OrderLineDTO] = field(default_factory=list)
    currency: str = "EUR"
    promo_code: Optional[str] = None
    subtotal: Decimal = Decimal("0.00")
    discount: Decimal = Decimal("0.00")
    tax: Decimal = Decimal("0.00")
    shipping: Decimal = Decimal("0.00")
    total: Decimal = Decimal("0.00")
    status: str = "NEW"
    payment_ref: Optional[str] = None
