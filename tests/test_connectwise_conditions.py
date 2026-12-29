import unittest

# Import after path setup
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "connectwise"))
from cw_ticket_report import cw_conditions  # noqa: E402


class TestCwConditions(unittest.TestCase):
    since = "2026-08-01T00:00:00Z"

    def test_board_include(self):
        cond = cw_conditions(self.since, None, {"include_board_ids": ["12", "34"]}, 0)
        self.assertIn("board/id in (12,34)", cond)

    def test_excludes_children(self):
        cond = cw_conditions(self.since, None, {"exclude_children": True}, 0)
        self.assertIn("parentTicketId = null", cond)

    def test_id_cursor(self):
        cond = cw_conditions(self.since, None, {}, 98765)
        self.assertIn("id>98765", cond)

    def test_sanitizes_bad_board_ids(self):
        cond = cw_conditions(self.since, None, {"exclude_board_ids": ["5", "1) or (1=1"]}, 0)
        self.assertIn("board/id not in (5)", cond)
        self.assertNotIn("1=1", cond)


if __name__ == "__main__":
    unittest.main()