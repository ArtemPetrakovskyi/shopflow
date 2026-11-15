"""Демо-прогін ShopFlow:  python -m shopflow  (з PYTHONPATH=src) або Run 'ShopFlow demo' у PyCharm."""
from __future__ import annotations

import sys

from shopflow import bootstrap


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    app = bootstrap.build_application()
    o1 = bootstrap.place_order(app, "C-001", [("KB-01", 1), ("MS-02", 2)], "UA", "EUR", "WELCOME10")
    o2 = bootstrap.place_order(app, "C-002", [("MN-27", 1), ("CB-10", 3)], "PL", "PLN")
    o3 = bootstrap.place_order(app, "C-003", [("HB-07", 1)], "DE", "USD", "MINUS15")
    bootstrap.refund(app, o2.order_id)
    for order in (o1, o2, o3):
        print(f"{order.order_id}  {order.customer_id}  {order.currency}  "
              f"subtotal={order.subtotal} discount={order.discount} tax={order.tax} "
              f"shipping={order.shipping} total={order.total}")
    print()
    print(bootstrap.invoice(app, o1.order_id))
    print()
    print(bootstrap.sales_report(app))
    print()
    print(f"e-mails sent: {len(bootstrap.sent_emails(app))}, sms sent: {len(bootstrap.sent_sms(app))}")
    for entry in bootstrap.audit_trail(app):
        print("audit:", entry)


if __name__ == "__main__":
    main()
