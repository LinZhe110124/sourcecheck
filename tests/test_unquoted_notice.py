"""B2 (QA blind run, 2026-12-08; T2 decision 4): a false sentence OUTSIDE any quote marks in an ALL_FOUND
report still printed "result: ALL_FOUND" with no notice. Written BEFORE the fix (test-first).
After the fix the notice line sits directly under the overall result line in the status block, on the terminal
and in runs/last-run.md and the history file, for every result (not only ALL_FOUND). A FAILED run has no result
(no check ran), so it gets no notice. Status behaviour (FOUND_WITH_SKIPS and the rest) must not change."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.run_claims import main  # noqa: E402

NOTE = "note: only quoted text is checked; sentences without quotation marks (unquoted claims) are not checked."


class TestUnquotedNotice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.d = d
        self.report = os.path.join(d, "r.txt")
        self.source = os.path.join(d, "s.txt")
        self.out = os.path.join(d, "runs", "claims")
        self.last = os.path.join(d, "runs", "last-run.md")

    def write(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def go(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = main(argv)
        return rc, out.getvalue(), err.getvalue()

    def run_report(self, report, source):
        self.write(self.report, report)
        self.write(self.source, source)
        return self.go(["--report", self.report, "--source", self.source, "--out", self.out])

    def read_last(self):
        with open(self.last, encoding="utf-8") as f:
            return f.read()

    def test_all_found_with_false_unquoted_sentence_shows_notice_on_terminal(self):
        rc, out, _ = self.run_report('The moon is made of cheese. The author wrote "the sky is blue today".',
                                     "the sky is blue today")
        self.assertEqual(rc, 0)
        lines = out.splitlines()
        self.assertIn("result: ALL_FOUND", lines)
        self.assertEqual(lines[lines.index("result: ALL_FOUND") + 1], NOTE)

    def test_notice_is_directly_under_result_in_last_run_md(self):
        self.run_report('Cheese is a planet. He said "the sky is blue today".', "the sky is blue today")
        lines = self.read_last().splitlines()
        i = lines.index("- result: ALL_FOUND")
        self.assertEqual(lines[i + 1], "- " + NOTE)

    def test_notice_is_in_the_history_file_too(self):
        self.run_report('"the sky is blue today"', "the sky is blue today")
        hist = os.path.join(self.d, "runs", "history")
        names = os.listdir(hist)
        self.assertEqual(len(names), 1)
        with open(os.path.join(hist, names[0]), encoding="utf-8") as f:
            self.assertIn("- " + NOTE, f.read().splitlines())

    def test_notice_for_every_result_value(self):
        cases = {
            "MISSING": ('"this quote is invented text"', "none of those words"),
            "NOTHING_CHECKED": ("no quote marks at all here", "anything"),
            "FOUND_WITH_SKIPS": ('"the sky is blue today" and "ok"', "the sky is blue today ok"),
            "ALL_FOUND": ('"the sky is blue today"', "the sky is blue today"),
        }
        for result, (rep, src) in cases.items():
            with self.subTest(result=result):
                out_dir = os.path.join(self.d, "runs", "claims-" + result)
                self.write(self.report, rep)
                self.write(self.source, src)
                rc, out, _ = self.go(["--report", self.report, "--source", self.source, "--out", out_dir])
                self.assertEqual(rc, 0)
                lines = out.splitlines()
                self.assertIn("result: " + result, lines)
                self.assertEqual(lines[lines.index("result: " + result) + 1], NOTE)
                last = open(os.path.join(self.d, "runs", "last-run.md"), encoding="utf-8").read().splitlines()
                self.assertEqual(last[last.index("- result: " + result) + 1], "- " + NOTE)

    def test_retry_failed_also_shows_notice(self):
        self.run_report('"the sky is blue today"', "the sky is blue today")
        rc, out, _ = self.go(["--source", self.source, "--out", self.out, "--retry-failed"])
        self.assertEqual(rc, 0)
        lines = out.splitlines()
        self.assertEqual(lines[lines.index("result: ALL_FOUND") + 1], NOTE)

    def test_failed_run_has_no_result_and_no_notice(self):
        rc, out, err = self.go(["--report", os.path.join(self.d, "nope.txt"), "--source", self.source,
                                "--out", self.out])
        self.assertEqual(rc, 2)
        self.assertNotIn("note:", out)
        self.assertIn("- run: FAILED", self.read_last())
        self.assertNotIn("note:", self.read_last())

    def test_status_values_are_unchanged(self):
        from sourcecheck.matching import find_missing_quotes
        self.assertEqual(find_missing_quotes('"the sky is blue today" and "ok"', "the sky is blue today ok")["status"],
                         "FOUND_WITH_SKIPS")
        self.assertEqual(find_missing_quotes('"the sky is blue today"', "the sky is blue today")["status"],
                         "ALL_FOUND")


if __name__ == "__main__":
    unittest.main()
