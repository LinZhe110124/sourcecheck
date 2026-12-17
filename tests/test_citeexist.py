"""CiteExist unit tests (plans/citeexist-PLAN.md done-check). Temp folders only; no network.
GenHacks restart."""
import contextlib
import io
import json
import os
import socket
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sourcecheck import citeexist as ce  # noqa: E402

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
BIB = os.path.join(FIX, "bibliography.json")


def bib():
    return ce.load_bibliography(BIB)


def one(line, table=None):
    return ce.check_citations(line + "\n", table if table is not None else bib())


class NoNetwork(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(socket, "socket", side_effect=AssertionError("network call attempted"))
        p.start()
        self.addCleanup(p.stop)
        p2 = mock.patch.object(socket, "create_connection", side_effect=AssertionError("network call attempted"))
        p2.start()
        self.addCleanup(p2.stop)


class TestThreeResults(NoNetwork):
    def test_doi_exists_title_matches(self):
        r = one("10.1234/example.1 | Exact title text")
        self.assertEqual(r["results"][0]["result"], ce.DOI_TITLE_MATCH)
        self.assertEqual(r["status"], "ALL_MATCH")

    def test_doi_exists_title_differs_shows_both(self):
        r = one("10.1234/example.1 | Exact title text, but changed")
        row = r["results"][0]
        self.assertEqual(row["result"], ce.DOI_TITLE_MISMATCH)
        self.assertEqual(row["title"], "Exact title text, but changed")
        self.assertEqual(row["fixture_title"], "Exact title text")
        text = "\n".join(ce.format_report(r))
        self.assertIn("citation title: Exact title text, but changed", text)
        self.assertIn("fixture title:  Exact title text", text)
        self.assertEqual(r["status"], "PROBLEMS_FOUND")

    def test_no_such_doi_in_fixture(self):
        r = one("10.9999/nope | Anything")
        self.assertEqual(r["results"][0]["result"], ce.DOI_NOT_IN_FIXTURE)
        self.assertIsNone(r["results"][0]["fixture_title"])
        self.assertEqual(r["status"], "PROBLEMS_FOUND")
        self.assertIn("does not mean the DOI does not exist anywhere", "\n".join(ce.format_report(r)))


class TestNothingChecked(NoNetwork):
    def test_empty_file(self):
        r = ce.check_citations("", bib())
        self.assertEqual(r["status"], "NOTHING_CHECKED")

    def test_blank_lines_only(self):
        self.assertEqual(ce.check_citations("\n  \n\t\n", bib())["status"], "NOTHING_CHECKED")

    def test_every_line_unreadable(self):
        r = ce.check_citations("garbage line\nno separator here\n", bib())
        self.assertEqual(r["status"], "NOTHING_CHECKED")
        self.assertEqual(len(r["skipped"]), 2)
        for s in r["skipped"]:
            self.assertTrue(s["reason"])

    def test_nothing_checked_is_not_a_pass_word(self):
        text = "\n".join(ce.format_report(ce.check_citations("", bib())))
        self.assertIn("citeexist result: NOTHING_CHECKED", text)
        self.assertNotIn("ALL_MATCH", text)


class TestNearMissTitles(NoNetwork):
    def test_case_change_is_mismatch(self):
        self.assertEqual(one("10.1234/example.1 | exact title text")["results"][0]["result"], ce.DOI_TITLE_MISMATCH)

    def test_extra_comma_is_mismatch(self):
        self.assertEqual(one("10.1234/example.1 | Exact title text,")["results"][0]["result"], ce.DOI_TITLE_MISMATCH)

    def test_missing_comma_is_mismatch(self):
        self.assertEqual(one("10.1234/example.2 | A second fake paper with a comma")["results"][0]["result"],
                         ce.DOI_TITLE_MISMATCH)

    def test_inner_double_space_is_mismatch(self):
        self.assertEqual(one("10.1234/example.1 | Exact  title text")["results"][0]["result"], ce.DOI_TITLE_MISMATCH)

    def test_outer_spaces_are_trimmed(self):
        self.assertEqual(one("10.1234/example.1 |    Exact title text   ")["results"][0]["result"], ce.DOI_TITLE_MATCH)


class TestDoiCleaning(NoNetwork):
    def test_prefixes_and_case(self):
        for raw in ("https://doi.org/10.1234/example.1", "http://doi.org/10.1234/example.1",
                    "https://dx.doi.org/10.1234/example.1", "doi:10.1234/example.1", "DOI: 10.1234/example.1",
                    "10.1234/EXAMPLE.1", "  10.1234/example.1  ", "HTTPS://DOI.ORG/10.1234/Example.1"):
            with self.subTest(raw=raw):
                r = one(raw + " | Exact title text")
                self.assertEqual(r["results"][0]["result"], ce.DOI_TITLE_MATCH)

    def test_clean_doi_values(self):
        self.assertEqual(ce.clean_doi(" https://doi.org/10.1234/ABC "), "10.1234/abc")
        self.assertEqual(ce.clean_doi("doi:10.1234/abc"), "10.1234/abc")

    def test_negative_control_different_doi_not_cleaned_into_match(self):
        r = one("10.1234/example.10 | Exact title text")
        self.assertEqual(r["results"][0]["result"], ce.DOI_NOT_IN_FIXTURE)


class TestSkippedLines(NoNetwork):
    def test_each_bad_line_has_reason_and_line_number(self):
        text = ("10.1234/example.1 | Exact title text\n"
                "no separator\n"
                "not-a-doi | Title\n"
                "| Only a title\n"
                "10.1234/example.2 |\n")
        r = ce.check_citations(text, bib())
        reasons = {s["line"]: s["reason"] for s in r["skipped"]}
        self.assertEqual(sorted(reasons), [2, 3, 4, 5])
        self.assertIn("separator", reasons[2])
        self.assertIn("shaped", reasons[3])
        self.assertEqual(reasons[4], "empty DOI")
        self.assertEqual(reasons[5], "empty title")
        self.assertEqual(r["status"], "CHECKED_WITH_SKIPS")

    def test_skips_shown_in_output(self):
        r = ce.check_citations("no separator\n10.1234/example.1 | Exact title text\n", bib())
        self.assertIn("line 1: SKIPPED", "\n".join(ce.format_report(r)))

    def test_title_may_contain_pipe(self):
        table = {"10.1234/pipe.1": "A | B"}
        self.assertEqual(one("10.1234/pipe.1 | A | B", table)["results"][0]["result"], ce.DOI_TITLE_MATCH)


class TestFixtureValidation(NoNetwork):
    def setUp(self):
        super().setUp()
        self.d = tempfile.mkdtemp()

    def write(self, name, content, mode="w"):
        p = os.path.join(self.d, name)
        with open(p, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
            f.write(content)
        return p

    def test_shipped_fixture_loads(self):
        self.assertEqual(len(bib()), 4)

    def test_bad_json(self):
        with self.assertRaises(ce.FixtureError) as c:
            ce.load_bibliography(self.write("b.json", "{bad"))
        self.assertIn("not valid JSON", str(c.exception))

    def test_not_a_list(self):
        with self.assertRaises(ce.FixtureError):
            ce.load_bibliography(self.write("b.json", '{"doi": "10.1234/a", "title": "x"}'))

    def test_record_missing_title(self):
        with self.assertRaises(ce.FixtureError) as c:
            ce.load_bibliography(self.write("b.json", '[{"doi": "10.1234/a"}]'))
        self.assertIn("record 1", str(c.exception))

    def test_record_bad_doi_shape(self):
        with self.assertRaises(ce.FixtureError):
            ce.load_bibliography(self.write("b.json", '[{"doi": "abc", "title": "x"}]'))

    def test_duplicate_doi_different_titles(self):
        data = [{"doi": "10.1234/a", "title": "x"}, {"doi": "10.1234/A", "title": "y"}]
        with self.assertRaises(ce.FixtureError) as c:
            ce.load_bibliography(self.write("b.json", json.dumps(data)))
        self.assertIn("twice", str(c.exception))

    def test_duplicate_doi_same_title_ok(self):
        data = [{"doi": "10.1234/a", "title": "x"}, {"doi": "10.1234/a", "title": "x"}]
        self.assertEqual(len(ce.load_bibliography(self.write("b.json", json.dumps(data)))), 1)

    def test_empty_list_is_valid_but_nothing_found(self):
        table = ce.load_bibliography(self.write("b.json", "[]"))
        self.assertEqual(one("10.1234/example.1 | Exact title text", table)["results"][0]["result"],
                         ce.DOI_NOT_IN_FIXTURE)


class TestCli(NoNetwork):
    def setUp(self):
        super().setUp()
        self.d = tempfile.mkdtemp()
        self.runs = os.path.join(self.d, "runs")

    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ce.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_ok_exit_0_even_with_problems(self):
        code, out, _ = self.call("--citations", os.path.join(FIX, "citations_mixed.txt"), "--bibliography", BIB)
        self.assertEqual(code, 0)
        self.assertIn("citeexist result: PROBLEMS_FOUND", out)

    def test_missing_citations_file_exit_2_names_file(self):
        missing = os.path.join(self.d, "nope.txt")
        code, out, err = self.call("--citations", missing, "--bibliography", BIB, "--runs-dir", self.runs)
        self.assertEqual(code, 2)
        self.assertIn("ERROR [unreadable_file]", err)
        self.assertIn(missing, err)
        self.assertIn("check first", err)
        self.assertEqual(out, "")
        with open(os.path.join(self.runs, "last-run.md"), encoding="utf-8") as f:
            last = f.read()
        self.assertIn("run: FAILED", last)
        self.assertNotIn("result:", last)
        self.assertTrue(os.listdir(os.path.join(self.runs, "history"))[0].endswith("-failed.md"))

    def test_non_utf8_citations_exit_2(self):
        p = os.path.join(self.d, "bad.txt")
        with open(p, "wb") as f:
            f.write(b"\xff\xfe bad")
        code, _, err = self.call("--citations", p, "--bibliography", BIB)
        self.assertEqual(code, 2)
        self.assertIn("not valid UTF-8", err)
        self.assertIn(p, err)

    def test_missing_bibliography_exit_2(self):
        p = os.path.join(self.d, "nobib.json")
        code, _, err = self.call("--citations", os.path.join(FIX, "citations_all.txt"), "--bibliography", p)
        self.assertEqual(code, 2)
        self.assertIn(p, err)

    def test_invalid_fixture_exit_2(self):
        p = os.path.join(self.d, "bad.json")
        with open(p, "w", encoding="utf-8") as f:
            f.write("[1, 2]")
        code, _, err = self.call("--citations", os.path.join(FIX, "citations_all.txt"), "--bibliography", p)
        self.assertEqual(code, 2)
        self.assertIn("ERROR [invalid_fixture]", err)

    def test_missing_argument_exit_2(self):
        with self.assertRaises(SystemExit) as c:
            self.call("--bibliography", BIB)
        self.assertEqual(c.exception.code, 2)

    def test_no_runs_dir_writes_nothing(self):
        before = sorted(os.listdir(self.d))
        self.call("--citations", os.path.join(FIX, "citations_all.txt"), "--bibliography", BIB)
        self.assertEqual(sorted(os.listdir(self.d)), before)

    def test_runs_dir_records_result(self):
        self.call("--citations", os.path.join(FIX, "citations_all.txt"), "--bibliography", BIB, "--runs-dir", self.runs)
        with open(os.path.join(self.runs, "last-run.md"), encoding="utf-8") as f:
            self.assertIn("result: ALL_MATCH", f.read())

    def test_json_output_deterministic_twice(self):
        a = self.call("--citations", os.path.join(FIX, "citations_mixed.txt"), "--bibliography", BIB, "--json")
        b = self.call("--citations", os.path.join(FIX, "citations_mixed.txt"), "--bibliography", BIB, "--json")
        self.assertEqual(a, b)
        self.assertEqual(json.loads(a[1])["status"], "PROBLEMS_FOUND")


class TestNegativeControls(NoNetwork):
    """Done-check 6: for each rule, a planted fault injected at the last step before output must be
    caught by the assertion that guards that rule (so the guard is shown to be able to fail)."""

    def guard_match(self, res):
        self.assertEqual(res["results"][0]["result"], ce.DOI_TITLE_MATCH)

    def test_control_title_rule(self):
        clean = one("10.1234/example.1 | exact title text")       # case differs: must NOT match
        with self.assertRaises(AssertionError):
            self.guard_match(clean)
        faulty = one("10.1234/example.1 | exact title text")
        faulty["results"][0]["result"] = ce.DOI_TITLE_MATCH       # injected fault at the last step
        self.guard_match(faulty)                                  # the guard sees the fault only after injection

    def test_control_nothing_checked_rule(self):
        res = ce.check_citations("", bib())
        res["status"] = "ALL_MATCH"                                # injected fault
        with self.assertRaises(AssertionError):
            self.assertEqual(res["status"], "NOTHING_CHECKED")

    def test_control_doi_rule(self):
        res = one("10.9999/nope | Anything")
        res["results"][0]["result"] = ce.DOI_TITLE_MATCH           # injected fault
        with self.assertRaises(AssertionError):
            self.assertEqual(res["results"][0]["result"], ce.DOI_NOT_IN_FIXTURE)


if __name__ == "__main__":
    unittest.main()
