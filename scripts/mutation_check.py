#!/usr/bin/env python3
"""Negative control for the strict matcher (Task 3).
Copies the SourceCheck folder to a temp dir, loosens the LAST step before output (the substring test in
matching.py), and checks that the near-miss test meant to catch it fails. The live folder is never edited.
Exit 0 only if the clean copy passes AND every mutation is caught by its named test."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TARGET = "        if span_in_source(span, norm_source):"
DIGIT = "        if len(span) < min_len and not _HAS_DIGIT.search(span):"
# (name, line to replace, replacement line, test module, test that must fail)
MUTATIONS = [
    ("case folding", TARGET, "        if normalise(span).lower() in norm_source.lower():", "tests.test_near_miss", "test_case_difference"),
    ("punctuation ignoring", TARGET, "        if re.sub(r'[^\\w\\s]', '', normalise(span)) in re.sub(r'[^\\w\\s]', '', norm_source):", "tests.test_near_miss", "test_extra_comma"),
    # normalising (2026-12-08): the compare goes back to the old raw test, so every normalise test must notice
    ("normalise removed (raw compare)", TARGET, "        if span in source_text:", "tests.test_normalise", "test_a_straight_apostrophe_in_report_curly_in_source"),
    ("digit boundary removed", TARGET, "        if normalise(span) in norm_source:", "tests.test_digit_boundary", "test_short_digit_inside_a_longer_number_is_missing"),
    ("digit exemption removed", DIGIT, "        if len(span) < min_len:", "tests.test_normalise", "test_d_changed_number_is_missing_not_skipped"),
    ("min_len ignored", DIGIT, "        if False:", "tests.test_normalise", "test_f_short_span_without_digit_is_still_skipped_with_reason"),
    # fixtures (Task 5): each mutation is injected at the last step before output
    ("zero quotes = pass", '        status = "NOTHING_CHECKED"', '        status = "ALL_FOUND"', "tests.test_fixtures", "test_zero_quotes"),
    ("silent skip of short span", '            skipped.append((span, "too short"))', "            pass", "tests.test_fixtures", "test_too_short"),
    ("silent skip of unclosed mark", '            skipped.append((mark, "unclosed quote mark"))', "            pass", "tests.test_fixtures", "test_mixed"),
]


def run_tests(folder, module):
    return subprocess.run([sys.executable, "-B", "-m", "unittest", module, "-v"],
                          cwd=folder, capture_output=True, text=True)


def main():
    bad = 0
    tmp = tempfile.mkdtemp()
    try:
        clean = os.path.join(tmp, "clean")
        shutil.copytree(ROOT, clean)
        for module in ("tests.test_near_miss", "tests.test_fixtures", "tests.test_normalise", "tests.test_digit_boundary"):
            r = run_tests(clean, module)
            print("clean copy %s: exit %s" % (module, r.returncode))
            if r.returncode != 0:
                print(r.stderr)
                return 2
        for name, target, new_line, module, test_name in MUTATIONS:
            folder = os.path.join(tmp, name.replace(" ", "_"))
            shutil.copytree(ROOT, folder)
            path = os.path.join(folder, "src", "sourcecheck", "matching.py")
            text = open(path, encoding="utf-8").read()
            if text.count(target) != 1:
                print("ERROR: could not find the one substring-test line, mutation not injected:", name)
                return 2
            open(path, "w", encoding="utf-8").write(text.replace(target, new_line))
            r = run_tests(folder, module)
            caught = r.returncode != 0 and re.search(r"FAIL: " + test_name + r"\b", r.stderr) is not None
            counts = re.search(r"^FAILED \((.*)\)", r.stderr, re.M)
            print("mutation %-34s -> %s: %s, %s fails: %s" % (name, module, counts.group(1) if counts else "no failures", test_name, "YES (caught)" if caught else "NO (NOT caught)"))
            if not caught:
                bad += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("RESULT:", "all mutations caught" if bad == 0 else "%d mutation(s) NOT caught" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
