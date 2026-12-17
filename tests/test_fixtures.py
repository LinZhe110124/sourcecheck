"""Fixture tests: one report + source pair per trap (tests/fixtures/NAME/).
First draft: Claude Code (free model), 2026-12-08, raw text kept in the practice-plan claude/raw/ folder.
Hand-fixes (HF-7, HF-8) after the draft failed 2 tests on the real matcher (log: claude/raw/t5-draft-run.log):
 - HF-7: the draft expected skipped marks named "curly"/"straight"; the matcher returns the mark characters.
 - HF-8: the draft expected status MISSING for an unclosed quote; at the time the real status was ALL_FOUND.
   That is fixed: an unclosed mark with a found quote is FOUND_WITH_SKIPS (see tests/test_status_skips.py).
The decode-error fixture is tested in test_run_claims_fixtures.py (it needs the runner).
"""
import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.matching import find_missing_quotes
FIX = os.path.join(os.path.dirname(__file__), "fixtures")

class TestFixtures(unittest.TestCase):
    def load(self, name):
        report_path = os.path.join(FIX, name, "report.txt")
        source_path = os.path.join(FIX, name, "source.txt")
        with open(report_path, 'r', encoding='utf-8') as f:
            report = f.read()
        with open(source_path, 'r', encoding='utf-8') as f:
            source = f.read()
        return find_missing_quotes(report, source)

    def test_straight(self):
        result = self.load('straight')
        self.assertEqual(result['checked'], ["the cat sat on the mat"])
        self.assertEqual(result['missing'], ["dogs can fly over mountains"])
        self.assertEqual(result['skipped'], [])
        self.assertEqual(result['status'], "MISSING")

    def test_curly(self):
        result = self.load('curly')
        self.assertEqual(result['checked'], ["the cat sat on the mat"])
        self.assertEqual(result['missing'], ["dogs can fly over mountains"])
        self.assertEqual(result['skipped'], [])
        self.assertEqual(result['status'], "MISSING")

    def test_mixed(self):
        result = self.load('mixed')
        self.assertEqual(result['checked'], [])
        self.assertEqual(result['missing'], [])
        self.assertEqual(result['status'], "NOTHING_CHECKED")
        self.assertEqual(result['skipped'], [('"', "unclosed quote mark"), ("\u201c", "unclosed quote mark")])

    def test_zero_quotes(self):
        result = self.load('zero_quotes')
        self.assertEqual(result['status'], "NOTHING_CHECKED")
        self.assertNotEqual(result['status'], "ALL_FOUND")
        self.assertEqual(result['checked'], [])

    def test_too_short(self):
        result = self.load('too_short')
        self.assertEqual(result['skipped'], [("ok", "too short"), ("yes", "too short")])
        self.assertEqual(result['status'], "NOTHING_CHECKED")

    def test_cjk(self):
        result = self.load('cjk')
        self.assertEqual(result['checked'], ["量子计算机已经出现"])
        self.assertEqual(result['missing'], ["火星上有一座城市"])
        self.assertEqual(result['skipped'], [("量子", "too short")])
        self.assertEqual(result['status'], "MISSING")

    def test_unbalanced(self):
        result = self.load('unbalanced')
        self.assertEqual(result['skipped'], [('"', "unclosed quote mark")])
        self.assertEqual(result['checked'], ["the cat sat on the mat"])
        self.assertEqual(result['missing'], [])
        self.assertEqual(result['status'], "FOUND_WITH_SKIPS")

    def test_nested(self):
        result = self.load('nested')
        self.assertEqual(result['missing'], ["she told me ", " last week"])
        self.assertEqual(result['checked'], [])
        self.assertEqual(result['status'], "MISSING")

    def test_single_quotes_are_not_checked_and_say_nothing(self):
        # KNOWN LIMIT (found 2026-12-08): 'single quoted' text is ignored with NO skip line. Status is NOTHING_CHECKED.
        result = find_missing_quotes("He said 'the cat sat on the mat' today.", "the cat sat on the mat")
        self.assertEqual(result['status'], "NOTHING_CHECKED")
        self.assertEqual(result['skipped'], [])

    def test_line_break_inside_a_quote_now_matches_a_space(self):
        # CHANGED 2026-12-08: whitespace is normalised before matching (tests/test_normalise.py has the full set).
        report = 'He said "the cat\nsat on the mat" today.'
        self.assertEqual(find_missing_quotes(report, "the cat sat on the mat")['checked'], ["the cat\nsat on the mat"])

    # FIXED 2026-12-08: status is now FOUND_WITH_SKIPS (tests/test_status_skips.py)
    def test_unclosed_mark_must_not_say_all_found(self):
        # FIXED: status is FOUND_WITH_SKIPS when something was skipped and nothing is missing.
        result = self.load('unbalanced')
        self.assertTrue(result['skipped'])  # so this fails only for the intended reason
        self.assertNotEqual(result['status'], "ALL_FOUND")