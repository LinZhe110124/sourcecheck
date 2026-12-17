"""Tests for the per-claim runner (src/sourcecheck/run_claims.py). Temp folders only.
First draft of the runner and of this file: Claude Code (free model), 2026-12-08. The draft's tests had
3 problems (an undefined variable, a call that exits before assertRaises, a retry rule that did not rewrite an
unchanged missing claim); the draft runner also printed the wrong file name and hid errors. I rewrote this
file (HF-9) and the runner (HF-10). The draft is kept in the practice plan's claude/raw/ folder."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.run_claims import claim_id, main, run  # noqa: E402

REPORT = ('"alpha one" is here. "beta two" is here. "gamma three" is not in the source. '
          '"delta four" is here. "epsilon five" is here.')
SOURCE = "alpha one, beta two, delta four and epsilon five are all in this source."
SOURCE_FIXED = SOURCE + " Also gamma three."


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class RunnerBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.report = os.path.join(self.tmp.name, "report.txt")
        self.source = os.path.join(self.tmp.name, "source.txt")
        self.out = os.path.join(self.tmp.name, "claims")
        self.write(self.report, REPORT)
        self.write(self.source, SOURCE)

    def write(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def claim(self, span):
        return os.path.join(self.out, claim_id(span) + ".json")

    def load(self, span):
        with open(self.claim(span), encoding="utf-8") as f:
            return json.load(f)

    def cli(self, argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = main(argv)
        return rc, err.getvalue()


class TestFirstRun(RunnerBase):
    def test_writes_five_files_four_found_one_missing(self):
        counts = run(self.report, self.source, self.out)
        self.assertEqual(counts, {"written": 5, "retried": 0, "untouched": 0})
        self.assertEqual(len(os.listdir(self.out)), 5)
        statuses = {s: self.load(s)["status"] for s in
                    ("alpha one", "beta two", "gamma three", "delta four", "epsilon five")}
        self.assertEqual(statuses["gamma three"], "missing")
        self.assertEqual(sum(1 for v in statuses.values() if v == "found"), 4)

    def test_second_normal_run_changes_nothing(self):
        run(self.report, self.source, self.out)
        before = {f: sha(os.path.join(self.out, f)) for f in os.listdir(self.out)}
        counts = run(self.report, self.source, self.out)
        self.assertEqual(counts["written"], 0)
        after = {f: sha(os.path.join(self.out, f)) for f in os.listdir(self.out)}
        self.assertEqual(before, after)

    def test_same_span_twice_is_one_file(self):
        self.write(self.report, '"alpha one" and again "alpha one".')
        run(self.report, self.source, self.out)
        self.assertEqual(len(os.listdir(self.out)), 1)


class TestRetry(RunnerBase):
    def test_retry_redoes_only_the_failed_claim(self):
        run(self.report, self.source, self.out)
        passed = ("alpha one", "beta two", "delta four", "epsilon five")
        before = {s: sha(self.claim(s)) for s in passed}
        old_stamp = self.load("gamma three")["checked_at"]
        time.sleep(1.1)
        self.write(self.source, SOURCE_FIXED)  # only the failed span's source changes
        counts = run(None, self.source, self.out, retry_failed=True)
        self.assertEqual(counts, {"written": 0, "retried": 1, "untouched": 4})
        self.assertEqual({s: sha(self.claim(s)) for s in passed}, before)  # 4 passes byte-identical
        fixed = self.load("gamma three")
        self.assertEqual(fixed["status"], "found")
        self.assertNotEqual(fixed["checked_at"], old_stamp)

    def test_retry_with_same_source_still_rewrites_the_missing_file(self):
        # Draft bug: an unchanged "missing" claim was left alone, so no new timestamp.
        run(self.report, self.source, self.out)
        before = sha(self.claim("gamma three"))
        old_stamp = self.load("gamma three")["checked_at"]
        time.sleep(1.1)
        counts = run(None, self.source, self.out, retry_failed=True)
        self.assertEqual(counts["retried"], 1)
        self.assertEqual(self.load("gamma three")["status"], "missing")
        self.assertNotEqual(self.load("gamma three")["checked_at"], old_stamp)
        self.assertNotEqual(sha(self.claim("gamma three")), before)

    def test_retry_never_opens_a_passed_file_for_writing(self):
        run(self.report, self.source, self.out)
        os.chmod(self.claim("alpha one"), 0o444)  # read-only: a write would raise
        self.addCleanup(os.chmod, self.claim("alpha one"), 0o644)
        run(None, self.source, self.out, retry_failed=True)

    def test_retry_marks_unwrappable_span_as_error_not_pass(self):
        os.makedirs(self.out)
        bad = "has a \u201d inside"
        with open(self.claim(bad), "w", encoding="utf-8") as f:
            json.dump({"id": claim_id(bad), "span": bad, "status": "missing", "reason": "",
                       "checked_at": "x"}, f)
        run(None, self.source, self.out, retry_failed=True)
        self.assertEqual(self.load(bad)["status"], "error")


class TestFailLoud(RunnerBase):
    def test_non_utf8_source_returns_2_and_names_the_file(self):
        with open(self.source, "wb") as f:
            f.write(b"caf\xe9 \xff\xfe")
        rc, err = self.cli(["--report", self.report, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 2)
        self.assertIn("ERROR: cannot read " + self.source, err)
        self.assertFalse(os.path.isdir(self.out) and os.listdir(self.out))  # nothing written, no fake pass

    def test_missing_report_returns_2_and_names_the_report(self):
        missing = os.path.join(self.tmp.name, "nope.txt")
        rc, err = self.cli(["--report", missing, "--source", self.source, "--out", self.out])
        self.assertEqual(rc, 2)
        self.assertIn("ERROR: cannot read " + missing, err)

    def test_missing_source_in_retry_mode_returns_2(self):
        missing = os.path.join(self.tmp.name, "nosource.txt")
        rc, err = self.cli(["--source", missing, "--out", self.out, "--retry-failed"])
        self.assertEqual(rc, 2)
        self.assertIn("ERROR: cannot read " + missing, err)

    def test_normal_mode_without_report_returns_2(self):
        rc, err = self.cli(["--source", self.source, "--out", self.out])
        self.assertEqual(rc, 2)
        self.assertIn("--report", err)


if __name__ == "__main__":
    unittest.main()
