import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes

import unittest

class TestFindMissingQuotes(unittest.TestCase):
    def test_one_missing(self):
        source = 'This is a test. "Exact match" is here.'
        report = '"Exact match" is here. "Different quote" is not.'
        result = find_missing_quotes(report, source, min_len=4)
        self.assertEqual(result["checked"], ["Exact match"])
        self.assertEqual(result["missing"], ["Different quote"])
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["status"], "MISSING")

    def test_strictness_case(self):
        source = '"Hello World"'
        report = '"hello world"'
        result = find_missing_quotes(report, source, min_len=4)
        self.assertEqual(result["checked"], [])
        self.assertEqual(result["missing"], ["hello world"])
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["status"], "MISSING")

    def test_no_quotes_and_short_quote(self):
        source = 'any text'
        # no quotes
        report_no = 'no quotes here'
        result_no = find_missing_quotes(report_no, source, min_len=4)
        self.assertEqual(result_no["checked"], [])
        self.assertEqual(result_no["missing"], [])
        self.assertEqual(result_no["skipped"], [])
        self.assertEqual(result_no["status"], "NOTHING_CHECKED")

        # only a 2-char quote
        report_short = '"ab"'
        result_short = find_missing_quotes(report_short, source, min_len=4)
        self.assertEqual(result_short["checked"], [])
        self.assertEqual(result_short["missing"], [])
        self.assertEqual(result_short["skipped"], [("ab", "too short")])
        self.assertEqual(result_short["status"], "NOTHING_CHECKED")

    def test_curly_invented_quote_is_missing(self):
        # Regression for QA FAIL 2026-12-08: curly spans were silently skipped.
        result = find_missing_quotes('\u201cthis is invented text\u201d and "real quote here"', 'real quote here')
        self.assertEqual(result["status"], "MISSING")
        self.assertEqual(result["missing"], ["this is invented text"])
        self.assertEqual(result["checked"], ["real quote here"])
        self.assertEqual(result["skipped"], [])

    def test_unclosed_quote_is_visible_skip(self):
        result = find_missing_quotes('"real quote here" and "never closed', 'real quote here')
        self.assertIn(('"', "unclosed quote mark"), result["skipped"])
        self.assertEqual(result["checked"], ["real quote here"])

    def test_empty_quote_never_counts(self):
        result = find_missing_quotes('""', 'anything', min_len=0)
        self.assertEqual(result["status"], "NOTHING_CHECKED")
        self.assertEqual(result["skipped"], [("", "empty quote")])

if __name__ == "__main__":
    unittest.main()
