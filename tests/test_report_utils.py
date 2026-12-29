import unittest

from shared.monthly_sizing import create_monthly_window
from shared.report_utils import aggregate_by_customer, anonymize, parse_board_exclusions


class TestReportUtils(unittest.TestCase):
    def test_anonymize_sorts_by_volume_then_name(self):
        tickets = [
            {"customer_id": "b", "customer_name": "Bravo", "created_at": "2025-06-15T12:00:00Z"},
            {"customer_id": "a", "customer_name": "Alpha", "created_at": "2025-06-16T12:00:00Z"},
            {"customer_id": "a", "customer_name": "Alpha", "created_at": "2025-07-01T12:00:00Z"},
        ]
        counts, names, monthly = aggregate_by_customer(tickets)
        rows, mapping = anonymize(counts, names, monthly)
        self.assertEqual(rows[0]["customer_label"], "Customer 001")
        self.assertEqual(rows[0]["ticket_count"], 2)
        self.assertIn("2025-06", rows[0]["monthly_tickets"])
        self.assertEqual(mapping[0]["real_name"], "Alpha")

    def test_board_exclusions(self):
        ex = parse_board_exclusions("Alerts, 42")
        self.assertEqual(ex, {"alerts", "42"})


class TestMonthlyWindow(unittest.TestCase):
    def test_window_has_bounds(self):
        w = create_monthly_window(30)
        self.assertIn("start", w)
        self.assertIn("end", w)
        self.assertLess(w["start"], w["end"])


if __name__ == "__main__":
    unittest.main()