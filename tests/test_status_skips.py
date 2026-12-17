"""Status with skipped quotes (review decision 2026-12-08 00:44): ALL_FOUND means every quote was checked and found."""
import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes

SRC = "The river rose 27% in spring and flooded the old mill."

class TestStatusSkips(unittest.TestCase):
    def test_found_plus_unclosed_is_found_with_skips(self):
        r = find_missing_quotes('He wrote "flooded the old mill" and then "oops', SRC)
        self.assertEqual(r['checked'], ["flooded the old mill"])
        self.assertTrue(r['skipped'])
        self.assertEqual(r['status'], "FOUND_WITH_SKIPS")

    def test_found_plus_too_short_is_found_with_skips(self):
        r = find_missing_quotes('"flooded the old mill" and "ok"', SRC)
        self.assertEqual(r['skipped'], [("ok", "too short")])
        self.assertEqual(r['status'], "FOUND_WITH_SKIPS")

    def test_every_quote_skipped_is_never_all_found(self):
        r = find_missing_quotes('"ok" and "" and "no', SRC)
        self.assertEqual(r['checked'], [])
        self.assertEqual(r['missing'], [])
        self.assertEqual(len(r['skipped']), 3)
        self.assertNotEqual(r['status'], "ALL_FOUND")
        self.assertEqual(r['status'], "NOTHING_CHECKED")

    def test_all_checked_and_found_is_all_found(self):
        r = find_missing_quotes('"flooded the old mill" and "rose 27%"', SRC)
        self.assertEqual(r['skipped'], [])
        self.assertEqual(r['status'], "ALL_FOUND")

    def test_missing_wins_over_skips(self):
        r = find_missing_quotes('"flooded the old mill", "rose 37%" and "ok"', SRC)
        self.assertEqual(r['missing'], ["rose 37%"])
        self.assertEqual(r['status'], "MISSING")

if __name__ == "__main__":
    unittest.main()
