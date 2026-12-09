import unittest

from sv08maxpanel.errors import ErrorTracker
from sv08maxpanel.formatting import (
    format_duration,
    format_duration_compact,
    format_filament,
    format_remaining,
)


class FormattingTests(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(75), "1m 15s")
        self.assertEqual(format_duration(3720), "1h 02m")

    def test_compact_duration(self):
        self.assertEqual(format_duration_compact(45), "45s")
        self.assertEqual(format_duration_compact(125), "2m")
        self.assertEqual(format_duration_compact(3720), "1h02m")

    def test_remaining(self):
        self.assertEqual(format_remaining(100.0, 40.0), "1m 00s")
        self.assertEqual(format_remaining(10.0, 20.0), "0s")

    def test_filament(self):
        self.assertEqual(format_filament(500), "500 mm")
        self.assertEqual(format_filament(1500), "1.5 m")


class ErrorTests(unittest.TestCase):
    def test_ignore_and_dismiss(self):
        tracker = ErrorTracker(["known"], auto_dismiss_sec=5)
        tracker.update("known issue", 0)
        self.assertIsNone(tracker.active(0))
        tracker.update("new error", 1)
        self.assertEqual(tracker.active(2), "new error")
        self.assertIsNone(tracker.active(6))

    def test_clear(self):
        tracker = ErrorTracker()
        tracker.update("oops", 0)
        self.assertEqual(tracker.active(1), "oops")
        tracker.update("", 2)
        self.assertIsNone(tracker.active(2))


if __name__ == "__main__":
    unittest.main()
