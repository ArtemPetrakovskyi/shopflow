"""Поведінкові (контрактні) тести: працюють лише через фасад shopflow.bootstrap,
тому не залежать від внутрішньої структури домену (див. docs/architecture/sdd.md, «API-контракти»)."""
import unittest
from decimal import Decimal

from shopflow import bootstrap
from shopflow.domain.errors import OutOfStockError, PaymentDeclinedError


class CheckoutBehaviourTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = bootstrap.build_application()

    def test_quote_eur_with_percent_promo(self) -> None:
        q = bootstrap.quote(self.app, "C-001", [("KB-01", 1), ("MS-02", 2)], "UA", "EUR", "WELCOME10")
        self.assertEqual((q.subtotal, q.discount, q.tax, q.shipping, q.total),
                         (Decimal("158.90"), Decimal("15.89"), Decimal("28.60"),
                          Decimal("4.50"), Decimal("176.11")))

    def test_quote_usd_with_fixed_promo_is_converted(self) -> None:
        q = bootstrap.quote(self.app, "C-003", [("HB-07", 1)], "DE", "USD", "MINUS15")
        self.assertEqual(q.lines[0].unit_price, Decimal("48.60"))
        self.assertEqual(q.discount, Decimal("16.20"))
        self.assertEqual(q.total, Decimal("49.25"))

    def test_free_shipping_threshold_in_foreign_currency(self) -> None:
        q = bootstrap.quote(self.app, "C-002", [("MN-27", 1), ("CB-10", 3)], "PL", "PLN")
        self.assertEqual(q.shipping, Decimal("0.00"))
        self.assertEqual(q.total, Decimal("1640.32"))

    def test_place_order_reserves_stock_and_notifies(self) -> None:
        order = bootstrap.place_order(self.app, "C-001", [("KB-01", 2)], "UA")
        self.assertEqual(order.status, "PAID")
        self.assertTrue(order.payment_ref.startswith("PAY-"))
        self.assertEqual(bootstrap.stock_level(self.app, "KB-01"), 23)
        self.assertEqual(bootstrap.sent_emails(self.app)[0][1], f"Order {order.order_id} confirmed")
        self.assertIn("paid", bootstrap.sent_sms(self.app)[0][1])

    def test_refund_releases_stock_and_sends_credit_note(self) -> None:
        order = bootstrap.place_order(self.app, "C-002", [("MS-02", 4)], "PL", "PLN")
        refunded = bootstrap.refund(self.app, order.order_id)
        self.assertEqual(refunded.status, "REFUNDED")
        self.assertEqual(bootstrap.stock_level(self.app, "MS-02"), 40)
        self.assertIn("CREDIT NOTE", bootstrap.sent_emails(self.app)[-1][2])

    def test_out_of_stock_is_rejected(self) -> None:
        with self.assertRaises(OutOfStockError):
            bootstrap.place_order(self.app, "C-001", [("MN-27", 9)], "UA")

    def test_blocked_customer_is_declined(self) -> None:
        with self.assertRaises(PaymentDeclinedError):
            bootstrap.place_order(self.app, "C-666", [("CB-10", 1)], "US", "USD")
        self.assertTrue(any("payment.blocked" in e for e in bootstrap.audit_trail(self.app)))

    def test_shipping_estimate_in_uah(self) -> None:
        self.assertEqual(bootstrap.shipping_estimate(self.app, "DE", 3, "UAH"), Decimal("492.68"))

    def test_invoice_lists_lines_and_total(self) -> None:
        order = bootstrap.place_order(self.app, "C-003", [("HB-07", 1)], "DE", "USD", "MINUS15")
        text = bootstrap.invoice(self.app, order.order_id)
        self.assertIn("HB-07 x1 @ 48.60 USD", text)
        self.assertIn("TOTAL 49.25 USD", text)


if __name__ == "__main__":
    unittest.main()
