"""B1 (QA blind run, 2026-12-08): a saved Devpost HTML page has "PM&nbsp;Eastern" in it. A true quote
"PM Eastern" came back MISSING. Written BEFORE the fix (test-first).
After the fix: html.unescape runs on the quote AND the source BEFORE the usual normalising, and a no-break
space (U+00A0) or other Unicode space counts as whitespace. HTML tags are NOT removed (not decided), so a
quote split by a tag can still be MISSING; one test pins that."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes, normalise  # noqa: E402
from sourcecheck.run_claims import main  # noqa: E402


class TestHtmlEntities(unittest.TestCase):
    def test_nbsp_entity_in_source_matches_plain_space_quote(self):
        r = find_missing_quotes('The talk is at 5 "PM Eastern" today.', "Starts 5 PM&nbsp;Eastern time")
        self.assertEqual(r["missing"], [])
        self.assertEqual(r["checked"], ["PM Eastern"])
        self.assertEqual(r["status"], "ALL_FOUND")

    def test_numeric_nbsp_entities_in_source(self):
        for ent in ("&#160;", "&#xA0;", "&#xa0;"):
            r = find_missing_quotes('"PM Eastern"', "Starts 5 PM" + ent + "Eastern time")
            self.assertEqual(r["status"], "ALL_FOUND", ent)

    def test_real_nbsp_character_in_source_is_whitespace(self):
        r = find_missing_quotes('"PM Eastern"', "Starts 5 PM\u00a0Eastern time")
        self.assertEqual(r["status"], "ALL_FOUND")

    def test_other_unicode_spaces_are_whitespace(self):
        for ch in ("\u2009", "\u202f", "\u3000", "\u2003"):
            r = find_missing_quotes('"PM Eastern"', "Starts 5 PM" + ch + "Eastern time")
            self.assertEqual(r["status"], "ALL_FOUND", repr(ch))

    def test_entity_in_the_quote_is_unescaped_too(self):
        r = find_missing_quotes('"PM&nbsp;Eastern"', "Starts 5 PM Eastern time")
        self.assertEqual(r["status"], "ALL_FOUND")

    def test_ampersand_entity_matches_plain_ampersand(self):
        r = find_missing_quotes('"Tom & Jerry show"', "The Tom &amp; Jerry show begins")
        self.assertEqual(r["status"], "ALL_FOUND")

    def test_named_entity_for_quote_marks_in_source(self):
        r = find_missing_quotes('"she said hello"', "she said hello")
        self.assertEqual(r["status"], "ALL_FOUND")
        r = find_missing_quotes('"it\'s fine"', "it&#39;s fine")
        self.assertEqual(r["status"], "ALL_FOUND")

    def test_normalise_function_directly(self):
        self.assertEqual(normalise("PM&nbsp;Eastern"), "PM Eastern")
        self.assertEqual(normalise("a\u00a0\u00a0b"), "a b")

    def test_unescape_runs_once_only(self):
        # "&amp;nbsp;" is the TEXT "&nbsp;" on the page, not a space. It must not become a space.
        self.assertEqual(normalise("PM&amp;nbsp;Eastern"), "PM&nbsp;Eastern")

    def test_a_real_difference_is_still_missing(self):
        r = find_missing_quotes('"PM Pacific"', "Starts 5 PM&nbsp;Eastern time")
        self.assertEqual(r["status"], "MISSING")
        self.assertEqual(r["missing"], ["PM Pacific"])

    def test_digit_boundary_still_applies_after_unescape(self):
        r = find_missing_quotes('"27"', "grew 127&nbsp;percent")
        self.assertEqual(r["status"], "MISSING")

    def test_html_tags_are_not_removed_so_a_split_quote_is_missing(self):
        # Pinned limit (tags are not stripped; not decided): the quote is split by a tag.
        r = find_missing_quotes('"PM Eastern"', "Starts 5 PM<b>Eastern</b> time")
        self.assertEqual(r["status"], "MISSING")

    def test_end_to_end_saved_html_source_file(self):
        with tempfile.TemporaryDirectory() as d:
            rep = os.path.join(d, "r.txt")
            src = os.path.join(d, "s.html")
            with open(rep, "w", encoding="utf-8") as f:
                f.write('The event runs at 7 "PM Eastern" on Friday.')
            with open(src, "w", encoding="utf-8") as f:
                f.write("<html><body><p>7 PM&nbsp;Eastern on Friday</p></body></html>")
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                rc = main(["--report", rep, "--source", src, "--out", os.path.join(d, "runs", "claims")])
            self.assertEqual(rc, 0)
            self.assertIn("result: ALL_FOUND", out.getvalue())


if __name__ == "__main__":
    unittest.main()
