"""Tests for normalising before matching (review 00:39, from QA cases C03, C04, C05, C16).
Written BEFORE the fix (test-first). Run on the old matching.py (83acd11471d3) they fail: saved in
proof/matcher-change/01-red-*.log. Rules under test:
  - both the quote and the source are normalised the same way: curly -> straight quotes and apostrophes,
    en/em/minus dash -> "-", any run of whitespace or newlines -> one space;
  - a span with a digit is never skipped, whatever its length;
  - after normalising the match is still exact and literal: case and punctuation still count.
Results show the span as the writer typed it (not the normalised text)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes  # noqa: E402

PILOT = "In the pilot, 27% of summaries had an invented quote."


class TestNormalise(unittest.TestCase):
    # (a) apostrophes and double quotes
    def test_a_straight_apostrophe_in_report_curly_in_source(self):
        r = find_missing_quotes('"it\'s fine, really"', "Yes, it\u2019s fine, really.")
        self.assertEqual((r["checked"], r["missing"], r["status"]), (["it's fine, really"], [], "ALL_FOUND"))

    def test_a_curly_apostrophe_in_report_straight_in_source(self):
        r = find_missing_quotes('"it\u2019s fine, really"', "Yes, it's fine, really.")
        self.assertEqual((r["checked"], r["missing"], r["status"]), (["it\u2019s fine, really"], [], "ALL_FOUND"))

    def test_a_double_quote_inside_a_span(self):
        report = '\u201cshe said "hello there" to me\u201d'
        r = find_missing_quotes(report, "Then she said \u201chello there\u201d to me.")
        self.assertEqual((r["missing"], r["status"]), ([], "ALL_FOUND"))
        r = find_missing_quotes('"she said \u201chello there\u201d to me"', 'Then she said "hello there" to me.')
        self.assertEqual((r["missing"], r["status"]), ([], "ALL_FOUND"))

    # (b) dashes
    def test_b_en_dash_in_source_hyphen_in_report(self):
        r = find_missing_quotes('"the 2020-2021 season"', "During the 2020\u20132021 season it rained.")
        self.assertEqual((r["missing"], r["status"]), ([], "ALL_FOUND"))

    def test_b_em_dash_and_minus_sign(self):
        r = find_missing_quotes('"a well\u2014known fact" and "a 5\u22123 score"', "It is a well-known fact, a 5-3 score.")
        self.assertEqual((r["missing"], r["status"]), ([], "ALL_FOUND"))
        self.assertEqual(len(r["checked"]), 2)

    # (c) whitespace and line wraps
    def test_c_quote_wrapped_across_lines(self):
        r = find_missing_quotes('"the cat\nsat on the mat"', "the cat sat on the mat")
        self.assertEqual((r["missing"], r["status"]), ([], "ALL_FOUND"))

    def test_c_extra_spaces_in_report_or_source(self):
        r = find_missing_quotes('"the cat   sat on\tthe mat"', "the cat sat on the mat")
        self.assertEqual(r["status"], "ALL_FOUND")
        r = find_missing_quotes('"the cat sat on the mat"', "the  cat\r\nsat on   the mat")
        self.assertEqual(r["status"], "ALL_FOUND")

    # (d) / (e) numbers are never skipped
    def test_d_changed_number_is_missing_not_skipped(self):
        r = find_missing_quotes('"37%"', PILOT)
        self.assertEqual(r["missing"], ["37%"])
        self.assertEqual(r["skipped"], [])
        self.assertEqual(r["status"], "MISSING")

    def test_e_same_number_is_found(self):
        r = find_missing_quotes('"27%"', PILOT)
        self.assertEqual((r["checked"], r["missing"], r["skipped"], r["status"]), (["27%"], [], [], "ALL_FOUND"))

    def test_e_one_digit_span_is_checked_too(self):
        r = find_missing_quotes('"5"', "There were 5 cats.")
        self.assertEqual((r["checked"], r["status"]), (["5"], "ALL_FOUND"))
        r = find_missing_quotes('"3"', "There were 5 cats.")
        self.assertEqual((r["missing"], r["status"]), (["3"], "MISSING"))

    # (f) min_len still works for spans with no digit
    def test_f_short_span_without_digit_is_still_skipped_with_reason(self):
        r = find_missing_quotes('"ok" and "yes"', "ok yes")
        self.assertEqual(r["skipped"], [("ok", "too short"), ("yes", "too short")])
        self.assertEqual((r["checked"], r["missing"], r["status"]), ([], [], "NOTHING_CHECKED"))

    # guards: matching is still exact and literal after normalising
    def test_guard_case_still_counts(self):
        r = find_missing_quotes('"the cat sat"', "The cat sat down")
        self.assertEqual((r["missing"], r["status"]), (["the cat sat"], "MISSING"))

    def test_guard_punctuation_still_counts(self):
        r = find_missing_quotes('"hello, world"', "hello world")
        self.assertEqual(r["status"], "MISSING")
        r = find_missing_quotes('"hello world"', "hello, world")
        self.assertEqual(r["status"], "MISSING")

    def test_guard_missing_span_is_shown_as_the_writer_typed_it(self):
        r = find_missing_quotes('"it\u2019s not   here"', "nothing")
        self.assertEqual(r["missing"], ["it\u2019s not   here"])


if __name__ == "__main__":
    unittest.main()
