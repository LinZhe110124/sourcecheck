"""Utility functions for SourceCheck quote matching.

This module provides `find_missing_quotes` which identifies quoted spans
in a report and determines which ones are present in a source text.
Matching is strict and literal. Before matching, the quote and the source are both normalised the same
way (see ``normalise``): HTML entities that end in a semicolon are unescaped first (v6, N1; named ``&name;``,
decimal ``&#123;``, hex ``&#x1F;``; a legacy form such as ``&para=2`` stays literal), curly quotes and apostrophes become straight, en/em/minus dashes become "-", and
any run of whitespace or newlines becomes one space. After that there is no case folding and no fuzzy match.
"""

import html
import re
from typing import List, Tuple, Dict, Union

from sourcecheck.status import UNQUOTED_NOTE

# Normalising table (2026-12-08, review cases C03-C05): same change applied to quote AND source.
_CHAR_MAP = str.maketrans({
    "\u2018": "'", "\u2019": "'",          # curly single quotes / apostrophes -> straight
    "\u201c": '"', "\u201d": '"',          # curly double quotes -> straight
    "\u2013": "-", "\u2014": "-", "\u2212": "-",   # en dash, em dash, minus sign -> hyphen
})
_WHITESPACE = re.compile(r"\s+")
_HAS_DIGIT = re.compile(r"\d")


# Only entities that end in a semicolon (v6, N1). Loose html.unescape would turn a URL query
# such as "&para=2" into "¶=2" and create a false FOUND.
_ENTITY = re.compile(r"&(?:[A-Za-z][A-Za-z0-9]*|#\d+|#x[0-9A-Fa-f]+);")


def _unescape_strict(text: str) -> str:
    """Unescape named, decimal and hex HTML entities that end in a semicolon, once. No-semicolon
    legacy forms stay literal."""
    return _ENTITY.sub(lambda m: html.unescape(m.group(0)), text)


def normalise(text: str) -> str:
    """Make two texts comparable: unescape semicolon-terminated HTML entities (once, first, so
    "&nbsp;" becomes a no-break space, but "&para=2" stays "&para=2"), straighten quotes and
    apostrophes, unify dashes, collapse whitespace (a no-break space and other Unicode spaces count
    as whitespace). HTML tags are NOT removed. Case, punctuation and every other character are
    left exactly as they are."""
    return _WHITESPACE.sub(" ", _unescape_strict(text).translate(_CHAR_MAP))


def _digit_boundary_ok(text, start, length):
    """True if the match at [start:start+length] does not sit against a digit on either side."""
    if start > 0 and text[start - 1].isdigit():
        return False
    end = start + length
    if end < len(text) and text[end].isdigit():
        return False
    return True


def span_in_source(span, norm_source):
    """True if the normalised span is in the already-normalised source.
    For a span that contains a digit, the match must not have a digit directly before or after it
    (so "3" is not found inside "37%", and "27" is not found inside "127"). Spans with no digit
    still use a plain substring test."""
    needle = normalise(span)
    if needle == "":
        return False
    start = 0
    while True:
        i = norm_source.find(needle, start)
        if i < 0:
            return False
        if not _HAS_DIGIT.search(span) or _digit_boundary_ok(norm_source, i, len(needle)):
            return True
        start = i + 1


def find_missing_quotes(
    report_text: str,
    source_text: str,
    min_len: int = 4
) -> Dict[str, Union[List[str], List[Tuple[str, str]]]]:
    """
    Find quoted spans in ``report_text`` and report which are missing from
    ``source_text``.

    A quote is defined as a substring enclosed in straight double quotes
    (") or curly double quotes (“ and ”). The span is the text inside the
    quote marks (HF-2: Claude's docstring said it included the marks). Quotes shorter than ``min_len`` characters are skipped and
    recorded with the reason "too short" -- EXCEPT a span that contains a digit, which is always checked
    (a changed number such as 37% vs 27% must never slip through as a skip). All other quotes are checked
    against ``source_text`` using a literal substring test after ``normalise`` has been applied to both.
    A span that contains a digit also needs a number boundary: a digit must not sit directly before or
    after the match in the source (so "3" is not found inside "37%").
    Results show each span exactly as the writer typed it.

    Returns a dictionary with the following keys:
        - "checked": list of quoted spans found in ``source_text``.
        - "missing": list of quoted spans NOT found in ``source_text``.
        - "skipped": list of tuples ``(span, reason)`` for quotes that were
          not checked: "too short" (no digit in the span), "empty quote" (nothing or only blanks
          between the marks), or "unclosed quote mark".
        - "status": one of "NOTHING_CHECKED", "MISSING", "FOUND_WITH_SKIPS" or "ALL_FOUND".
        - "note": the UNQUOTED_NOTE constant (unquoted claims are not checked). Always present,
          including when status is ALL_FOUND. Existing keys are unchanged.
          * "NOTHING_CHECKED" when no quotes were checked (either none exist
            or all were too short).
          * "MISSING" when at least one quote is missing.
          * "FOUND_WITH_SKIPS" when nothing is missing but at least one quote was skipped.
          * "ALL_FOUND" only when every quote was checked and found (no skips).

    Zero quotes (no spans) must never result in "ALL_FOUND".
    """
    # Regex patterns for straight and curly quoted spans
    # HF-1 (hand-fix): Claude's pattern returned the span WITH its quote marks, so it was compared
    # with the source including quote marks and min_len counted them. Capture the inner text only.
    quote_pattern = re.compile(r'"([^"]*)"|“([^”]*)”')
    # FIX 2026-12-08 (QA FAIL): findall() returns '' (not None) for the unused group, so every
    # curly span became '' and was skipped. finditer() + m.lastindex picks the group that matched.
    matches = list(quote_pattern.finditer(report_text))
    spans = [m.group(m.lastindex) for m in matches]

    checked: List[str] = []
    missing: List[str] = []
    skipped: List[Tuple[str, str]] = []

    # A quote mark left over after pairing (unclosed quote) is never ignored silently.
    leftover = quote_pattern.sub("", report_text)
    for mark in ('"', "\u201c", "\u201d"):
        for _ in range(leftover.count(mark)):
            skipped.append((mark, "unclosed quote mark"))

    norm_source = normalise(source_text)
    for span in spans:
        if span.strip() == "":
            skipped.append((span, "empty quote"))
            continue
        # A span with a digit is never skipped, whatever its length (changed numbers are the costly error).
        if len(span) < min_len and not _HAS_DIGIT.search(span):
            skipped.append((span, "too short"))
            continue

        if span_in_source(span, norm_source):
            checked.append(span)
        else:
            missing.append(span)

    if not checked and not missing:
        status = "NOTHING_CHECKED"
    elif missing:
        status = "MISSING"
    elif skipped:
        # Review decision 2026-12-08: a skip must show in the status line, not only in "skipped".
        status = "FOUND_WITH_SKIPS"
    else:
        status = "ALL_FOUND"

    return {
        "checked": checked,
        "missing": missing,
        "skipped": skipped,
        "status": status,
        "note": UNQUOTED_NOTE,  # M4 / v6: always present; unquoted claims are not checked
    }
