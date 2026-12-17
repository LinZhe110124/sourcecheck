"""last-run.md (overwritten) vs runs/history/ (appended), and fail-loud file errors. Temp folders only."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.run_claims import main  # noqa: E402


class TestLastRunAndHistory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.report, self.source = os.path.join(d, "r.txt"), os.path.join(d, "s.txt")
        self.out = os.path.join(d, "runs", "claims")
        self.last = os.path.join(d, "runs", "last-run.md")
        self.hist = os.path.join(d, "runs", "history")
        with open(self.report, "w", encoding="utf-8") as f:
            f.write('"alpha one" and "gamma three".')
        with open(self.source, "w", encoding="utf-8") as f:
            f.write("alpha one only")

    def go(self, argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = main(argv)
        return rc, err.getvalue()

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_two_runs_two_history_files_and_last_run_is_the_second(self):
        base = ["--report", self.report, "--source", self.source, "--out", self.out]
        self.assertEqual(self.go(base)[0], 0)
        first = self.read(self.last)
        self.assertEqual(self.go(base + ["--retry-failed"])[0], 0)
        second = self.read(self.last)
        files = sorted(os.listdir(self.hist))
        self.assertEqual(len(files), 2)
        self.assertEqual(self.read(os.path.join(self.hist, files[1])), second)   # last-run == newest history file
        self.assertNotEqual(self.read(os.path.join(self.hist, files[0])), second)  # the older one is kept as it was
        self.assertEqual(self.read(os.path.join(self.hist, files[0])), first)
        self.assertIn("mode: retry-failed", second)
        self.assertIn("run: OK", second)
        self.assertNotIn("- status: OK", second)

    def test_missing_file_run_exits_2_updates_last_run_and_is_not_a_403(self):
        base = ["--report", self.report, "--source", self.source, "--out", self.out]
        self.go(base)
        missing = os.path.join(self.tmp.name, "nothing-here.txt")
        rc, err = self.go(["--report", missing, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 2)
        last = self.read(self.last)
        self.assertIn("run: FAILED", last)
        self.assertNotIn("- status: FAILED", last)
        self.assertIn(missing, last)
        for text in (err, last):
            self.assertNotIn("403", text)
            self.assertNotIn("401", text)
        self.assertEqual(len(os.listdir(self.hist)), 2)
        self.assertTrue(sorted(os.listdir(self.hist))[1].endswith("-failed.md"))

    def test_decode_error_run_is_recorded_as_failed(self):
        with open(self.source, "wb") as f:
            f.write(b"\xff\xfe\xfa")
        rc, err = self.go(["--report", self.report, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 2)
        last = self.read(self.last)
        self.assertIn("run: FAILED", last)
        self.assertNotIn("- status: FAILED", last)
        self.assertIn("not valid UTF-8", last)
        self.assertNotIn("claims:", last)   # a failed run must not show success counts


class TestHistoryNeverOverwrites(unittest.TestCase):
    def test_same_stamp_twice_refuses_to_overwrite_history(self):
        from unittest import mock
        from sourcecheck import status
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(status, "_stamp", return_value="FIXED"):
                status.record_run(d, True, "normal", counts={"written": 1, "retried": 0, "untouched": 0})
                with self.assertRaises(FileExistsError):
                    status.record_run(d, True, "normal", counts={"written": 9, "retried": 0, "untouched": 0})
            hist = os.listdir(os.path.join(d, "history"))
            self.assertEqual(hist, ["FIXED-ok.md"])  # the first run's history file was not touched


if __name__ == "__main__":
    unittest.main()
