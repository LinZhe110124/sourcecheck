"""Checks that .gitignore and .env.example keep secrets and bytecode out of a future repo.
Uses a throwaway git repo in a temp folder. No network, no push."""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HAVE_GIT = shutil.which("git") is not None


@unittest.skipUnless(HAVE_GIT, "SKIP: git is not installed, so ignore rules were NOT checked")
class TestGitignore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        shutil.copy(os.path.join(ROOT, ".gitignore"), self.tmp)
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ignored(self, path):
        r = subprocess.run(["git", "check-ignore", "-q", path], cwd=self.tmp)
        return r.returncode == 0

    def test_secret_and_bytecode_are_ignored(self):
        for p in (".env", ".env.local", "src/sourcecheck/__pycache__/x.pyc", "a.pyc", ".claude/settings.local.json"):
            self.assertTrue(self.ignored(p), p + " should be ignored")

    def test_example_and_code_are_not_ignored(self):
        for p in (".env.example", "src/sourcecheck/matching.py", "tests/test_matching.py",
                  "references/error-map.md", "references/matching-rules.md", "scripts/demo.sh"):
            self.assertFalse(self.ignored(p), p + " must NOT be ignored")

    def test_internal_files_are_ignored(self):
        # QA pass 2026-12-17: internal team files must not ship.
        for p in ("BRIEF.md", "CLAUDE.md", "CLAUDE.md.NEW", "WORKFLOW.md", "skill.md", ".claude/README.md",
                  "plans/citeexist-PLAN.md", "runs/decode-error-run.txt", "runs-v2/run-1.log",
                  "submission/devpost-writeup.md", "references/no-shared-code.txt"):
            self.assertTrue(self.ignored(p), p + " should be ignored (internal)")


class TestEnvExample(unittest.TestCase):
    def test_only_placeholders(self):
        path = os.path.join(ROOT, ".env.example")
        with open(path, encoding="utf-8") as f:
            lines = [l.rstrip("\n") for l in f if "=" in l and not l.lstrip().startswith("#")]
        self.assertTrue(lines, ".env.example has no KEY=value lines")
        for line in lines:
            value = line.split("=", 1)[1]
            self.assertLess(len(value), 30, "value too long for a placeholder: " + line.split("=")[0])
            self.assertFalse(value.startswith("sk-"), "looks like a real key")
            self.assertTrue(value == "" or "paste" in value or "example" in value, "not an obvious placeholder: " + line.split("=")[0])


if __name__ == "__main__":
    unittest.main()
