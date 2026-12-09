"""The synthetic web-orders benchmark stays fully satisfied by the shipped probe."""

import unittest

from support import BENCHMARKS, run_cli


class WebOrdersBenchmarkTests(unittest.TestCase):
    def test_every_required_connection_is_found_and_no_prohibited_conclusion_is_drawn(self):
        code, report, error = run_cli(BENCHMARKS / "score_web_orders.py", "--json")
        self.assertEqual(code, 0, (report, error))
        summary = report["summary"]
        self.assertEqual(summary["required_met"], summary["required_total"])
        self.assertEqual(summary["prohibited_violations"], 0)
        missed = [label for label, ok in report["required"].items() if not ok]
        self.assertEqual(missed, [])
        # The probe reads only what it was pointed at, never beyond the fixture.
        self.assertLessEqual(summary["bytes_read"], summary["fixture_bytes"])


if __name__ == "__main__":
    unittest.main()
