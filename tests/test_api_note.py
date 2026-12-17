"""M4 (v6, QA flag / review): find_missing_quotes() must return the unquoted-claims note as a field
in its API result, not only in printed output. Written BEFORE the fix (test-first).
Least-breaking shape: the function already returns a dict (checked, missing, skipped, status). A new
key `note` is added, holding the UNQUOTED_NOTE constant. Existing callers that read those keys stay
valid. Required case: an ALL_FOUND result still carries the note field."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes  # noqa: E402
from sourcecheck.status import UNQUOTED_NOTE  # noqa: E402


class TestApiNoteField(unittest.TestCase):
    def test_all_found_result_carries_the_note_field(self):
        r = find_missing_quotes('"the sky is blue today"', "the sky is blue today")
        self.assertEqual(r["status"], "ALL_FOUND")
        self.assertIsInstance(r, dict)
        self.assertIn("note", r)
        self.assertEqual(r["note"], UNQUOTED_NOTE)

    def test_note_is_present_for_every_status(self):
        cases = {
            "ALL_FOUND": ('"the sky is blue today"', "the sky is blue today"),
            "MISSING": ('"this quote is invented text"', "none of those words"),
            "NOTHING_CHECKED": ("no quote marks at all here", "anything"),
            "FOUND_WITH_SKIPS": ('"the sky is blue today" and "ok"', "the sky is blue today ok"),
        }
        for status, (rep, src) in cases.items():
            with self.subTest(status=status):
                r = find_missing_quotes(rep, src)
                self.assertEqual(r["status"], status)
                self.assertEqual(r["note"], UNQUOTED_NOTE)

    def test_existing_keys_are_still_present(self):
        r = find_missing_quotes('"the sky is blue today"', "the sky is blue today")
        for key in ("checked", "missing", "skipped", "status", "note"):
            self.assertIn(key, r)
        self.assertEqual(r["checked"], ["the sky is blue today"])
        self.assertEqual(r["missing"], [])
        self.assertEqual(r["skipped"], [])


if __name__ == "__main__":
    unittest.main()
