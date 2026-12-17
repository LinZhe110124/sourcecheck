"""Integration tests: SourceCheck = QuoteCheck + CiteExist (src/sourcecheck/sourcecheck.py).
Temp folders only; no network. GenHacks restart."""
import contextlib
import hashlib
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from sourcecheck import sourcecheck as sc  # noqa: E402

DEMO = os.path.join(ROOT, "examples", "demo")
FIX = os.path.join(ROOT, "tests", "fixtures")
SCRIPT = os.path.join(ROOT, "src", "sourcecheck", "sourcecheck.py")


def demo_args(**over):
    a = {"report": os.path.join(DEMO, "report.txt"), "source": os.path.join(DEMO, "source.txt"),
         "citations": os.path.join(DEMO, "citations.txt"), "bibliography": os.path.join(DEMO, "bibliography.json")}
    a.update(over)
    return ["--" + k.replace("_", "-") + "=" + v for k, v in a.items()]


def call(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sc.main(args)
    return code, out.getvalue(), err.getvalue()


def tree_hashes(root):
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            p = os.path.join(d, f)
            with open(p, "rb") as h:
                out[os.path.relpath(p, root)] = hashlib.sha256(h.read()).hexdigest()
    return out


class TestCombinedStatus(unittest.TestCase):
    def test_table(self):
        cases = [
            ("ALL_FOUND", "ALL_MATCH", "ALL_CLEAR"),
            ("MISSING", "ALL_MATCH", "PROBLEMS_FOUND"),
            ("ALL_FOUND", "PROBLEMS_FOUND", "PROBLEMS_FOUND"),
            ("NOTHING_CHECKED", "ALL_MATCH", "NOTHING_CHECKED"),
            ("ALL_FOUND", "NOTHING_CHECKED", "NOTHING_CHECKED"),
            ("NOTHING_CHECKED", "NOTHING_CHECKED", "NOTHING_CHECKED"),
            ("MISSING", "NOTHING_CHECKED", "PROBLEMS_FOUND"),
            ("FOUND_WITH_SKIPS", "ALL_MATCH", "CHECKED_WITH_SKIPS"),
            ("ALL_FOUND", "CHECKED_WITH_SKIPS", "CHECKED_WITH_SKIPS"),
        ]
        for q, c, want in cases:
            with self.subTest(q=q, c=c):
                self.assertEqual(sc.combined_status(q, c), want)


class TestCombinedRun(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(socket, "socket", side_effect=AssertionError("network call attempted"))
        p.start()
        self.addCleanup(p.stop)
        self.d = tempfile.mkdtemp()

    def write(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def test_demo_inputs_show_planted_problems(self):
        code, out, err = call(demo_args())
        self.assertEqual((code, err), (0, ""))
        self.assertIn('MISSING: "the dog barked all night"', out)
        self.assertIn('MISSING: "37%"', out)
        self.assertIn("quotecheck result: MISSING", out)
        self.assertIn("DOI_TITLE_MISMATCH", out)
        self.assertIn("DOI_NOT_IN_FIXTURE", out)
        self.assertIn("SKIPPED: no \"|\" separator", out)
        self.assertIn("citeexist result: PROBLEMS_FOUND", out)
        self.assertIn("SourceCheck combined result: PROBLEMS_FOUND", out)
        self.assertIn("only quoted text is checked", out)

    def test_all_good_inputs_are_all_clear(self):
        rep = self.write("r.txt", 'It says "the cat sat on the mat".')
        code, out, _ = call(demo_args(report=rep, citations=os.path.join(FIX, "citations_all.txt")))
        self.assertEqual(code, 0)
        self.assertIn("quotecheck result: ALL_FOUND", out)
        self.assertIn("citeexist result: ALL_MATCH", out)
        self.assertIn("SourceCheck combined result: ALL_CLEAR", out)

    def test_zero_quotes_never_all_clear(self):
        rep = self.write("r.txt", "No quotation marks here at all.")
        code, out, _ = call(demo_args(report=rep, citations=os.path.join(FIX, "citations_all.txt")))
        self.assertEqual(code, 0)
        self.assertIn("quotecheck result: NOTHING_CHECKED", out)
        self.assertIn("SourceCheck combined result: NOTHING_CHECKED", out)
        self.assertNotIn("ALL_CLEAR", out)

    def test_empty_citations_never_all_clear(self):
        rep = self.write("r.txt", 'It says "the cat sat on the mat".')
        cit = self.write("c.txt", "\n")
        code, out, _ = call(demo_args(report=rep, citations=cit))
        self.assertEqual(code, 0)
        self.assertIn("citeexist result: NOTHING_CHECKED", out)
        self.assertIn("SourceCheck combined result: NOTHING_CHECKED", out)

    def test_each_missing_input_exit_2_names_file(self):
        for key in ("report", "source", "citations", "bibliography"):
            missing = os.path.join(self.d, "missing-" + key)
            code, out, err = call(demo_args(**{key: missing}))
            with self.subTest(key=key):
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("ERROR [unreadable_file]", err)
                self.assertIn(missing, err)
                self.assertIn("check first", err)
                self.assertNotIn("bibliography missing-", err)

    def test_bad_fixture_exit_2(self):
        bad = self.write("bad.json", '{"doi": "x"}')
        code, out, err = call(demo_args(bibliography=bad))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("ERROR [invalid_fixture]", err)
        self.assertIn(bad, err)

    def test_non_utf8_source_exit_2(self):
        p = os.path.join(self.d, "bad-source.txt")
        with open(p, "wb") as f:
            f.write(b"abc \xff")
        code, _, err = call(demo_args(source=p))
        self.assertEqual(code, 2)
        self.assertIn("not valid UTF-8", err)

    def test_failed_run_recorded_only_with_runs_dir(self):
        runs = os.path.join(self.d, "runs")
        code, _, _ = call(demo_args(report=os.path.join(self.d, "none.txt")) + ["--runs-dir", runs])
        self.assertEqual(code, 2)
        with open(os.path.join(runs, "last-run.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("run: FAILED", text)
        self.assertNotIn("result:", text)

    def test_json_mode(self):
        code, out, _ = call(demo_args() + ["--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["combined"], "PROBLEMS_FOUND")
        self.assertEqual(data["quotes"]["status"], "MISSING")

    def test_cli_subprocess_twice_identical_and_tree_unchanged(self):
        before = tree_hashes(ROOT)
        outs = []
        for _ in range(2):
            p = subprocess.run([sys.executable, "-B", SCRIPT] + demo_args(), capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(p.returncode, 0, p.stderr)
            outs.append(p.stdout)
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(tree_hashes(ROOT), before)


if __name__ == "__main__":
    unittest.main()
