import unittest

from shared.http_client import autotask_cursor_problem


class TestAutotaskCursor(unittest.TestCase):
    zone = "https://webservices2.autotask.net/atservicesrest/v1.0"

    def test_accepts_matching_zone_url(self):
        cursor = "https://webservices2.autotask.net/atservicesrest/v1.0/Tickets/query?paging=..."
        self.assertIsNone(autotask_cursor_problem(cursor, self.zone))

    def test_rejects_other_host(self):
        cursor = "https://evil.autotask.net/atservicesrest/v1.0/Tickets/query"
        self.assertIsNotNone(autotask_cursor_problem(cursor, self.zone))

    def test_rejects_http(self):
        cursor = "http://webservices2.autotask.net/atservicesrest/v1.0/Tickets/query"
        self.assertIsNotNone(autotask_cursor_problem(cursor, self.zone))


if __name__ == "__main__":
    unittest.main()