"""Cross-check: the small ignore matcher in scripts/ship_dry_run.py must agree with real `git check-ignore`
for this project's .gitignore. Uses a throwaway git repo in a temp folder. No network, no push."""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
spec = importlib.util.spec_from_file_location("ship_dry_run", os.path.join(ROOT, "scripts", "ship_dry_run.py"))
sdr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdr)

PATHS = [".env", ".env.local", ".env.example", "src/sourcecheck/__pycache__/x.pyc", "a.pyc", "skill.md",
         "src/sourcecheck/matching.py", "tests/fixtures/cjk/report.txt", "matching.py.bak-0021",
         "src/sourcecheck/matching.py.bak-0021", ".claude/settings.local.json", ".claude/README.md",
         "assets/frames/x.txt", "sub/.env"]


@unittest.skipUnless(shutil.which("git"), "SKIP: git is not installed, so the matcher was NOT cross-checked")
class TestAgreesWithGit(unittest.TestCase):
    def test_same_answers_as_git(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copy(os.path.join(ROOT, ".gitignore"), tmp)
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
        rules = sdr.parse_rules(tmp)
        for p in PATHS:
            git_says = subprocess.run(["git", "check-ignore", "-q", p], cwd=tmp).returncode == 0
            self.assertEqual(sdr.is_ignored(rules, p), git_says, "disagrees with git for " + p)


if __name__ == "__main__":
    unittest.main()
