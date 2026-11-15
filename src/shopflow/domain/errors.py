"""Доменні винятки ShopFlow."""


class OutOfStockError(Exception):
    """Недостатньо товару на складі."""


class PaymentDeclinedError(Exception):
    """Платіж відхилено банком або антифрод-системою."""


class OrderNotFoundError(Exception):
    """Замовлення з таким ідентифікатором не існує."""


class UnknownCustomerError(Exception):
    """Клієнта з таким ідентифікатором не існує."""
