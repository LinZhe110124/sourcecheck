"""Near-miss tests: a quote that is almost in the source must stay MISSING.
First draft: Claude Code (free model), 2026-12-08. Hand-fixes (HF-5, HF-6):
 - HF-5: the draft's source began with a capital "It", so case alone made it missing and the test would NOT
   have caught quote normalizing. The source is now all lowercase.
 - HF-6: added the comma-in-the-report direction.
scripts/mutation_check.py proves each test fails when the matcher is loosened.
CHANGED 2026-12-08 (review decision): the curly-vs-straight apostrophe test and the double-space test were REMOVED
here on purpose: the matcher now normalises quotes, dashes and whitespace before matching (tests/test_normalise.py
tests that). Case and punctuation (commas) are still exact, so those near-miss tests stay.
"""
import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes

class TestNearMiss(unittest.TestCase):
    def test_case_difference(self):
        # case folding
        source_text = "Hello World"
        report_text = "\"hello world\""
        result = find_missing_quotes(report_text, source_text, min_len=4)
        self.assertIn("hello world", result["missing"])
        self.assertEqual(result["status"], "MISSING")

    def test_extra_comma(self):
        # punctuation ignoring
        source_text = "Hello, world"
        report_text = "\"Hello world\""
        result = find_missing_quotes(report_text, source_text, min_len=4)
        self.assertIn("Hello world", result["missing"])
        self.assertEqual(result["status"], "MISSING")

    def test_extra_comma_in_report(self):
        # punctuation ignoring (comma added in the report quote)
        source_text = "Hello world"
        report_text = "\"Hello, world\""
        result = find_missing_quotes(report_text, source_text, min_len=4)
        self.assertIn("Hello, world", result["missing"])
        self.assertEqual(result["status"], "MISSING")
