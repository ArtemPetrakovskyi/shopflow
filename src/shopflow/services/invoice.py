"""Сторонній сервіс формування рахунків-фактур та кредит-нот."""
from __future__ import annotations

from shopflow.dto.order_dto import CustomerDTO, OrderDTO


class InvoiceRenderer:
    def __init__(self, company: str = "ShopFlow LLC", vat_id: str = "UA-44556677") -> None:
        self._company = company
        self._vat_id = vat_id

    def render(self, order: OrderDTO, customer: CustomerDTO) -> str:
        head = [f"{self._company} (VAT {self._vat_id})", f"INVOICE {order.order_id} for {customer.name}"]
        body = [f"  {ln.sku} x{ln.quantity} @ {ln.unit_price} {order.currency}" for ln in order.lines]
        foot = [
            f"  subtotal {order.subtotal}  discount -{order.discount}",
            f"  VAT {order.tax}  shipping {order.shipping}",
            f"  TOTAL {order.total} {order.currency}",
        ]
        return "\n".join(head + body + foot)

    def credit_note(self, order: OrderDTO, customer: CustomerDTO) -> str:
        return (f"{self._company} (VAT {self._vat_id})\n"
                f"CREDIT NOTE for {order.order_id} / {customer.name}: "
                f"-{order.total} {order.currency}")
