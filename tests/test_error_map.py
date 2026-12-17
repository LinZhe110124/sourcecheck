"""Error-map tests (fake codes and fake errors only; no network, no files).
First draft: Claude Code (free model), 2026-12-08. Hand-fix HF-12: the draft asserted exact message
texts it had invented (e.g. "Resource not found"), so 2 tests failed on the real code (log: claude/raw/t8-draft-run.log).
The kind is the contract; the wording may change, except the rules in the key tests below.
"""
import sys, os, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck.status import classify_status, classify_exception

class TestErrorMap(unittest.TestCase):
    # Test 1: status code classifications
    def test_status_codes(self):
        self.assertEqual(classify_status(401)[0], "permission_or_key")
        self.assertEqual(classify_status(403)[0], "permission_or_key")
        self.assertEqual(classify_status(404)[0], "wrong_address_or_missing_id")
        self.assertEqual(classify_status(500)[0], "server_error")
        self.assertEqual(classify_status(502)[0], "server_error")
        self.assertEqual(classify_status(503)[0], "server_error")
        self.assertEqual(classify_status(200)[0], "other")
        self.assertEqual(classify_status(418)[0], "other")

        # Ensure messages do not contain disallowed numbers as per rule 4
        self.assertNotIn("403", classify_status(404)[1])
        self.assertNotIn("404", classify_status(403)[1])

    # Test 2: exception classifications
    def test_exceptions(self):
        self.assertEqual(classify_exception(FileNotFoundError("x"))[0], "missing_local_file")
        self.assertEqual(classify_exception(PermissionError("x"))[0], "local_file_permission")
        self.assertEqual(classify_exception(UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"))[0], "bad_encoding")
        self.assertEqual(classify_exception(OSError("x"))[0], "other")

        # Ensure messages are non-empty strings (rule 5)
        for exc in [FileNotFoundError("x"), PermissionError("x"), UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"), OSError("x")]:
            kind, msg = classify_exception(exc)
            self.assertIsInstance(msg, str)
            self.assertTrue(len(msg) > 0)

    # Test 3: FileNotFoundError message must not contain forbidden substrings (rule 3)
    def test_file_not_found_message(self):
        msg = classify_exception(FileNotFoundError("x"))[1]
        forbidden = ["403", "401", "permission", "key"]
        self.assertFalse(any(sub.lower() in msg.lower() for sub in forbidden), f"Message contains forbidden substring: {msg}")

    # Test 4: message constraints for 404 and 403 (rule 4)
    def test_message_constraints(self):
        msg_404 = classify_status(404)[1]
        msg_403 = classify_status(403)[1]
        self.assertNotIn("403", msg_404)
        self.assertNotIn("404", msg_403)

    # Test 5: all messages are non-empty strings (rule 5)
    def test_messages_non_empty(self):
        for code in [401, 403, 404, 500, 502, 503, 200, 418]:
            kind, msg = classify_status(code)
            self.assertIsInstance(msg, str)
            self.assertTrue(len(msg) > 0)

        for exc in [FileNotFoundError("x"), PermissionError("x"), UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"), OSError("x")]:
            kind, msg = classify_exception(exc)
            self.assertIsInstance(msg, str)
            self.assertTrue(len(msg) > 0)

if __name__ == "__main__":
    unittest.main()
