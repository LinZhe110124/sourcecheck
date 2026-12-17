"""N1 (v6, review decision): unescape ONLY entities that end in a semicolon (named `&name;`,
decimal `&#123;`, hex `&#x1F;`). Legacy no-semicolon forms such as `&para=2` stay literal.
Written BEFORE the fix (test-first). Reason: real sources include URLs with query strings like
`&para=2`, so loose unescaping can turn a non-match into a false FOUND; a strict checker prefers
a false MISSING over a false FOUND. The v5 cases still hold: `PM&nbsp;Eastern` vs `PM Eastern` is
FOUND, and `&amp;nbsp;` still stays the text `&nbsp;`."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes, normalise  # noqa: E402


class TestStrictEntities(unittest.TestCase):
    def test_legacy_para_without_semicolon_in_query_string_is_missing(self):
        # The required case: quote "¶=2" against source "&para=2" is MISSING, not a false FOUND.
        r = find_missing_quotes('"¶=2"', "&para=2")
        self.assertEqual(r["status"], "MISSING")
        self.assertEqual(r["missing"], ["¶=2"])
        self.assertEqual(normalise("&para=2"), "&para=2")

    def test_nbsp_with_semicolon_still_matches_plain_space(self):
        r = find_missing_quotes('"PM Eastern"', "Starts 5 PM&nbsp;Eastern time")
        self.assertEqual(r["status"], "ALL_FOUND")
        self.assertEqual(r["checked"], ["PM Eastern"])

    def test_amp_nbsp_still_stays_nbsp_text(self):
        # One pass only: "&amp;nbsp;" becomes the TEXT "&nbsp;", not a space.
        self.assertEqual(normalise("PM&amp;nbsp;Eastern"), "PM&nbsp;Eastern")
        # The same written form on both sides still matches (both become "PM&nbsp;Eastern").
        r = find_missing_quotes('"PM&amp;nbsp;Eastern"', "PM&amp;nbsp;Eastern")
        self.assertEqual(r["status"], "ALL_FOUND")
        # A real &nbsp; entity in the quote is a space; it must not match the text "&nbsp;".
        r = find_missing_quotes('"PM&nbsp;Eastern"', "PM&amp;nbsp;Eastern")
        self.assertEqual(r["status"], "MISSING")

    def test_named_and_numeric_entities_with_semicolon_still_unescape(self):
        self.assertEqual(normalise("Tom &amp; Jerry"), "Tom & Jerry")
        self.assertEqual(normalise("it&#39;s"), "it's")
        self.assertEqual(normalise("a&#160;b"), "a b")
        self.assertEqual(normalise("a&#xA0;b"), "a b")
        r = find_missing_quotes('"Tom & Jerry"', "Tom &amp; Jerry")
        self.assertEqual(r["status"], "ALL_FOUND")

    def test_other_legacy_no_semicolon_forms_stay_literal(self):
        self.assertEqual(normalise("&copy2020"), "&copy2020")
        self.assertEqual(normalise("PM&nbspEastern"), "PM&nbspEastern")
        self.assertEqual(normalise("x&#160y"), "x&#160y")
        self.assertEqual(normalise("x&#xA0y"), "x&#xA0y")
        r = find_missing_quotes('"©2020"', "years &copy2020")
        self.assertEqual(r["status"], "MISSING")

    def test_url_query_string_is_not_a_false_found(self):
        # Previous character is a letter, not a digit, so the number-boundary rule cannot hide a false FOUND.
        r = find_missing_quotes('"¶=2"', "https://example.com/page?name=foo&para=2&x=3")
        self.assertEqual(r["status"], "MISSING")

    def test_para_with_a_semicolon_does_unescape(self):
        r = find_missing_quotes('"¶=2"', "see &para;=2 in the notes")
        self.assertEqual(r["status"], "ALL_FOUND")


if __name__ == "__main__":
    unittest.main()
