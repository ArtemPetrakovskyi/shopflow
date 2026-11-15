"""Тести звітності: поведінковий (через фасад) + модульні тести експортера."""
import unittest
from decimal import Decimal

from shopflow import bootstrap
from shopflow.dto.order_dto import OrderDTO, OrderLineDTO
from shopflow.reporting.exporters import CsvReportExporter, SalesCsvReportExporter

EXPECTED_REPORT = """order_id;customer;items;currency;total
ORD-0001;C-001;3;EUR;176.11
ORD-0003;C-003;1;USD;49.25
TOTAL;EUR;1 orders;-;176.11
TOTAL;USD;1 orders;-;49.25"""


def _order(order_id: str, currency: str, total: str, *lines: tuple) -> OrderDTO:
    return OrderDTO(order_id, "C-001", "UA", [OrderLineDTO(s, q, Decimal("1")) for s, q in lines],
                    currency=currency, total=Decimal(total), status="PAID")


class SalesReportBehaviourTest(unittest.TestCase):
    def test_sales_report_csv_is_stable(self) -> None:
        app = bootstrap.build_application()
        bootstrap.place_order(app, "C-001", [("KB-01", 1), ("MS-02", 2)], "UA", "EUR", "WELCOME10")
        second = bootstrap.place_order(app, "C-002", [("MN-27", 1), ("CB-10", 3)], "PL", "PLN")
        bootstrap.place_order(app, "C-003", [("HB-07", 1)], "DE", "USD", "MINUS15")
        bootstrap.refund(app, second.order_id)
        self.assertEqual(bootstrap.sales_report(app), EXPECTED_REPORT)


class SalesExporterUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        self.orders = [_order("A", "EUR", "10.00", ("KB-01", 2)),
                       _order("B", "EUR", "30.00", ("KB-01", 1), ("MS-02", 5)),
                       _order("C", "USD", "7.50", ("CB-10", 1))]

    def test_revenue_and_average(self) -> None:
        exporter = SalesCsvReportExporter()
        exporter.add_orders(self.orders)
        self.assertEqual(exporter.revenue_by_currency(), {"EUR": Decimal("40.00"), "USD": Decimal("7.50")})
        self.assertEqual(exporter.average_order_value("EUR"), Decimal("20.00"))
        self.assertEqual(exporter.top_products(1), [("MS-02", 5)])

    def test_render_contains_footer_per_currency(self) -> None:
        exporter = SalesCsvReportExporter()
        exporter.add_orders(self.orders)
        self.assertTrue(exporter.render().endswith("TOTAL;USD;1 orders;-;7.50"))

    def test_csv_escaping(self) -> None:
        exporter = CsvReportExporter("x", delimiter=",")
        exporter.add_row(["a,b", 'say "hi"'])
        self.assertEqual(exporter.render_body(), '"a,b","say ""hi"""')


if __name__ == "__main__":
    unittest.main()
