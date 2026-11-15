"""Бізнес-задача №4: сповіщення клієнта (e-mail з документом + SMS)."""
from __future__ import annotations

from shopflow.domain.contracts import CustomerDirectory, EmailChannel, InvoiceFormatter, SmsChannel
from shopflow.dto.order_dto import OrderDTO


class NotificationService:
    """Реалізує контракт OrderNotifier."""

    def __init__(self, customers: CustomerDirectory, email: EmailChannel,
                 sms: SmsChannel, documents: InvoiceFormatter) -> None:
        self._customers = customers
        self._email = email
        self._sms = sms
        self._documents = documents

    def order_placed(self, order: OrderDTO) -> None:
        customer = self._customers.get(order.customer_id)
        self._email.send(customer.email, f"Order {order.order_id} confirmed",
                         self._documents.render(order, customer))
        self._sms.send(customer.phone, f"ShopFlow: order {order.order_id} paid, "
                                       f"total {order.total} {order.currency}")

    def order_refunded(self, order: OrderDTO) -> None:
        customer = self._customers.get(order.customer_id)
        self._email.send(customer.email, f"Order {order.order_id} refunded",
                         self._documents.credit_note(order, customer))
        self._sms.send(customer.phone, f"ShopFlow: refund {order.total} {order.currency} "
                                       f"for {order.order_id}")
