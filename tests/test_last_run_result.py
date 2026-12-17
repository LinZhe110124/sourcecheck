"""last-run.md must say whether the RUN worked, not whether the quotes were found (QA S1, 2026-12-08).
Written BEFORE the fix (test-first). On the old runner, last-run.md says "- status: OK" even when a quote is
MISSING or every quote was skipped (NOTHING_CHECKED), and the overall matcher status is not recorded.
After the fix: the line is "run: OK" or "run: FAILED" (did the process itself work), plus
"result: NOTHING_CHECKED | MISSING | FOUND_WITH_SKIPS | ALL_FOUND". Exit 0 still means the run worked,
not that every quote was found."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.run_claims import main  # noqa: E402


class TestLastRunShowsMatcherResult(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.report = os.path.join(d, "r.txt")
        self.source = os.path.join(d, "s.txt")
        self.out = os.path.join(d, "runs", "claims")
        self.last = os.path.join(d, "runs", "last-run.md")

    def write(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def go(self, argv):
        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = main(argv)
        return rc, err.getvalue(), out.getvalue()

    def read_last(self):
        with open(self.last, encoding="utf-8") as f:
            return f.read()

    def test_missing_claim_records_result_missing_and_never_bare_status_ok(self):
        # A quote that is not in the source: the run itself works (exit 0), the result is MISSING.
        self.write(self.report, '"this quote is invented text"')
        self.write(self.source, "the source has none of those words")
        rc, err, _ = self.go(["--report", self.report, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        last = self.read_last()
        self.assertIn("- result: MISSING", last)
        self.assertIn("- run: OK", last)
        self.assertNotIn("- status: OK", last)

    def test_nothing_checked_records_result_and_never_bare_status_ok(self):
        # Every span is too short (no digits): the run works, the result is NOTHING_CHECKED, not a pass.
        self.write(self.report, '"ok" and "yes"')
        self.write(self.source, "ok yes")
        rc, err, _ = self.go(["--report", self.report, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        last = self.read_last()
        self.assertIn("- result: NOTHING_CHECKED", last)
        self.assertIn("- run: OK", last)
        self.assertNotIn("- status: OK", last)

    def test_failed_run_says_run_failed_not_status_failed(self):
        self.write(self.source, "anything")
        missing = os.path.join(self.tmp.name, "no-such-report.txt")
        rc, err, _ = self.go(["--report", missing, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 2)
        last = self.read_last()
        self.assertIn("- run: FAILED", last)
        self.assertNotIn("- status: FAILED", last)
        self.assertNotIn("- status: OK", last)
        self.assertNotIn("- result:", last)  # no matcher result when the files could not be read

    def test_terminal_prints_the_result_line(self):
        # N2: when a run finishes, the terminal should show result: <matcher status>, not only last-run.md.
        self.write(self.report, '"this quote is invented text"')
        self.write(self.source, "the source has none of those words")
        rc, err, out = self.go(["--report", self.report, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 0)
        self.assertIn("result: MISSING", out)

    def test_missing_run_history_name_does_not_end_in_ok_md(self):
        # N3: a MISSING run must not get a history file whose name ends in -ok.md.
        self.write(self.report, '"this quote is invented text"')
        self.write(self.source, "the source has none of those words")
        rc, _, _ = self.go(["--report", self.report, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 0)
        hist = os.path.join(os.path.dirname(self.out), "history")
        names = os.listdir(hist)
        self.assertEqual(len(names), 1, names)
        name = names[0]
        self.assertFalse(name.endswith("-ok.md"), "history name still looks like a pass: " + name)
        self.assertTrue(name.endswith(".md"), name)
        self.assertIn("missing", name.lower())

    def test_retry_failed_with_no_claims_folder_writes_result_nothing_checked(self):
        # N4: --retry-failed when the claims folder does not exist must still write result: NOTHING_CHECKED.
        self.write(self.source, "anything at all")
        missing_out = os.path.join(self.tmp.name, "runs", "no-such-claims")
        self.assertFalse(os.path.exists(missing_out))
        rc, err, out = self.go(["--source", self.source, "--out", missing_out, "--retry-failed"])
        self.assertEqual(rc, 0)
        last = self.read_last()
        self.assertIn("- result: NOTHING_CHECKED", last)
        self.assertIn("- run: OK", last)
        self.assertIn("result: NOTHING_CHECKED", out)



if __name__ == "__main__":
    unittest.main()
