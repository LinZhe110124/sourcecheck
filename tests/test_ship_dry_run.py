"""Dummy-tree tests for scripts/ship_dry_run.py. Temp folders only; no git; no real repo.
First draft: Claude Code (free model), 2026-12-08. Hand-fixes (HF-11): the draft defined run(),
which replaces unittest's own TestCase.run and crashed every test (log: claude/raw/t7-draft-run.log);
its LEFT OUT / WOULD SHIP check used str.split and so also searched the other section; the draft only
checked that the file name appeared somewhere in the output, so the PROBLEMS section is now read on its own."""
import sys, os, unittest, tempfile, shutil, subprocess

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "ship_dry_run.py")

def sections(stdout):
    """Split the script output into {"WOULD SHIP": text, "LEFT OUT": text, "PROBLEMS": text}."""
    out, name = {}, None
    for line in stdout.splitlines():
        for key in ("WOULD SHIP", "LEFT OUT", "PROBLEMS"):
            if line.startswith(key):
                name = key
                out[name] = ""
                break
        else:
            if name:
                out[name] += line + "\n"
    return out


class TestShipDryRun(unittest.TestCase):
    def make_tree(self, files):
        tmpdir = tempfile.mkdtemp()
        def _cleanup():
            shutil.rmtree(tmpdir)
        self.addCleanup(_cleanup)
        for rel_path, content in files.items():
            os.makedirs(os.path.join(tmpdir, os.path.dirname(rel_path)), exist_ok=True)
            with open(os.path.join(tmpdir, rel_path), 'w') as f:
                f.write(content)
        return tmpdir

    def run_script(self, root):
        cmd = [sys.executable, "-B", SCRIPT, "--root", root]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode, result.stdout, result.stderr

    def test_good_tree_exits_0(self):
        good_tree = {
            "src/a.py": "# a.py\nprint('a')",
            "tests/t.py": "# t.py\nprint('t')",
            "skill.md": "# skill\n",
            "README.md": "# README\n",
            "references/r.md": "# references\n",
            ".gitignore": ".env\n__pycache__/\n*.pyc\n",
        }
        root = self.make_tree(good_tree)
        rc, stdout, _ = self.run_script(root)
        self.assertEqual(rc, 0)
        self.assertIn("OK", stdout)

    def test_missing_asset_exits_2(self):
        good_tree = {
            "src/a.py": "# a.py\nprint('a')",
            "tests/t.py": "# t.py\nprint('t')",
            "skill.md": "# skill\n",
            "README.md": "# README\n",
            "references/r.md": "# references\n",
            ".gitignore": ".env\n__pycache__/\n*.pyc\nassets/frames/",
        }
        good_tree["assets/frames/x.txt"] = "content"
        root = self.make_tree(good_tree)
        rc, stdout, _ = self.run_script(root)
        self.assertEqual(rc, 2)
        self.assertIn("assets/frames/x.txt", stdout)
        self.assertIn("assets/frames/x.txt", sections(stdout)["PROBLEMS"])
        self.assertIn("REQUIRED asset left out", sections(stdout)["PROBLEMS"])

    def test_env_would_ship_exits_2(self):
        good_tree = {
            "src/a.py": "# a.py\nprint('a')",
            "tests/t.py": "# t.py\nprint('t')",
            "skill.md": "# skill\n",
            "README.md": "# README\n",
            "references/r.md": "# references\n",
            ".gitignore": "*.pyc\n",
        }
        good_tree[".env"] = "K=1"
        root = self.make_tree(good_tree)
        rc, stdout, _ = self.run_script(root)
        self.assertEqual(rc, 2)
        self.assertIn(".env", stdout)
        self.assertIn("FORBIDDEN would ship", sections(stdout)["PROBLEMS"])
        self.assertIn(".env", sections(stdout)["PROBLEMS"])

    def test_pycache_would_ship_exits_2(self):
        good_tree = {
            "src/a.py": "# a.py\nprint('a')",
            "tests/t.py": "# t.py\nprint('t')",
            "skill.md": "# skill\n",
            "README.md": "# README\n",
            "references/r.md": "# references\n",
            ".gitignore": "\n",
        }
        good_tree["src/__pycache__/a.pyc"] = ""
        root = self.make_tree(good_tree)
        rc, stdout, _ = self.run_script(root)
        self.assertEqual(rc, 2)
        self.assertIn("bytecode", sections(stdout)["PROBLEMS"])

    def test_ignored_env_is_left_out_and_exit_0(self):
        good_tree = {
            "src/a.py": "# a.py\nprint('a')",
            "tests/t.py": "# t.py\nprint('t')",
            "skill.md": "# skill\n",
            "README.md": "# README\n",
            "references/r.md": "# references\n",
            ".gitignore": ".env\n__pycache__/\n*.pyc\n",
        }
        good_tree[".env"] = "X=1"
        root = self.make_tree(good_tree)
        rc, stdout, _ = self.run_script(root)
        self.assertEqual(rc, 0)
        self.assertIn(".env", stdout)
        sec = sections(stdout)
        self.assertIn(".env", sec["LEFT OUT"].split())
        self.assertNotIn(".env", sec["WOULD SHIP"].split())

    def test_missing_root_exits_2(self):
        rc, _, _ = self.run_script("/nonexistent")
        self.assertEqual(rc, 2)

    def test_env_example_may_ship(self):
        good_tree = {
            "src/a.py": "# a.py\nprint('a')",
            "tests/t.py": "# t.py\nprint('t')",
            "skill.md": "# skill\n",
            "README.md": "# README\n",
            "references/r.md": "# references\n",
            ".gitignore": ".env\n.env.*\n!.env.example\n",
        }
        good_tree[".env.example"] = "EXAMPLE=1"
        root = self.make_tree(good_tree)
        rc, stdout, _ = self.run_script(root)
        self.assertEqual(rc, 0)
        self.assertIn(".env.example", stdout)
        self.assertIn(".env.example", sections(stdout)["WOULD SHIP"].split())
