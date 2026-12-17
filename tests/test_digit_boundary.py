"""Number-boundary check for spans that contain a digit (QA R1, 2026-12-08).
Written BEFORE the fix (test-first). On the old matcher, a short digit quote is a plain substring, so
"3" is counted as found inside "37%". After the fix: for a span that has a digit, the normalised match
must not have a digit directly before or after it in the source. Matching stays exact and literal after
normalising (no fuzzy match)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes  # noqa: E402


class TestDigitBoundary(unittest.TestCase):
    def test_short_digit_inside_a_longer_number_is_missing(self):
        r = find_missing_quotes('"3"', "rose 37% in")
        self.assertEqual(r["missing"], ["3"])
        self.assertEqual(r["checked"], [])
        self.assertEqual(r["skipped"], [])
        self.assertEqual(r["status"], "MISSING")

    def test_full_number_in_a_sentence_is_found(self):
        r = find_missing_quotes('"37%"', "rose 37% in")
        self.assertEqual(r["checked"], ["37%"])
        self.assertEqual(r["missing"], [])
        self.assertEqual(r["skipped"], [])
        self.assertEqual(r["status"], "ALL_FOUND")

    def test_number_inside_a_larger_number_is_missing(self):
        r = find_missing_quotes('"27"', "the count was 127")
        self.assertEqual(r["missing"], ["27"])
        self.assertEqual(r["checked"], [])
        self.assertEqual(r["status"], "MISSING")

    def test_digit_at_the_start_or_end_of_the_source_is_found(self):
        # A real standalone number still matches, including at the edges.
        self.assertEqual(find_missing_quotes('"5"', "5 cats")["status"], "ALL_FOUND")
        self.assertEqual(find_missing_quotes('"5"', "there were 5")["status"], "ALL_FOUND")
        self.assertEqual(find_missing_quotes('"5"', "there were 5.")["status"], "ALL_FOUND")

    def test_short_non_digit_is_still_skipped(self):
        r = find_missing_quotes('"ok"', "ok")
        self.assertEqual(r["skipped"], [("ok", "too short")])
        self.assertEqual(r["status"], "NOTHING_CHECKED")

    def test_known_limit_digit_next_to_percent_dot_comma_or_letter_counts_as_found(self):
        """KNOWN LIMIT: the number-boundary check only looks at digits on either side.
        It does not treat %, '.', ',', or letters as a boundary, so these all count as found today.
        This test pins the current behaviour; it is not a request to change the matcher."""
        cases = [
            ('"27"', "27%", "percent sign after the number"),
            ('"3"', "3.5", "decimal point after the number"),
            ('"3"', "1,3", "comma before the number"),
            ('"3"', "a3b", "letters on both sides"),
        ]
        for report, source, why in cases:
            with self.subTest(why=why, report=report, source=source):
                r = find_missing_quotes(report, source)
                self.assertEqual(r["status"], "ALL_FOUND", "KNOWN LIMIT failed to pin (%s): %r" % (why, r))
                self.assertEqual(r["missing"], [])
                self.assertTrue(r["checked"])



if __name__ == "__main__":
    unittest.main()
