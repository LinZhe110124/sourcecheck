"""A bad --runs-dir (for example an existing file) must give a clean ERROR line and exit 2, never a traceback.
Temp folders only; no network. Added in the QA fix pass, 2026-12-17."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from sourcecheck import citeexist as ce  # noqa: E402
from sourcecheck import sourcecheck as sc  # noqa: E402

DEMO = os.path.join(ROOT, "examples", "demo")


def call(fn, args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fn(args)
    return code, out.getvalue(), err.getvalue()


class TestRunsDirErrors(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.bad = os.path.join(self.d, "afile")
        with open(self.bad, "w", encoding="utf-8") as f:
            f.write("not a folder\n")

    def cite_args(self, runs):
        return ["--citations", os.path.join(DEMO, "citations.txt"),
                "--bibliography", os.path.join(DEMO, "bibliography.json"), "--runs-dir", runs]

    def combined_args(self, runs, report=None):
        return ["--report", report or os.path.join(DEMO, "report.txt"), "--source", os.path.join(DEMO, "source.txt"),
                "--citations", os.path.join(DEMO, "citations.txt"),
                "--bibliography", os.path.join(DEMO, "bibliography.json"), "--runs-dir", runs]

    def assert_clean(self, code, err):
        self.assertEqual(code, 2)
        self.assertIn("ERROR [runs_dir_not_writable]", err)
        self.assertIn(self.bad, err)
        self.assertIn("check first", err)
        self.assertNotIn("Traceback", err)

    def test_citeexist_runs_dir_is_a_file(self):
        code, _, err = call(ce.main, self.cite_args(self.bad))
        self.assert_clean(code, err)

    def test_citeexist_runs_dir_under_a_file(self):
        code, _, err = call(ce.main, self.cite_args(os.path.join(self.bad, "sub")))
        self.assertEqual(code, 2)
        self.assertIn("ERROR [runs_dir_not_writable]", err)

    def test_combined_runs_dir_is_a_file(self):
        code, _, err = call(sc.main, self.combined_args(self.bad))
        self.assert_clean(code, err)

    def test_combined_input_error_and_bad_runs_dir_both_reported(self):
        code, out, err = call(sc.main, self.combined_args(self.bad, report=os.path.join(self.d, "missing.txt")))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("ERROR [unreadable_file]", err)
        self.assertIn("ERROR [runs_dir_not_writable]", err)
        self.assertNotIn("Traceback", err)

    def test_good_runs_dir_still_exit_0(self):
        good = os.path.join(self.d, "runs")
        code, _, err = call(sc.main, self.combined_args(good))
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(os.path.isfile(os.path.join(good, "last-run.md")))
        code, _, err = call(ce.main, self.cite_args(good))
        self.assertEqual((code, err), (0, ""))

    def test_bad_runs_dir_file_is_not_changed(self):
        call(ce.main, self.cite_args(self.bad))
        with open(self.bad, encoding="utf-8") as f:
            self.assertEqual(f.read(), "not a folder\n")


if __name__ == "__main__":
    unittest.main()
