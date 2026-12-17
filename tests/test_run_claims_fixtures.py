"""Fixture test that needs the runner: a source that is not UTF-8 must stop with exit 2 and name the file.
(The other fixtures are in test_fixtures.py.) Runs the real command line in a subprocess; output goes to a temp folder."""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
RUNNER = os.path.join(HERE, "..", "src", "sourcecheck", "run_claims.py")
FIX = os.path.join(HERE, "fixtures", "decode_error")


class TestDecodeErrorFixture(unittest.TestCase):
    def test_bad_encoding_exits_nonzero_names_file_and_writes_nothing(self):
        source = os.path.join(FIX, "source.txt")
        with tempfile.TemporaryDirectory() as out:
            r = subprocess.run([sys.executable, "-B", RUNNER, "--report", os.path.join(FIX, "report.txt"),
                                "--source", source, "--out", os.path.join(out, "claims")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("ERROR: cannot read " + source, r.stderr)
            self.assertIn("not valid UTF-8", r.stderr)
            self.assertNotIn("ALL_FOUND", r.stdout + r.stderr)
            self.assertFalse(os.path.exists(os.path.join(out, "claims")), "no result files may be written")

    def test_fixture_file_really_is_not_utf8(self):
        with open(os.path.join(FIX, "source.txt"), "rb") as f:
            data = f.read()
        with self.assertRaises(UnicodeDecodeError):
            data.decode("utf-8")


if __name__ == "__main__":
    unittest.main()
